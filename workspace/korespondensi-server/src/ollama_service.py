import json
import requests
import os
import re
from typing import Dict, Any, Optional
from pathlib import Path
try:
    from groq import Groq
except ImportError:
    Groq = None

# Load config from .env.ai if not already loaded
ai_env_path = Path("/home/aseps/MCP/config/env/.env.ai")
if ai_env_path.exists():
    try:
        with open(ai_env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    except Exception:
        pass

# Configuration
OLLAMA_URL = os.getenv("OLLAMA_URL", "https://ollama.supd2.net/api/generate")
if not OLLAMA_URL.endswith("/api/generate"):
    OLLAMA_URL = f"{OLLAMA_URL.rstrip('/')}/api/generate"
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:7b")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

def generate_document_summary(text: str, tone: str = "formal", provider: str = "auto") -> Optional[str]:
    """
    Generate document summary with multi-provider fallback.
    Priority: Groq -> Gemini -> Anthropic -> Ollama (Local)
    """
    if not text or len(text.strip()) < 50:
        return None

    truncated_text = " ".join(text.split()[:2000]) # Increased context window

    if tone == "custom" or "siapa" in text.lower() or "pejabat" in text.lower() or "siapa nama" in text.lower():
        prompt = text
    elif tone == "eksekutif":
        prompt = f"Sebagai asisten pimpinan pemerintahan, buat Ringkasan Eksekutif (maksimal 3 kalimat) yang menyoroti poin substansial dari dokumen berikut:\n\n{truncated_text}"
    elif tone == "kritis":
        prompt = f"Sebagai auditor tata naskah dinas, lakukan analisis kritis dan soroti potensi masalah atau poin krusial dari:\n\n{truncated_text}"
    else:
        prompt = (
            "Buat rangkuman formal dalam 1 paragraf padat. "
            "WAJIB: Sebutkan rujukan surat lain (Jenis/Nomor/Tgl/Hal) jika ditemukan di awal teks.\n"
            f"Teks Dokumen:\n\n{truncated_text}"
        )

    # 1. Groq (Primary Cloud)
    if provider in ["auto", "groq"]:
        res = _generate_groq(prompt)
        if res: return res

    # 2. OpenAI / DeepSeek (Secondary Cloud)
    if provider in ["auto", "openai", "deepseek"]:
        res = _generate_openai_compatible(prompt)
        if res: return res

    # 3. RunPod Serverless GPU (Dedicated Fallback)
    if provider in ["auto", "runpod"]:
        res = _generate_runpod(prompt)
        if res: return res

    # 4. Anthropic (Proxy)
    if provider in ["auto", "anthropic"]:
        res = _generate_anthropic_proxy(prompt)
        if res: return res

    # 5. Gemini (Tertiary Cloud)
    if provider in ["auto", "gemini"]:
        res = _generate_gemini(prompt)
        if res: return res

    # 6. Ollama Colab (Remote Colab Tunnel)
    return _generate_ollama(prompt)

def _generate_runpod(prompt: str) -> Optional[str]:
    """RunPod Serverless GPU Inference Fallback."""
    api_key = os.getenv("RUNPOD_API_KEY")
    endpoint_id = os.getenv("RUNPOD_ENDPOINT_ID")
    if not api_key or not endpoint_id:
        return None
    try:
        url = f"https://api.runpod.ai/v2/{endpoint_id}/runsync"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "input": {
                "prompt": prompt,
                "model": os.getenv("OLLAMA_MODEL", "qwen2.5-coder:7b")
            }
        }
        res = requests.post(url, headers=headers, json=payload, timeout=30)
        if res.status_code == 200:
            data = res.json()
            output = data.get("output")
            if isinstance(output, str) and output.strip():
                return output.strip()
            elif isinstance(output, dict):
                return output.get("response") or output.get("text") or output.get("output")
    except Exception as e:
        pass
    return None

def _generate_groq(prompt: str) -> Optional[str]:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key: return None
    
    candidate_models = [
        os.getenv("GROQ_MODEL", "llama-3.1-8b-instant"),
        "llama-3.1-8b-instant",
        "llama3-70b-8192",
        "mixtral-8x7b-32768",
        "gemma2-9b-it"
    ]
    
    for m in candidate_models:
        try:
            client = Groq(api_key=api_key)
            chat_completion = client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model=m,
                temperature=0.3,
                max_tokens=600
            )
            content = chat_completion.choices[0].message.content
            if content:
                content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL)
                return content.strip()
        except Exception:
            continue
            
    return None

def _generate_openai_compatible(prompt: str) -> Optional[str]:
    """Fallback ke OpenAI / DeepSeek jika Groq limit."""
    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=openai_key)
            res = client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model="gpt-4o-mini",
                max_tokens=600,
                temperature=0.3
            )
            content = res.choices[0].message.content
            if content:
                return content.strip()
        except Exception:
            pass

    deepseek_key = os.getenv("DEEPSEEK_API_KEY")
    if deepseek_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=deepseek_key, base_url="https://api.deepseek.com")
            res = client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model="deepseek-chat",
                max_tokens=600,
                temperature=0.3
            )
            content = res.choices[0].message.content
            if content:
                return content.strip()
        except Exception:
            pass

    return None

def _generate_anthropic_proxy(prompt: str) -> Optional[str]:
    base_url = os.getenv("ANTHROPIC_BASE_URL")
    api_key = os.getenv("ANTHROPIC_AUTH_TOKEN")
    if not api_key or not base_url: return None
    
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json"
    }
    payload = {
        "model": os.getenv("ANTHROPIC_DEFAULT_SONNET_MODEL", "claude-3-5-sonnet-20240620"),
        "max_tokens": 1024,
        "messages": [{"role": "user", "content": prompt}]
    }
    
    try:
        # Note: adjust URL if the proxy expects different endpoint structure
        url = f"{base_url.rstrip('/')}/v1/messages"
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        if response.status_code == 200:
            content = response.json().get("content", [{}])[0].get("text")
            return content.strip() if content else None
        print(f"⚠️ Anthropic Proxy Error ({response.status_code}): {response.text}")
    except Exception as e:
        print(f"⚠️ Anthropic Proxy Connection Error: {e}")
    return None

def _generate_gemini(prompt: str) -> Optional[str]:
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key: return None
    
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt
        )
        content = response.text.strip() if response.text else ""
        # Strip thinking blocks
        content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL)
        return content.strip() if content else None
    except Exception as e:
        # Fallback to legacy if genai fails
        try:
            import google.generativeai as genai_legacy
            genai_legacy.configure(api_key=api_key)
            model = genai_legacy.GenerativeModel(GEMINI_MODEL)
            response = model.generate_content(prompt)
            return response.text.strip()
        except Exception as e2:
            print(f"⚠️ Gemini Error: {e2}")
    return None

def _generate_ollama(prompt: str) -> Optional[str]:
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.3}
    }
    try:
        response = requests.post(OLLAMA_URL, json=payload, timeout=8)
        if response.status_code == 200 and "application/json" in response.headers.get("Content-Type", ""):
            content = response.json().get("response", "").strip()
            content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL)
            return content
    except Exception as e:
        logger.debug(f"Ollama inference unavailable ({e}), using next fallback.")
    return None


def analyze_document_image_vlm(image_base64_list: list, prompt: str, model: str = "minicpm-v:8b") -> Optional[str]:
    """
    Kirim gambar scan dokumen / lembar disposisi langsung ke Vision-Language Model (MiniCPM-V 8B)
    di Colab GPU untuk ekstraksi visual tingkat tinggi (termasuk tulisan tangan & centang disposisi).
    Fail-fast ke Local Tesseract jika Colab offline/timeout.
    """
    if not image_base64_list:
        return None
        
    payload = {
        "model": model,
        "prompt": prompt,
        "images": image_base64_list,
        "stream": False,
        "options": {"temperature": 0.2}
    }
    try:
        response = requests.post(OLLAMA_URL, json=payload, timeout=8)
        if response.status_code == 200 and "application/json" in response.headers.get("Content-Type", ""):
            content = response.json().get("response", "").strip()
            content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL)
            return content
        else:
            logger.warning(f"VLM Ollama offline (HTTP {response.status_code}), switching to Tesseract OCR fallback.")
    except Exception as e:
        logger.warning(f"VLM Ollama unreachable ({e}), switching to Tesseract OCR fallback.")
    return None


