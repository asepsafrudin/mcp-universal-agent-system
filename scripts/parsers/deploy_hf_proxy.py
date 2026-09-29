import os
import sys
from dotenv import load_dotenv
from huggingface_hub import HfApi, create_repo
from scripts.load_env import load_env

load_env()
HF_TOKEN = os.getenv("HF_TOKEN")

if not HF_TOKEN:
    print("Error: HF_TOKEN not found in /home/aseps/MCP/.env")
    sys.exit(1)

api = HfApi(token=HF_TOKEN)

try:
    user_info = api.whoami()
    username = user_info['name']
    print(f"Logged in as: {username}")
except Exception as e:
    print(f"Failed to authenticate with HF_TOKEN: {e}")
    sys.exit(1)

repo_name = "vlm-proxy"
repo_id = f"{username}/{repo_name}"

print(f"\nCreating Space: {repo_id}...")
try:
    create_repo(
        repo_id=repo_id,
        repo_type="space",
        space_sdk="gradio",
        private=False,
        exist_ok=True
    )
    print("Space created or already exists.")
except Exception as e:
    print(f"Failed to create Space: {e}")
    sys.exit(1)

print("\nAdding HF_TOKEN to Space Secrets...")
try:
    api.add_space_secret(repo_id=repo_id, key="HF_TOKEN", value=HF_TOKEN)
    print("Secret added.")
except Exception as e:
    print(f"Failed to add secret: {e}")

print("\nUploading proxy files to the Space...")
proxy_dir = "/home/aseps/MCP/scripts/parsers/hf_proxy_space"
try:
    api.upload_folder(
        folder_path=proxy_dir,
        repo_id=repo_id,
        repo_type="space",
        path_in_repo="."
    )
    print("Files uploaded successfully!")
except Exception as e:
    print(f"Failed to upload files: {e}")
    sys.exit(1)

print(f"\nDeployment initiated!")
print(f"Your proxy will be available at: https://{username}-{repo_name}.hf.space")
print("It might take a minute or two to build the environment. Check the URL in your browser to verify it is 'Running'.")
