
import os
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

# If modifying these scopes, delete the file token.json.
SCOPES = [
    'https://www.googleapis.com/auth/drive.file',
    'https://www.googleapis.com/auth/documents',
    'https://www.googleapis.com/auth/spreadsheets'
]

CLIENT_SECRET_FILE = '/home/aseps/MCP/config/credentials/google/puubangda/client_secret_793855596652-ji1dke3l3ej5n6sfv8e9m3saffvqtie3.apps.googleusercontent.com.json'
TOKEN_FILE = '/home/aseps/MCP/config/credentials/google/puubangda/token.json'

def main():
    creds = None
    # The file token.json stores the user's access and refresh tokens, and is
    # created automatically when the authorization flow completes for the first
    # time.
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
    
    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            print("Refreshing existing token...")
    ***REMOVED***
                creds.refresh(Request())
            except Exception as e:
                print(f"Refresh failed: {e}. Starting full re-auth...")
                creds = None
        
        if not creds:
            print("Starting new OAuth flow. Please follow the instructions in your browser.")
            flow = InstalledAppFlow.from_client_secrets_file(
                CLIENT_SECRET_FILE, SCOPES)
            creds = flow.run_local_server(port=0, open_browser=False)
        
        # Save the credentials for the next run
        with open(TOKEN_FILE, 'w') as token:
            token.write(creds.to_json())
            
        print(f"SUCCESS: Token saved to {TOKEN_FILE}")
    else:
        print("Token is still valid. No re-auth needed.")

if __name__ == '__main__':
    main()
