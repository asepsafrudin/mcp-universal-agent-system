#!/usr/bin/env python3
"""
Quantize Layer 2: Knowledge Abstractor.
Synthesizes LTM entries into structured Knowledge (Ontology).
"""
import os
import sys
import json
import asyncio
import psycopg
from google import genai

# Pastikan root repo ada di sys.path agar `scripts.load_env` bisa di-import
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scripts.load_env import load_env

load_env()

DB_PARAMS = {
    'host': '/var/run/postgresql',
    'port': os.environ.get("POSTGRES_PORT", 5433),
    'dbname': os.environ.get("POSTGRES_DB", "mcp_knowledge"),
    'user': os.environ.get("POSTGRES_USER", "mcp_user"),
    'password': os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")
}

def get_vertex_client():
    adc_path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    project_id = os.environ.get("GCP_PROJECT_ID", "mcp-gmail-482015")
    location = os.environ.get("GCP_LOCATION", "us-east1")
    if adc_path and os.path.exists(adc_path):
        return genai.Client(vertexai=True, project=project_id, location=location)
    return genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

async def fetch_recent_ltm(limit=20):
    try:
        async with await psycopg.AsyncConnection.connect(**DB_PARAMS) as conn:
            async with conn.cursor() as cur:
                await cur.execute("SELECT content FROM memories ORDER BY created_at DESC LIMIT %s", (limit,))
                rows = await cur.fetchall()
                return [row[0] for row in rows]
    except Exception as e:
        print(f"DB Error: {e}")
        return []

async def synthesize_knowledge(ltm_list):
    if not ltm_list: return None
    
    client = get_vertex_client()
    model_name = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
    
    combined_text = "\n---\n".join(ltm_list)
    prompt = f"""
    Analyze the following Long Term Memory (LTM) entries and extract higher-level Knowledge.
    
    LTM ENTRIES:
    {combined_text}
    
    TASK:
    1. Identify recurring patterns (e.g. repeated errors, common tasks).
    2. Define new Concepts or update existing ones.
    3. Formulate Rules or Best Practices based on these experiences.
    
    OUTPUT FORMAT (JSON):
    {{
        "new_patterns": [{{ "name": "...", "description": "...", "solution": "..." }}],
        "new_rules": ["Rule text"],
        "concepts_to_update": [{{ "name": "...", "update": "..." }}]
    }}
    """
    
    try:
        response = await client.aio.models.generate_content(model=model_name, contents=prompt)
        if not response or not response.text:
            return None
        clean_json = response.text.strip().replace("```json", "").replace("```", "").strip()
        return json.loads(clean_json)
    except Exception as e:
        print(f"Synthesis Error: {e}")
        print("Attempting fallback using AGY CLI...")
        import subprocess
        try:
            # Panggil AGY (Antigravity CLI) sebagai fallback
            result = subprocess.run(
                ['/home/aseps/.local/bin/agy', '--print', prompt],
                capture_output=True, text=True, timeout=180
            )
            if result.returncode == 0 and result.stdout:
                clean_json = result.stdout.strip().replace("```json", "").replace("```", "").strip()
                # Kadang CLI melempar output tambahan, kita cari blok json
                if "{" in clean_json and "}" in clean_json:
                    start_idx = clean_json.find("{")
                    end_idx = clean_json.rfind("}") + 1
                    clean_json = clean_json[start_idx:end_idx]
                return json.loads(clean_json)
            else:
                print(f"AGY Fallback Error: {result.stderr}")
                return None
        except Exception as fallback_err:
            print(f"AGY Fallback Exception: {fallback_err}")
            return None

def update_ontology(new_knowledge):
    path = "/home/aseps/MCP/storage/admin_data/ontology/ontology.json"
    if not os.path.exists(path):
        print("Ontology file not found.")
        return
        
    with open(path, 'r') as f:
        data = json.load(f)
    
    # Update patterns
    for p in new_knowledge.get("new_patterns", []):
        data["ontology"]["patterns"][p["name"]] = {
            "description": p["description"],
            "solution": p["solution"]
        }
    
    # Update rules
    for r in new_knowledge.get("new_rules", []):
        if r not in data["ontology"]["rules"].values():
            idx = len(data["ontology"]["rules"]) + 1
            data["ontology"]["rules"][f"R{idx}_Generated"] = r
            
    with open(path, 'w') as f:
        json.dump(data, f, indent=2)
    print("Ontology updated successfully.")

async def main():
    print("Fetching recent LTM entries...")
    ltm_list = await fetch_recent_ltm(30)
    if not ltm_list:
        print("No LTM entries to process.")
        return
        
    print(f"Synthesizing knowledge from {len(ltm_list)} entries...")
    new_knowledge = await synthesize_knowledge(ltm_list)
    
    if new_knowledge:
        update_ontology(new_knowledge)
    else:
        print("Failed to synthesize knowledge.")

if __name__ == "__main__":
    asyncio.run(main())
