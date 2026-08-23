import os
import base64
import requests
import gradio as gr

def encode_image(image_path):
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')

def proxy_vlm(image_file, prompt, model_id):
    HF_TOKEN = os.getenv("HF_TOKEN")
    if not HF_TOKEN:
        return "Error: HF_TOKEN is not set in the Space secrets."
    
    API_URL = f"https://api-inference.huggingface.co/models/{model_id}/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {HF_TOKEN}",
        "Content-Type": "application/json"
    }

    try:
        base64_image = encode_image(image_file)
        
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
        
        response = requests.post(API_URL, headers=headers, json=payload)
        response.raise_for_status()
        result = response.json()
        
        if "choices" in result:
            return result["choices"][0]["message"]["content"]
        else:
            return str(result)
            
    except Exception as e:
        return f"Error: {str(e)}"

# Define Gradio interface
iface = gr.Interface(
    fn=proxy_vlm,
    inputs=[
        gr.Image(type="filepath", label="Upload Image"),
        gr.Textbox(lines=2, placeholder="Enter prompt here...", label="Prompt"),
        gr.Dropdown(
            choices=["Qwen/Qwen2-VL-7B-Instruct", "meta-llama/Llama-3.2-11B-Vision-Instruct"],
            value="Qwen/Qwen2-VL-7B-Instruct",
            label="Model ID"
        )
    ],
    outputs=gr.Markdown(label="VLM Output"),
    title="Hugging Face VLM Proxy",
    description="A lightweight proxy to forward requests to the Hugging Face Serverless Inference API."
)

if __name__ == "__main__":
    iface.launch()
