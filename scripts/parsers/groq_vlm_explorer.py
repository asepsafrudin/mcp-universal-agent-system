import os
import sys
import base64
import requests
from dotenv import load_dotenv
from scripts.load_env import load_env

load_env()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

if not GROQ_API_KEY:
    print("Error: GROQ_API_KEY not found in /home/aseps/MCP/.env")
    sys.exit(1)

def encode_image(image_path):
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')

def query_groq_vlm(image_path, prompt, model_id="llama-3.2-11b-vision-preview"):
    print(f"\n--- Menguji Model Groq: {model_id} ---")
    API_URL = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }

    base64_image = encode_image(image_path)
    
    payload = {
        "model": model_id,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": prompt
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{base64_image}"
                        }
                    }
                ]
            }
        ],
        "max_tokens": 1024,
        "temperature": 0.1
    }

    try:
        response = requests.post(API_URL, headers=headers, json=payload)
        response.raise_for_status()
        result = response.json()
        print("Response berhasil diterima!")
        if "choices" in result:
            print("\n--- HASIL EKSTRAKSI ---")
            print(result["choices"][0]["message"]["content"])
            print("-----------------------\n")
        else:
            print(result)
            
    except requests.exceptions.HTTPError as e:
        print(f"HTTP Error: {e.response.status_code} - {e.response.text}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    # Menggunakan Halaman 3 yang sudah diekstrak sebelumnya
    test_img_path = "/tmp/test_vlm_table.jpg"
    
    if not os.path.exists(test_img_path):
        print(f"Gambar tidak ditemukan: {test_img_path}")
        sys.exit(1)
        
    prompt = "Tolong ekstrak tabel yang ada di gambar ini secara presisi dan ubah menjadi format Markdown."
    
    models_to_test = [
        "llama-3.2-11b-vision-preview", # maybe groq brought it back?
        "llama-3.2-11b-vision",
        "llama-3.2-90b-vision"
    ]
    
    for model in models_to_test:
        query_groq_vlm(test_img_path, prompt, model)
