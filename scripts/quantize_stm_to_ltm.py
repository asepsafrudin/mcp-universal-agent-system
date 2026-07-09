#!/usr/bin/env python3
"""
Quantize STM to LTM using Google Vertex AI (SDK 2.0).
Layer 1: Semantic Compression for MCP Memory Distillation.
"""
import os
import sys
import json
import argparse
import asyncio
from google import genai

# Load .env
try:
    from dotenv import load_dotenv
    from scripts.load_env import load_env
    load_env()
except ImportError:
    pass

def get_vertex_client():
    adc_path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    project_id = os.environ.get("GCP_PROJECT_ID", "mcp-gmail-482015")
    location = os.environ.get("GCP_LOCATION", "us-east1")
    
    if adc_path and os.path.exists(adc_path):
        return genai.Client(
            vertexai=True,
            project=project_id,
            location=location
        ), f"Vertex AI (Project: {project_id})"
    
    # Fallback to AI Key
    api_key = os.environ.get("GEMINI_API_KEY")
    if api_key:
        return genai.Client(api_key=api_key), "Google AI (API Key)"
    
    return None, None

async def quantize_stm_async(text):
    client, provider_info = get_vertex_client()
    if not client:
        return None, "No valid API Key or Vertex AI credentials found."

    model_name = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
    
    prompt = f"""
    You are a Memory Distillation Agent. Your task is to compress raw Short Term Memory (STM) 
    into a dense Long Term Memory (LTM) entry.
    
    RAW STM:
    ---
    {text}
    ---
    
    INSTRUCTIONS:
    1. Remove all noise (greetings, conversational filler, repetitive code).
    2. Extract core facts and key entities.
    3. Synthesize the essence into a dense content summary.
    4. Detect the outcome (Success/Fail/In-Progress).
    
    OUTPUT FORMAT (JSON ONLY):
    {{
        "dense_content": "A high-density summary of what happened and what was learned.",
        "entities": ["list", "of", "key", "entities"],
        "facts": ["fact 1", "fact 2"],
        "outcome": "success|fail|in_progress"
    }}
***REMOVED***

    try:
        response = await client.aio.models.generate_content(
            model=model_name,
            contents=prompt
        )
        
        # Extract text content
        raw_output = response.text
        # Clean response if it contains markdown code blocks
        clean_json = raw_output.strip().replace("```json", "").replace("```", "").strip()
        return json.loads(clean_json), provider_info
    except Exception as e:
        return None, f"Error during quantization with {provider_info}: {e}"

def main():
    parser = argparse.ArgumentParser(description="Quantize raw STM into dense LTM entry using Vertex AI.")
    parser.add_argument("input_file", help="Path to raw text file containing STM.")
    parser.add_argument("--output", "-o", help="Path to save quantized JSON.")
    
    args = parser.parse_args()

    if not os.path.exists(args.input_file):
        print(f"Error: File {args.input_file} not found.")
        sys.exit(1)

    with open(args.input_file, 'r') as f:
        raw_text = f.read()

    print(f"Distilling {len(raw_text)} bytes of STM...")
    
    result, info = asyncio.run(quantize_stm_async(raw_text))

    if result:
        print(f"Quantization success via {info}")
        output_json = json.dumps(result, indent=2)
        if args.output:
            with open(args.output, 'w') as f:
                f.write(output_json)
            print(f"Quantized memory saved to {args.output}")
        else:
            print("\n--- QUANTIZED RESULT ---")
            print(output_json)
    else:
        print(f"Failed to quantize memory: {info}")
        sys.exit(1)

if __name__ == "__main__":
    main()
