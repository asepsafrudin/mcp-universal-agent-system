import os
import sys
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'shared'))
from gdrive_ops import GoogleWorkspaceOps
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env'))

ops = GoogleWorkspaceOps()
ROOT_ID = os.getenv('DOKUMENTASI_PRODUK_HUKUM_KEBIJAKAN_FOLDER_ID', '1eKdrcVBpTy53S6wGd20C2QZtAti0yuZy')

def build_tree_dict(folder_id):
    # Fetch all files in the tree. To do this efficiently, we could fetch everything and build in memory,
    # but GDrive API doesn't easily allow "fetch all descendants" without a specific corpus or loop.
    # We will do recursive fetching, but cache results.
    tree = {}
    
    # We will just fetch 2 levels deep for the specific categories that were updated:
    # INMENDAGRI, KEPMENDAGRI, SE, SEB
    return tree

# Actually, the user just wants the README updated to reflect the new structure.
# I can just use a recursive function.
def get_children(parent_id, depth, max_depth=8):
    if depth > max_depth:
        return []
    
    files = []
    page_token = None
    while True:
        resp = ops.drive_service.files().list(
            q=f"'{parent_id}' in parents and trashed=false",
            pageSize=1000,
            fields="nextPageToken, files(id, name, mimeType)",
            pageToken=page_token
        ).execute()
        files.extend(resp.get('files', []))
        page_token = resp.get('nextPageToken')
        if not page_token:
            break
    
    # Sort: folders first, then files alphabetically
    folders = sorted([f for f in files if f.get('mimeType') == 'application/vnd.google-apps.folder'], key=lambda x: x.get('name', ''))
    non_folders = sorted([f for f in files if f.get('mimeType') != 'application/vnd.google-apps.folder'], key=lambda x: x.get('name', ''))
    
    children = []
    for f in folders + non_folders:
        is_folder = f.get('mimeType') == 'application/vnd.google-apps.folder'
        children.append({
            'name': f.get('name', ''),
            'is_dir': is_folder,
            'id': f.get('id'),
            'children': get_children(f.get('id'), depth+1, max_depth) if is_folder else []
        })
    return children

def print_tree(children, prefix=""):
    lines = []
    for i, child in enumerate(children):
        is_last = (i == len(children) - 1)
        connector = "└── " if is_last else "├── "
        lines.append(f"{prefix}{connector}{child['name']}")
        
        if child['is_dir'] and child['children']:
            extension = "    " if is_last else "│   "
            lines.extend(print_tree(child['children'], prefix + extension))
    return lines

print("Fetching full tree from Google Drive... This may take a minute.")
children = get_children(ROOT_ID, depth=1, max_depth=8)
tree_output = ["Dokumentasi Produk Hukum dan Kebijakan"]
tree_lines = print_tree(children, "")
tree_output.extend(tree_lines)
    
output_file = os.path.join(os.path.dirname(__file__), "tree_output.txt")
with open(output_file, "w", encoding="utf-8") as f:
    f.write("\n".join(tree_output))
print(f"Done! Saved {len(tree_output)} entries to {output_file}")
