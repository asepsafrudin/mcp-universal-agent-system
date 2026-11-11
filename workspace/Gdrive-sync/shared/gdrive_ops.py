import os
import json
from google.oauth2.service_account import Credentials as ServiceAccountCredentials
from google.oauth2.credentials import Credentials as OAuthCredentials
from googleapiclient.discovery import build
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class GoogleWorkspaceOps:
    def __init__(self):
        self.scopes = [
            'https://www.googleapis.com/auth/drive',
            'https://www.googleapis.com/auth/documents'
        ]
        self.credentials = self._get_credentials()
        self.drive_service = build('drive', 'v3', credentials=self.credentials)
        self.docs_service = build('docs', 'v1', credentials=self.credentials)

    def _get_credentials(self):
        """Retrieve and return Google Service Account or OAuth User credentials."""
        cred_dir = os.getenv('GDRIVE_CREDENTIALS_PATH', '')
        cred_file = os.getenv('GDRIVE_SERVICE_ACCOUNT_FILE', '')
        
        # Priority to service account file if configured and exists
        if cred_file:
            service_account_path = os.path.join(cred_dir, cred_file)
            if os.path.exists(service_account_path):
                print("Using Service Account for authentication...")
                return ServiceAccountCredentials.from_service_account_file(
                    service_account_path, scopes=self.scopes
                )

        # Fallback to User OAuth token (test candidates: GDRIVE_TOKEN, asepsafrudin, token_user)
        token_candidates = [
            os.getenv('GDRIVE_TOKEN'),
            os.getenv('GOOGLE_WORKSPACE_TOKEN_FILE'),
            os.path.join(cred_dir, 'asepsafrudin', 'token.json'),
            os.path.join(cred_dir, 'token_user.json'),
        ]
        from google.auth.transport.requests import Request
        for token_path in token_candidates:
            if token_path and os.path.exists(token_path):
                try:
                    creds = OAuthCredentials.from_authorized_user_file(token_path)
                    if creds.expired and creds.refresh_token:
                        creds.refresh(Request())
                        with open(token_path, 'w') as f:
                            f.write(creds.to_json())
                    print(f"Using User OAuth Token ({os.path.basename(os.path.dirname(token_path))}/{os.path.basename(token_path)}) for authentication...")
                    return creds
                except Exception as e:
                    print(f"⚠️ Token {token_path} gagal: {e}, mencoba kandidat token lain...")
                    continue

        raise FileNotFoundError(f"No valid Google credentials found (Service Account or OAuth Token).")

    # ==========================
    # Google Drive Operations
    # ==========================
    def list_files(self, folder_id=None, query=None):
        """List all files in Google Drive matching the query."""
        q = f"'{folder_id}' in parents" if folder_id else ""
        if query:
            q = f"{q} and {query}" if q else query

        all_files = []
        page_token = None
        while True:
            results = self.drive_service.files().list(
                q=q,
                pageSize=100,
                fields="nextPageToken, files(id, name, mimeType)",
                pageToken=page_token
            ).execute()
            all_files.extend(results.get('files', []))
            page_token = results.get('nextPageToken', None)
            if not page_token:
                break
        return all_files

    def download_file(self, file_id, destination_path, mime_type=None):
        """Download a file from Google Drive, with export support for Google Docs/Sheets."""
        if mime_type == 'application/vnd.google-apps.document':
            request = self.drive_service.files().export_media(
                fileId=file_id,
                mimeType='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
            )
            if not destination_path.endswith('.docx'):
                destination_path += '.docx'
        elif mime_type == 'application/vnd.google-apps.spreadsheet':
            request = self.drive_service.files().export_media(
                fileId=file_id,
                mimeType='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
            if not destination_path.endswith('.xlsx'):
                destination_path += '.xlsx'
        else:
            try:
                request = self.drive_service.files().get_media(fileId=file_id)
            except Exception as e:
                # If binary download fails on Google doc, try docx export fallback
                request = self.drive_service.files().export_media(
                    fileId=file_id,
                    mimeType='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
                )
                if not destination_path.endswith('.docx'):
                    destination_path += '.docx'

        with open(destination_path, 'wb') as fh:
            fh.write(request.execute())
        return destination_path

    def create_folder(self, folder_name, parent_id):
        """Create a new folder in Google Drive and return its ID."""
        file_metadata = {
            'name': folder_name,
            'mimeType': 'application/vnd.google-apps.folder',
            'parents': [parent_id]
        }
        folder = self.drive_service.files().create(
            body=file_metadata, fields='id'
        ).execute()
        return folder.get('id')

    def copy_file(self, file_id, target_folder_id, new_name=None):
        """Create a shortcut to act as a copy without using quota."""
        # Due to Service Account quota limits (0 bytes) and multi-parent restrictions,
        # creating a shortcut is the only way to 'copy' a file while keeping it in the original folder.
        file_metadata = {
            'name': new_name,
            'mimeType': 'application/vnd.google-apps.shortcut',
            'shortcutDetails': {
                'targetId': file_id
            },
            'parents': [target_folder_id]
        }
        
        shortcut = self.drive_service.files().create(
            body=file_metadata,
            fields='id'
        ).execute()
        
        return shortcut.get('id')

    # ==========================
    # Google Docs Operations
    # ==========================
    def read_document(self, document_id):
        """Read text content from a Google Doc."""
        doc = self.docs_service.documents().get(documentId=document_id).execute()
        content = doc.get('body').get('content')
        
        text_elements = []
        for element in content:
            if 'paragraph' in element:
                elements = element.get('paragraph').get('elements')
                for elem in elements:
                    if 'textRun' in elem:
                        text_elements.append(elem.get('textRun').get('content'))
        
        return ''.join(text_elements)

    def get_indexed_filenames(self, document_id):
        """Read all filenames currently present in the Google Doc table to prevent duplicates."""
        doc = self.docs_service.documents().get(documentId=document_id).execute()
        body = doc.get('body').get('content', [])
        
        table = None
        for el in body:
            if 'table' in el:
                table = el['table']
                break
                
        if not table:
            return set()
            
        filenames = set()
        for row_idx, row in enumerate(table.get('tableRows', [])):
            if row_idx == 0: 
                continue # Skip header
            cells = row.get('tableCells', [])
            if len(cells) > 1:
                name_cell = cells[1]
                cell_text = ''
                for elem in name_cell.get('content', []):
                    for p_elem in elem.get('paragraph', {}).get('elements', []):
                        if 'textRun' in p_elem:
                            cell_text += p_elem['textRun'].get('content', '')
                filenames.add(cell_text.strip())
                
        return filenames

    def append_document(self, document_id, text):
        """Append text to the end of a Google Doc."""
        # Find the end of the document to insert
        doc = self.docs_service.documents().get(documentId=document_id).execute()
        body = doc.get('body').get('content')
        # The last element usually represents the end of the document
        end_index = body[-1].get('endIndex') - 1 if body else 1
        
        requests = [
            {
                'insertText': {
                    'location': {
                        'index': end_index,
                    },
                    'text': text
                }
            }
        ]
        
        result = self.docs_service.documents().batchUpdate(
            documentId=document_id, body={'requests': requests}
        ).execute()
        return result

    def append_table_row(self, document_id, file_name, file_url, *columns):
        """Append a new row to the first table in a Google Doc with data and hyperlink."""
        # 1. Fetch document to find the table
        doc = self.docs_service.documents().get(documentId=document_id).execute()
        body = doc.get('body').get('content', [])
        
        table = None
        for el in body:
            if 'table' in el:
                table = el['table']
                break
                
        if not table:
            raise Exception("No table found in the document!")
            
        row_count = len(table.get('tableRows', []))
        # The number is row_count (since row 1 is header)
        current_no = str(row_count)
        
        # 2. Insert new row at the end
        requests = [{
            'insertTableRow': {
                'tableCellLocation': {
                    'tableStartLocation': {'index': el['startIndex']},
                    'rowIndex': row_count - 1,
                    'columnIndex': 0
                },
                'insertBelow': True
            }
        }]
        self.docs_service.documents().batchUpdate(
            documentId=document_id, body={'requests': requests}
        ).execute()
        
        # 3. Fetch doc again to get the new cell indices
        doc = self.docs_service.documents().get(documentId=document_id).execute()
        body = doc.get('body').get('content', [])
        for element in body:
            if 'table' in element:
                table = element['table']
                break
                
        # Get the newly created row (last row)
        last_row = table.get('tableRows', [])[-1]
        cells = last_row.get('tableCells', [])
        
        # 4. Insert text into the cells (in reverse order to not mess up indices)
        insert_requests = []
        texts = [current_no, file_name] + list(columns)
        
        for i in range(len(texts) - 1, -1, -1):
            cell_start = cells[i]['startIndex'] + 1
            insert_requests.append({
                'insertText': {
                    'location': {'index': cell_start},
                    'text': texts[i]
                }
            })
            
            # Apply link to Nama File (index 1)
            if i == 1:
                insert_requests.append({
                    'updateTextStyle': {
                        'range': {
                            'startIndex': cell_start,
                            'endIndex': cell_start + len(texts[i])
                        },
                        'textStyle': {
                            'link': {'url': file_url}
                        },
                        'fields': 'link'
                    }
                })
                
        self.docs_service.documents().batchUpdate(
            documentId=document_id, body={'requests': insert_requests}
        ).execute()

if __name__ == "__main__":
    # Example usage:
    # ops = GoogleWorkspaceOps()
    # files = ops.list_files(folder_id=os.getenv('GDRIVE_FOLDER_ID'))
    # print(f"Found {len(files)} files.")
    pass
