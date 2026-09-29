import os
import sys
import base64
import requests
from dotenv import load_dotenv

# Load Hugging Face Token
load_env()
HF_TOKEN = os.getenv("HF_TOKEN")

if not HF_TOKEN:
    print("Error: HF_TOKEN not found in .env")
    sys.exit(1)

def encode_image(image_path):
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')

def query_huggingface_vlm(image_path, prompt, model_id="Qwen/Qwen2-VL-7B-Instruct"):
    """
    Query a Hugging Face Vision-Language Model via Serverless Inference API.
    """
    print(f"\n--- Menguji Model: {model_id} ---")
    API_URL = f"https://api-inference.huggingface.co/models/{model_id}/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {HF_TOKEN}",
        "Content-Type": "application/json"
    }

    base64_image = encode_image(image_path)
    
    # Format payload typically follows OpenAI's Chat Completions format for modern VLM endpoints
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
    # Siapkan file uji coba (Halaman ke-3 PDF yang berisi tabel)
    pdf_path = "/home/aseps/MCP/workspace/SIP-DADES/storage/raw/regulasi/Perbup ADD No 1 Tahun 2026.pdf"
    test_img_path = "/tmp/test_vlm_table.jpg"
    
    print("Menyiapkan gambar sampel (Halaman 3)...")
    from pdf2image import convert_from_path
from scripts.load_env import load_env
    images = convert_from_path(pdf_path, first_page=3, last_page=3, dpi=200)
    if images:
        images[0].save(test_img_path, "JPEG")
        print(f"Gambar disimpan di {test_img_path}")
        
        prompt = "Extract the table from this image. Output the result in standard Markdown format."
        
        # Uji coba beberapa model populer
        models_to_test = [
            "Qwen/Qwen2-VL-7B-Instruct",
            "meta-llama/Llama-3.2-11B-Vision-Instruct"
        ]
        
        for model in models_to_test:
            query_huggingface_vlm(test_img_path, prompt, model)
            
    else:
        print("Gagal mengekstrak halaman 3 dari PDF.")
