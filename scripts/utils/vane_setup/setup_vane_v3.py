import os
import sys
import uuid
from pathlib import Path
import requests

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

try:
    from scripts.load_env import load_env
    load_env()
except Exception:
    pass

VANE_URL = os.getenv("VANE_API_URL", "http://localhost:3002")
OLLAMA_DOCKER_URL = os.getenv("VANE_OLLAMA_DOCKER_URL", "http://172.17.0.1:11434")


def setup() -> bool:
    groq_api_key = os.getenv("GROQ_API_KEY", "").strip()
    gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip()

    if not groq_api_key:
        print("GROQ_API_KEY tidak ditemukan di environment. Abort.")
        return False

    print(f"Fetching current config dari {VANE_URL}/api/config ...")
    resp = requests.get(f"{VANE_URL}/api/config", timeout=15)
    resp.raise_for_status()

    model_providers = [
        {
            "id": str(uuid.uuid4()),
            "name": "Transformers",
            "type": "transformers",
            "config": {},
            "chatModels": [],
            "embeddingModels": [],
            "hash": "",
        },
        {
            "id": str(uuid.uuid4()),
            "name": "Groq",
            "type": "groq",
            "config": {"apiKey": groq_api_key},
            "chatModels": [],
            "embeddingModels": [],
            "hash": "",
        },
    ]

    if gemini_api_key:
        model_providers.append({
            "id": str(uuid.uuid4()),
            "name": "Gemini",
            "type": "gemini",
            "config": {"apiKey": gemini_api_key},
            "chatModels": [],
            "embeddingModels": [],
            "hash": "",
        })

    model_providers.append({
        "id": str(uuid.uuid4()),
        "name": "Ollama",
        "type": "ollama",
        "config": {"baseURL": OLLAMA_DOCKER_URL},
        "chatModels": [],
        "embeddingModels": [],
        "hash": "",
    })

    print("Updating setupComplete -> True ...")
    r1 = requests.post(f"{VANE_URL}/api/config", json={"key": "setupComplete", "value": True}, timeout=15)
    r1.raise_for_status()

    print(f"Updating modelProviders ({len(model_providers)} providers) ...")
    r2 = requests.post(f"{VANE_URL}/api/config", json={"key": "modelProviders", "value": model_providers}, timeout=20)
    r2.raise_for_status()

    prov_resp = requests.get(f"{VANE_URL}/api/providers", timeout=20)
    prov_resp.raise_for_status()
    providers = prov_resp.json().get("providers", [])
    print("Providers aktif di Vane:")
    for p in providers:
        c_count = len([m for m in p.get("chatModels", []) if m.get("key") != "error"])
        e_count = len([m for m in p.get("embeddingModels", []) if m.get("key") != "error"])
        print(f"  - {p.get('name')} ({p.get('id')}): chatModels={c_count}, embeddingModels={e_count}")

    print("Setup Vane v1.12.2 selesai.")
    return True


if __name__ == "__main__":
    setup()

