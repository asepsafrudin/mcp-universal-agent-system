#!/usr/bin/env python3
"""
HF Inference Proxy — Adapter OpenAI-compatible untuk Hugging Face Inference API.
Menyediakan endpoint /v1/chat/completions yang bisa dipakai Cline sebagai custom API provider.

Cara pakai:
    python3 scripts/hf_inference_proxy.py [--port 8080] [--model Qwen/Qwen2.5-7B-Instruct]

Konfigurasi Cline:
    API Provider: OpenAI
    Base URL:     http://localhost:8080/v1
    API Key:      (isi apa saja, tidak divalidasi)
    Model:        Qwen/Qwen2.5-7B-Instruct
"""

import os
import sys
import json
import re
import time
import argparse
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse
from huggingface_hub import InferenceClient


# ─── Konfigurasi ───────────────────────────────────────────────────────────────

DEFAULT_MODEL = os.environ.get("HF_INFERENCE_MODEL", "Qwen/Qwen2.5-7B-Instruct")
DEFAULT_PORT = int(os.environ.get("HF_INFERENCE_PORT", "8080"))

# Baca token dari environment variable, fallback ke file .env.ai
HF_TOKEN = os.environ.get("HUGGINGFACE_API_KEY_CLINE_AGENTIC", "")
if not HF_TOKEN:
    env_paths = [
        "/home/aseps/MCP/config/env/.env.ai",
        os.path.join(os.path.dirname(__file__), "..", "config", "env", ".env.ai"),
    ]
    for env_path in env_paths:
        env_path = os.path.abspath(env_path)
        if os.path.exists(env_path):
            with open(env_path) as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("HUGGINGFACE_API_KEY_CLINE_AGENTIC="):
                        HF_TOKEN = line.split("=", 1)[1].strip().strip('"').strip("'")
                        break
            if HF_TOKEN:
                break

if not HF_TOKEN:
    print("⚠️  WARNING: HUGGINGFACE_API_KEY_CLINE_AGENTIC tidak ditemukan.")
    print("   Pastikan sudah terdefinisi di config/env/.env.ai")
else:
    print(f"🔑 HF Token loaded: {HF_TOKEN[:8]}...{HF_TOKEN[-4:]}")


# ─── Models known to support function calling ─────────────────────────────────
# Jika model tidak ada di sini, tools akan di-strip dari request.
TOOL_CALLING_MODELS = {
    "meta-llama/Llama-3.1-8B-Instruct",
    "meta-llama/Llama-3.1-70B-Instruct",
    "meta-llama/Llama-3.1-405B-Instruct",
    "deepseek-ai/DeepSeek-R1",
    "deepseek-ai/DeepSeek-V3",
    "mistralai/Mixtral-8x7B-Instruct-v0.1",
}


def supports_tools(model: str) -> bool:
    """Cek apakah model support function calling."""
    if model in TOOL_CALLING_MODELS:
        return True
    for key in TOOL_CALLING_MODELS:
        if key in model or model in key:
            return True
    return False


def strip_tools_from_request(body: dict) -> dict:
    """
    Hapus parameter tools/tool_choice dari request body.
    Inject system prompt bahwa tools tidak tersedia.
    """
    body = dict(body)  # shallow copy
    had_tools = "tools" in body or "tool_choice" in body

    if "tools" in body:
        del body["tools"]
    if "tool_choice" in body:
        del body["tool_choice"]

    if had_tools:
        # Inject system prompt bahwa tools tidak tersedia
        tools_note = {
            "role": "system",
            "content": "NOTE: Tool calling is NOT available for this model. Respond as a helpful assistant using plain text only. Do NOT attempt to call any tools or functions."
        }
        messages = list(body.get("messages", []))
        # Cek apakah sudah ada system prompt
        has_system = any(m.get("role") == "system" for m in messages)
        if has_system:
            # Sisipkan setelah system prompt pertama
            for i, m in enumerate(messages):
                if m.get("role") == "system":
                    messages.insert(i + 1, tools_note)
                    break
        else:
            messages.insert(0, tools_note)
        body["messages"] = messages

    return body


# ─── Context Window Registry ───────────────────────────────────────────────────

MODEL_CONTEXT_WINDOWS = {
    "Qwen/Qwen2.5-7B-Instruct": 32768,
    "Qwen/Qwen2.5-1.5B-Instruct": 32768,
    "Qwen/Qwen2.5-0.5B-Instruct": 32768,
    "Qwen/Qwen2.5-72B-Instruct": 32768,
    "Qwen/Qwen2.5-32B-Instruct": 32768,
    "Qwen/Qwen2.5-14B-Instruct": 32768,
    "meta-llama/Llama-3.2-1B-Instruct": 131072,
    "meta-llama/Llama-3.2-3B-Instruct": 131072,
    "meta-llama/Llama-3.1-8B-Instruct": 131072,
    "meta-llama/Llama-3.1-70B-Instruct": 131072,
    "meta-llama/Llama-3.1-405B-Instruct": 131072,
    "deepseek-ai/DeepSeek-R1": 131072,
    "deepseek-ai/DeepSeek-V3": 131072,
    "mistralai/Mistral-7B-Instruct-v0.3": 32768,
    "mistralai/Mixtral-8x7B-Instruct-v0.1": 32768,
    "google/gemma-2-2b-it": 8192,
    "google/gemma-2-9b-it": 8192,
    "google/gemma-2-27b-it": 8192,
    "microsoft/Phi-3-mini-4k-instruct": 4096,
    "microsoft/Phi-3-mini-128k-instruct": 131072,
    "microsoft/Phi-3-medium-4k-instruct": 4096,
    "microsoft/Phi-3-medium-128k-instruct": 131072,
}

DEFAULT_CONTEXT_WINDOW = 32768
RESPONSE_SAFETY_MARGIN = 2048


def get_context_window(model: str) -> int:
    if model in MODEL_CONTEXT_WINDOWS:
        return MODEL_CONTEXT_WINDOWS[model]
    for key, value in MODEL_CONTEXT_WINDOWS.items():
        if key in model or model in key:
            return value
    return DEFAULT_CONTEXT_WINDOW


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, len(text) // 3)


def count_messages_tokens(messages: list) -> int:
    total = 0
    for msg in messages:
        total += estimate_tokens(msg.get("role", ""))
        total += estimate_tokens(msg.get("content", ""))
        total += 4
    return total


def truncate_messages(messages: list, max_context_tokens: int, max_new_tokens: int) -> list:
    if not messages:
        return messages

    max_allowed = max_context_tokens - max_new_tokens
    if max_allowed <= 0:
        max_allowed = max(1000, max_context_tokens - 512)

    system_msgs = [m for m in messages if m.get("role") == "system"]
    non_system_msgs = [m for m in messages if m.get("role") != "system"]

    system_tokens = count_messages_tokens(system_msgs)

    if system_tokens > max_allowed * 0.5:
        max_system_chars = (max_allowed // 2) * 3
        truncated_system = []
        for msg in system_msgs:
            content = msg.get("content", "")
            if len(content) > max_system_chars:
                content = content[:max_system_chars] + "\n\n[CONTEXT TRUNCATED...]"
            truncated_system.append({**msg, "content": content})
        system_msgs = truncated_system
        system_tokens = count_messages_tokens(system_msgs)

    remaining = max_allowed - system_tokens

    if remaining <= 0:
        last_msg = non_system_msgs[-1] if non_system_msgs else {"role": "user", "content": ""}
        last_content = last_msg.get("content", "")
        max_chars = max(100, remaining * 3)
        if len(last_content) > max_chars:
            last_msg = {**last_msg, "content": last_content[:max_chars] + "\n\n[TRUNCATED]"}
        return system_msgs + [last_msg]

    result = []
    used_tokens = 0
    for msg in reversed(non_system_msgs):
        msg_tokens = count_messages_tokens([msg])
        if used_tokens + msg_tokens <= remaining:
            result.insert(0, msg)
            used_tokens += msg_tokens
        else:
            content = msg.get("content", "")
            available_chars = (remaining - used_tokens) * 3
            if available_chars > 50:
                truncated_content = content[:int(available_chars)] + "\n\n[TRUNCATED]"
                result.insert(0, {**msg, "content": truncated_content})
            break

    return system_msgs + result


# ─── HTTP Handler ──────────────────────────────────────────────────────────────

class HFProxyHandler(BaseHTTPRequestHandler):
    """HTTP handler yang menyediakan endpoint OpenAI-compatible."""

    def log_message(self, format, *args):
        sys.stderr.write(f"[HF Proxy] {args[0]} {args[1]} {args[2]}\n")

    def _send_json(self, status_code, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(self, status_code, message):
        self._send_json(status_code, {
            "error": {"message": message, "type": "invalid_request_error", "code": status_code}
        })

    def _send_sse(self, data_dict, event=None):
        """Kirim satu SSE event."""
        prefix = f"event: {event}\n" if event else ""
        line = f"{prefix}data: {json.dumps(data_dict, ensure_ascii=False)}\n\n"
        self.wfile.write(line.encode("utf-8"))
        self.wfile.flush()

    def _call_hf_inference(self, model, messages, max_tokens, temperature, top_p, had_tools=False):
        client = InferenceClient(model=model, token=HF_TOKEN)
        response = client.chat.completions.create(
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            top_p=top_p,
        )
        message = {
            "role": "assistant",
            "content": response.choices[0].message.content,
        }
        # Explicitly set tool_calls to null if tools were originally in the request
        # This prevents Cline from entering a thinking loop waiting for tool calls
        if had_tools:
            message["tool_calls"] = None

        return {
            "id": response.id,
            "object": "chat.completion",
            "created": response.created,
            "model": response.model,
            "choices": [
                {
                    "index": 0,
                    "message": message,
                    "finish_reason": response.choices[0].finish_reason,
                }
            ],
            "usage": {
                "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
                "completion_tokens": response.usage.completion_tokens if response.usage else 0,
                "total_tokens": response.usage.total_tokens if response.usage else 0,
            },
        }

    def _call_hf_inference_streaming(self, model, messages, max_tokens, temperature, top_p, had_tools=False):
        """
        Panggil HF Inference API dalam mode streaming.
        Yield dict per event: {"type": "delta"/"done"/"error", ...}
        """
        client = InferenceClient(model=model, token=HF_TOKEN)
        stream = client.chat.completions.create(
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            top_p=top_p,
            stream=True,
        )

        response_id = None
        response_model = None
        response_created = None
        full_content = ""

        for chunk in stream:
            if response_id is None:
                response_id = chunk.id
            if response_model is None:
                response_model = chunk.model
            if response_created is None:
                response_created = chunk.created

            if chunk.choices and len(chunk.choices) > 0:
                delta = chunk.choices[0].delta
                if delta and delta.content:
                    full_content += delta.content
                    yield {
                        "type": "delta",
                        "id": response_id,
                        "model": response_model,
                        "created": response_created,
                        "content": delta.content,
                    }

                finish_reason = chunk.choices[0].finish_reason
                if finish_reason:
                    yield {
                        "type": "done",
                        "id": response_id,
                        "model": response_model,
                        "created": response_created,
                        "content": full_content,
                        "finish_reason": finish_reason,
                    }
                    return

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path in ("/v1/models", "/models"):
            models = [
                {"id": "Qwen/Qwen2.5-7B-Instruct", "object": "model", "created": 1700000000, "owned_by": "Qwen"},
                {"id": "Qwen/Qwen2.5-1.5B-Instruct", "object": "model", "created": 1700000000, "owned_by": "Qwen"},
                {"id": "meta-llama/Llama-3.2-1B-Instruct", "object": "model", "created": 1700000000, "owned_by": "meta"},
                {"id": "meta-llama/Llama-3.1-8B-Instruct", "object": "model", "created": 1700000000, "owned_by": "meta"},
                {"id": "deepseek-ai/DeepSeek-R1", "object": "model", "created": 1700000000, "owned_by": "deepseek-ai"},
            ]
            self._send_json(200, {"object": "list", "data": models})
            return

        elif parsed.path in ("/health", "/"):
            self._send_json(200, {
                "status": "ok",
                "service": "hf-inference-proxy",
                "default_model": self.server.default_model,
                "hf_token_set": bool(HF_TOKEN)
            })
            return

        self._send_error_json(404, f"Not Found: {parsed.path}")

    def do_POST(self):
        parsed = urlparse(self.path)

        if parsed.path not in ("/v1/chat/completions", "/chat/completions"):
            self._send_error_json(404, f"Not Found: {parsed.path}")
            return

        content_length = int(self.headers.get("Content-Length", 0))
        if content_length == 0:
            self._send_error_json(400, "Request body is empty")
            return

        try:
            body = json.loads(self.rfile.read(content_length))
        except json.JSONDecodeError:
            self._send_error_json(400, "Invalid JSON in request body")
            return

        model = body.get("model", self.server.default_model)
        stream = body.get("stream", False)

        # ─── Tool Calling Handling ─────────────────────────────────────────────
        # Jika model tidak support function calling, strip tools dari request
        # untuk mencegah thinking loop di Cline.
        had_tools = "tools" in body or "tool_choice" in body
        if not supports_tools(model) and had_tools:
            sys.stderr.write(f"[HF Proxy] Stripping tools from request for model {model}\n")
            body = strip_tools_from_request(body)

        messages = body.get("messages", [])
        max_tokens = body.get("max_tokens", 1024)
        temperature = body.get("temperature", 0.7)
        top_p = body.get("top_p", 0.95)

        if not messages:
            self._send_error_json(400, "messages field is required")
            return

        # ─── Context Window Management ───────────────────────────────────────
        context_window = get_context_window(model)
        estimated_input = count_messages_tokens(messages)
        estimated_total = estimated_input + max_tokens

        sys.stderr.write(
            f"[HF Proxy] Model: {model} | Stream: {stream} | "
            f"Context: {context_window} | Input: ~{estimated_input} | "
            f"max_tokens: {max_tokens}\n"
        )

        if estimated_total > context_window:
            if max_tokens > RESPONSE_SAFETY_MARGIN:
                new_max_tokens = max(256, context_window - estimated_input - 512)
                if new_max_tokens < max_tokens:
                    sys.stderr.write(f"[HF Proxy] Reducing max_tokens: {max_tokens} → {new_max_tokens}\n")
                    max_tokens = new_max_tokens

            estimated_total = estimated_input + max_tokens
            if estimated_total > context_window:
                sys.stderr.write(f"[HF Proxy] Truncating messages: {len(messages)} msgs, ~{estimated_input} tokens\n")
                messages = truncate_messages(messages, context_window, max_tokens)
                sys.stderr.write(f"[HF Proxy] After truncation: {len(messages)} msgs, ~{count_messages_tokens(messages)} tokens\n")

        # ─── Streaming Mode ──────────────────────────────────────────────────
        if stream:
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()

                for event in self._call_hf_inference_streaming(model, messages, max_tokens, temperature, top_p, had_tools=had_tools):
                    if event["type"] == "delta":
                        sse_data = {
                            "id": event["id"],
                            "object": "chat.completion.chunk",
                            "created": event["created"],
                            "model": event["model"],
                            "choices": [
                                {
                                    "index": 0,
                                    "delta": {"content": event["content"]},
                                    "finish_reason": None,
                                }
                            ],
                        }
                        self._send_sse(sse_data)
                    elif event["type"] == "done":
                        # Kirim chunk terakhir dengan finish_reason
                        sse_data = {
                            "id": event["id"],
                            "object": "chat.completion.chunk",
                            "created": event["created"],
                            "model": event["model"],
                            "choices": [
                                {
                                    "index": 0,
                                    "delta": {},
                                    "finish_reason": event["finish_reason"],
                                }
                            ],
                        }
                        self._send_sse(sse_data)
                        # Kirim usage di [DONE] event
                        prompt_tokens = count_messages_tokens(messages)
                        completion_tokens = estimate_tokens(event["content"])
                        usage_sse = {
                            "id": event["id"],
                            "object": "chat.completion.chunk",
                            "created": event["created"],
                            "model": event["model"],
                            "choices": [],
                            "usage": {
                                "prompt_tokens": prompt_tokens,
                                "completion_tokens": completion_tokens,
                                "total_tokens": prompt_tokens + completion_tokens,
                            },
                        }
                        self._send_sse(usage_sse)

                # Akhiri stream
                self._send_sse({}, event=None)
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()

            except Exception as e:
                error_sse = {
                    "id": f"chatcmpl-{int(time.time())}",
                    "object": "chat.completion.chunk",
                    "created": int(time.time()),
                    "model": model,
                    "choices": [
                        {
                            "index": 0,
                            "delta": {},
                            "finish_reason": "error",
                        }
                    ],
                }
                error_sse_body = f"data: {json.dumps(error_sse, ensure_ascii=False)}\n\ndata: [DONE]\n\n"
                self.wfile.write(error_sse_body.encode("utf-8"))
                self.wfile.flush()

        # ─── Non-Streaming Mode ──────────────────────────────────────────────
        else:
            try:
                result = self._call_hf_inference(model, messages, max_tokens, temperature, top_p, had_tools=had_tools)
                self._send_json(200, result)
            except Exception as e:
                self._send_error_json(502, f"HF Inference API error: {e}")


# ─── Main ──────────────────────────────────────────────────────────────────────

class ThreadedHTTPServer(HTTPServer):
    def __init__(self, server_address, RequestHandlerClass, default_model):
        self.default_model = default_model
        super().__init__(server_address, RequestHandlerClass)


def main():
    parser = argparse.ArgumentParser(description="HF Inference Proxy — OpenAI-compatible adapter")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"Port (default: {DEFAULT_PORT})")
    parser.add_argument("--model", type=str, default=DEFAULT_MODEL, help=f"Default model (default: {DEFAULT_MODEL})")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host (default: 127.0.0.1)")
    args = parser.parse_args()

    server = ThreadedHTTPServer(
        (args.host, args.port),
        HFProxyHandler,
        default_model=args.model,
    )

    print(f"🚀  HF Inference Proxy running on http://{args.host}:{args.port}")
    print(f"📦  Default model: {args.model}")
    print(f"🔑  HF Token set: {bool(HF_TOKEN)}")
    print(f"📡  SSE Streaming: ✅ Enabled")
    print()
    print("─" * 55)
    print("📋  KONFIGURASI CLINE:")
    print("     API Provider:  OpenAI")
    print(f"     Base URL:      http://{args.host}:{args.port}/v1")
    print("     API Key:       (isi apa saja)")
    print(f"     Model:         {args.model}")
    print("─" * 55)
    print()
    print("Press Ctrl+C to stop.")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.server_close()


if __name__ == "__main__":
    main()