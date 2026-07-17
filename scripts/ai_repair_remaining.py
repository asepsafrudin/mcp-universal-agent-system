#!/usr/bin/env python3
"""
ai_repair_remaining.py — TASK-104
==================================
Uses Gemini API to automatically repair the remaining Python files with docstring/try corruption.
"""

from __future__ import annotations
import os
import sys
import time
from pathlib import Path
from google import genai
from google.genai import types
from scripts.load_env import load_env

TOKEN = "***REMOVED***"

def walk_fast(root: Path):
    skip_dirs = {".git", ".venv", "venv", "node_modules", "__pycache__", "brain", ".pytest_cache", ".serena"}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        for f in filenames:
            if f.endswith(".py") and "repair_removed" not in f and "brute_force" not in f and "ai_repair" not in f and "deterministic_repair" not in f:
                yield Path(dirpath) / f

def get_gemini_client():
    load_env()
    api_key = os.environ.get("GEMINI_API_KEY")
    return genai.Client(api_key=api_key)

def repair_file_with_ai(client: genai.Client, path: Path, src: str) -> str | None:
    model_name = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
    
    # We only send the surrounding context of the corrupted lines to make it extremely cheap, fast and robust.
    # But wait, to ensure it doesn't hallucinate other code changes, we can ask it to return only the replacement lines,
    # or the entire file. The entire file is safer if we instruct it to change absolutely nothing else.
    # Let's ask it to return the entire repaired code of the file.
    
    prompt = f"""
You are an expert Python developer and debugger.
The following Python file has been corrupted by a regex replacement tool. All docstring delimiters (`\"\"\"`), docstring headers like `Args:` or `Returns:`, and some `try:` statements have been replaced with the token `{TOKEN}`.
Additionally, the indentation on those lines may have been stripped or mangled, causing SyntaxErrors.

Your task:
1. Replace all `{TOKEN}` occurrences with the correct syntax:
   - Double check whether it should be `\"\"\"`, `try:`, `Args:`, or `Returns:`.
   - Restore the correct indentation matching the surrounding code block.
2. Ensure the resulting code is syntactically valid and compiles.
3. DO NOT change, add, delete, or optimize any other code in the file. Keep everything else exactly as is.
4. Return ONLY the complete repaired Python code. Do not wrap it in markdown code blocks like ```python. Just output the raw python code.

FILE NAME: {path.name}
CORRUPTED PYTHON FILE CONTENT:
```python
{src}
```
"""
    
    try:
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.0,
            )
        )
        if response and response.text:
            cleaned = response.text.strip()
            # If the model wrapped it in ```python anyway, strip it
            if cleaned.startswith("```python"):
                cleaned = cleaned[9:].strip()
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3].strip()
            return cleaned
    except Exception as e:
        print(f"    Gemini API error for {path.name}: {e}")
        
    return None

def main():
    client = get_gemini_client()
    root = Path(__file__).resolve().parent.parent
    
    impacted = []
    for path in walk_fast(root):
        src = path.read_text(encoding="utf-8", errors="replace")
        if TOKEN in src:
            # Skip if it is only intentional tokens
            intentional_only = True
            for line in src.splitlines():
                if TOKEN in line:
                    if not any(k in line for k in ("REMOVED_SECRET", "REMOVED_DB_URL", "REMOVED_TOKEN")):
                        intentional_only = False
                        break
            if not intentional_only:
                impacted.append(path)
            
    print(f"Found {len(impacted)} corrupted files to repair with Gemini.")
    
    solved = 0
    failed = []
    
    for path in impacted:
        src = path.read_text(encoding="utf-8")
        print(f"Repairing {path.relative_to(root)}...")
        
        # We will retry up to 2 times
        repaired = None
        for attempt in range(2):
            repaired = repair_file_with_ai(client, path, src)
            if repaired:
                try:
                    compile(repaired, str(path), "exec")
                    break
                except SyntaxError as e:
                    print(f"  Attempt {attempt + 1} failed compilation: line {e.lineno} - {e.msg}")
                    repaired = None
            time.sleep(1.0)
            
        if repaired:
            path.write_text(repaired, encoding="utf-8")
            print(f"  [OK] Successfully repaired and compiled {path.relative_to(root)}")
            solved += 1
        else:
            print(f"  [FAILED] Could not repair {path.relative_to(root)}")
            failed.append(path)
            
    print(f"\nAI Repair completed. Solved: {solved}/{len(impacted)} files.")
    if failed:
        print(f"Failed files ({len(failed)}):")
        for path in failed:
            print(f"  {path.relative_to(root)}")

if __name__ == "__main__":
    main()
