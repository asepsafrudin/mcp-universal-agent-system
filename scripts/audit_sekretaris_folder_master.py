import os
import psycopg2
import re
import json

DB_CONFIG = f"postgresql://mcp_user:{os.getenv('PG_PASSWORD') or os.getenv('POSTGRES_PASSWORD')}@localhost:5433/mcp_knowledge"

def clean_ocr_text(text):
    # Remove trailing + and spaces from psql-like output
    lines = [line.rstrip().rstrip('+').strip() for line in text.split('\n')]
    return '\n'.join(lines)

def clean_ocr_nomor(raw_nomor):
    if not raw_nomor: return None
    raw_nomor = re.split(r'\s+(?:Sifat|Tanggal|Dari|Yth|Hal|Lampiran)', raw_nomor, flags=re.IGNORECASE)[0]
    match = re.search(r'([0-9A-Za-z\.,/ \-]{5,})', raw_nomor)
    if match:
        val = match.group(1).strip()
        val = re.sub(r'[\. \-,]+$', '', val)
        if len(val) > 5: return val
    return None

def clean_ocr_hal(raw_hal):
    if not raw_hal: return None
    raw_hal = re.split(r'\n\s*(?:Yth|Dari|Tanggal|Nomor|Sifat|Lampiran)', raw_hal, flags=re.IGNORECASE)[0]
    raw_hal = re.sub(r'\s+', ' ', raw_hal).strip()
    raw_hal = re.sub(r'^[:\s]+', '', raw_hal)
    return raw_hal

def extract_signer(text):
    # Pattern 1: Standard Signature block with NIP
    # Name usually starts with Drs. or has capital letters and is followed by Pembina or NIP
    match = re.search(r'([A-Z][a-z\. ]+[A-Z][a-zA-Z\. ,]+)\n\s*(?:Pembina|NIP)', text)
    if match: return match.group(1).strip()
    
    # Pattern 2: Digital Signature (TTE)
    match = re.search(r'Ditandatangani secara elektronik oleh:.*?\n\s*(?:.*?)\n\s*([A-Z][a-z\. ]+[A-Z][a-zA-Z\. ,]+)', text, re.DOTALL | re.IGNORECASE)
    if match: return match.group(1).strip()
    
    # Pattern 3: Fallback - look for name before NIP
    match = re.search(r'\n\s*([A-Z][a-zA-Z\. ,]{5,})\n\s*NIP\s*[0-9 ]+', text)
    if match: return match.group(1).strip()
    
    return None

def audit_sekretaris():
    conn = psycopg2.connect(DB_CONFIG)
    cur = conn.cursor()
    
    sql = """
        SELECT u.id, u.doc_id, u.nomor_surat, u.hal, u.signer_name, v.extracted_text, u.is_human_corrected
        FROM mcp_korespondensi_unified u
        JOIN vision_results v ON u.file_hash = v.file_hash
        WHERE v.namespace ILIKE '%SEKRETARIS%'
***REMOVED***
    cur.execute(sql)
    rows = cur.fetchall()
    
    print(f"Auditing {len(rows)} documents in Sekretaris folder...")
    
    fixes = []
    
    for rid, doc_id, db_nomor, db_hal, db_signer, text, is_human in rows:
        if is_human:
            print(f"   🔒 Skipping {doc_id} (Human Corrected)")
            continue
            
        clean_text = clean_ocr_text(text)
        
        # 1. Extract likely Nomor
        nomor_match = re.search(r'Nomor\s*[:>]\s*([^\n]+)', clean_text, re.IGNORECASE)
        extracted_nomor = clean_ocr_nomor(nomor_match.group(1)) if nomor_match else None

        # 2. Extract likely Hal
        hal_match = re.search(r'Hal\s*[:]\s*([^\n]+(?:\n\s+[^\n]+)*)', clean_text, re.IGNORECASE)
        extracted_hal = clean_ocr_hal(hal_match.group(1)) if hal_match else None

        # 3. Extract Signer
        extracted_signer = extract_signer(clean_text)

        update_data = {}

        # Nomor check
        if extracted_nomor:
            if not db_nomor or len(db_nomor) < 5:
                update_data['nomor_surat'] = extracted_nomor

        # Hal check
        if (not db_hal or len(db_hal) < 5) and extracted_hal:
            update_data['hal'] = extracted_hal
            
        # Signer check - REPAIRED LOGIC
        if (not db_signer or len(db_signer) < 5) and extracted_signer:
            update_data['signer_name'] = extracted_signer
            print(f"Found Signer for {doc_id}: {extracted_signer}")

        if update_data:
            fixes.append((rid, update_data))

    if fixes:
        for rid, data in fixes:
            set_clauses = [f"{k} = %s" for k in data.keys()]
            params = list(data.values())
            sql_update = f"UPDATE mcp_korespondensi_unified SET {', '.join(set_clauses)}, is_human_corrected = true, confidence_score = 1.0 WHERE id = %s"
            params.append(rid)
            cur.execute(sql_update, params)
        
        conn.commit()
        print(f"Applied {len(fixes)} fixes.")
    else:
        print("No fixes needed.")

    cur.close()
    conn.close()

if __name__ == "__main__":
    audit_sekretaris()
