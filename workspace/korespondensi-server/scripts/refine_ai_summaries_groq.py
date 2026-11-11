
import os
import psycopg2
import json
from groq import Groq
from dotenv import load_dotenv

# Load environment
# TASK-154: config/env is the single source; the root .env was retired to
# .env.deprecated.20260929. Local relative paths stay first, then the
# consolidated domains holding GROQ/GEMINI and infra credentials.
env_paths = [
    ".env",
    "../.env",
    "../../.env",
    "/home/aseps/MCP/config/env/.env.ai",
    "/home/aseps/MCP/config/env/.env.core",
    "/home/aseps/MCP/config/env/.env.cloud",
]
for p in env_paths:
    if os.path.exists(p):
        load_dotenv(p)
        if os.getenv("GROQ_API_KEY"): break

client = Groq(api_key=os.getenv("GROQ_API_KEY"))

def refine_summary(text):
    if not text or len(text) < 20: return text
    
    prompt = f"""
    You are a professional administrative assistant. 
    Refine the following document summary. 
    TASK:
    1. Remove OCR noise (e.g., bits of headers like "KEMENTERIAN DALAM NEGERI", "DIREKTORAT JENDERAL", "Ss", "Wa 2) S", etc.)
    2. Rewrite into a clean, professional "Executive Summary" style in Indonesian.
    3. Keep it concise (max 3 sentences).
    4. Focus on the core substance: Who is reporting what to whom, and what is the subject.
    5. Do not add any conversational filler.
    
    ORIGINAL TEXT:
    {text}
    
    REFINED SUMMARY:
    """
    
    try:
        completion = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=256
        )
        return completion.choices[0].message.content.strip()
    except Exception as e:
        print(f"Error refining: {e}")
        return text

def process_all_summaries():
    conn = psycopg2.connect("postgresql://mcp_user:mcp_password_2024@localhost:5433/mcp_knowledge")
    cur = conn.cursor()
    
    cur.execute("SELECT doc_id, context_summary FROM mcp_korespondensi_unified WHERE context_summary IS NOT NULL")
    rows = cur.fetchall()
    
    print(f"Processing {len(rows)} summaries...")
    
    for doc_id, summary in rows:
        # Skip already cleaned ones if they look very short or we just did them
        if "Rangkuman formal" not in summary and len(summary) < 200 and doc_id != 'PUU02042026_0004.pdf':
            # Optionally skip, but user asked for scan and clean
            pass
            
        refined = refine_summary(summary)
        
        if refined != summary:
            print(f"Updating {doc_id}...")
            cur.execute("UPDATE mcp_korespondensi_unified SET context_summary = %s WHERE doc_id = %s", (refined, doc_id))
            conn.commit()
            
    cur.close()
    conn.close()
    print("Done!")

if __name__ == "__main__":
    process_all_summaries()
