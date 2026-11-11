import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
import dotenv
dotenv.load_dotenv(os.path.join(PROJECT_ROOT, ".env"))

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/contacts",
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/userinfo.profile",
]

creds_dir = os.getenv("GOOGLE_WORKSPACE_CREDENTIALS_PATH")
client_file = os.getenv("GOOGLE_WORKSPACE_OAUTH_CLIENT_FILE")
token_file = os.getenv("GOOGLE_WORKSPACE_TOKEN_FILE")

client_path = os.path.join(creds_dir, client_file)
token_path = os.path.join(creds_dir, token_file)

flow = InstalledAppFlow.from_client_secrets_file(client_path, SCOPES)

print("Starting local server for authentication on port 8080...")
print("Please authenticate in your browser.")

# This will block and listen on http://localhost:8080
creds = flow.run_local_server(port=8080, access_type='offline', prompt='consent')

with open(token_path, 'w') as token:
    token.write(creds.to_json())

print("Successfully generated and saved new token.json!")
