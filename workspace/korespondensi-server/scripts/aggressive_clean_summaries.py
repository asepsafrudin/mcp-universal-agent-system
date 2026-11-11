
import psycopg2
import re

def aggressive_clean_summary():
    conn = psycopg2.connect("postgresql://mcp_user:mcp_password_2024@localhost:5433/mcp_knowledge")
    cur = conn.cursor()
    
    # Noise patterns to remove
    noise_patterns = [
        r'KEMENTERIAN DALAM NEGERI',
        r'DIREKTORAT JENDERAL',
        r'BINA PEMBANGUNAN DAERAH',
        r'REPUBLIK INDONESIA',
        r'S\sREPUBLIK\sINDONESIA',
        r'Wa\s\d+\)\sS',
        r'Ss,',
        r'Dalam surat ini,?\s*Direktur\s*',
        r'melaporkan kepada Bapak Sekretaris Ditjen Bina Pembangunan Daerah tentang\s*',
        r'melaporkan kepada Bapak Sekretaris Ditjen tentang\s*',
    ]
    
    cur.execute("SELECT doc_id, context_summary FROM mcp_korespondensi_unified WHERE context_summary IS NOT NULL")
    rows = cur.fetchall()
    
    count = 0
    for doc_id, summary in rows:
        if not summary: continue
        
        original = summary
        
        # Apply noise removal
        for pattern in noise_patterns:
            summary = re.sub(pattern, '', summary, flags=re.IGNORECASE).strip()
            
        # Clean up leading punctuation/garbage
        summary = re.sub(r'^[\s,.\-|]+', '', summary).strip()
        
        # Capitalize first letter
        if summary:
            summary = summary[0].upper() + summary[1:]
            
        if summary != original:
            cur.execute("UPDATE mcp_korespondensi_unified SET context_summary = %s WHERE doc_id = %s", (summary, doc_id))
            count += 1
            
    conn.commit()
    print(f"Aggressively cleaned {count} summaries.")
    cur.close()
    conn.close()

if __name__ == "__main__":
    aggressive_clean_summary()
