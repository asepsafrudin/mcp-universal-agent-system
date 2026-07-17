import os
import sys
import json
import urllib.request
import psycopg
from pathlib import Path
from datetime import datetime

# Setup paths
sys.path.insert(0, '/home/aseps/MCP/core/mcp-unified')
sys.path.insert(0, '/home/aseps/MCP')

from core.secrets import load_runtime_secrets
load_runtime_secrets()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SECRET_KEY")
DATABASE_URL = os.getenv("DATABASE_URL")

def fetch_supabase_dues():
    # Fetch from Arsip Kas 2026-2027
    url = f"{SUPABASE_URL.rstrip('/')}/rest/v1/Arsip%20Kas%202026-2027?select=*"
    req = urllib.request.Request(url)
    req.add_header("apikey", SUPABASE_KEY)
    req.add_header("Authorization", f"Bearer {SUPABASE_KEY}")
    with urllib.request.urlopen(req) as response:
        return json.loads(response.read().decode('utf-8'))

def main():
    if not SUPABASE_URL or not SUPABASE_KEY or not DATABASE_URL:
        print("❌ Error: Kredensial database tidak lengkap di env.")
        sys.exit(1)
        
    print("🔄 Memulai sinkronisasi data Supabase ke GHS RBAC...")
    
    try:
        supabase_data = fetch_supabase_dues()
        print(f"✅ Berhasil mengambil {len(supabase_data)} baris data dari Supabase.")
    except Exception as e:
        print(f"❌ Gagal mengambil data Supabase: {e}")
        sys.exit(1)

    # Ambil kontak eksis dari Postgres
    local_contacts = []
    try:
        with psycopg.connect(DATABASE_URL) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT whatsapp_id, name, segment, metadata FROM public.member_profiles")
                for row in cur.fetchall():
                    local_contacts.append({
                        "whatsapp_id": row[0],
                        "name": row[1],
                        "segment": row[2],
                        "metadata": row[3] or {}
                    })
        print(f"✅ Loaded {len(local_contacts)} kontak lokal dari PostgreSQL.")
    except Exception as e:
        print(f"⚠️ Gagal mengambil kontak PostgreSQL: {e}. Menggunakan fallback pencocokan lokal saja.")

    # Tentukan bulan saat ini
    current_month_key = datetime.now().strftime("%B_%Y").lower() # e.g. "july_2026"
    # Mapping nama bulan bahasa Inggris ke kolom Supabase
    month_translation = {
        "january": "januari", "february": "februari", "march": "maret", "april": "april",
        "may": "mei", "june": "juni", "july": "juli", "august": "agustus", "september": "september",
        "october": "oktober", "november": "november", "december": "desember"
    }
    eng_month = datetime.now().strftime("%B").lower()
    year = datetime.now().strftime("%Y")
    current_col = f"{month_translation.get(eng_month, eng_month)}_{year}" # e.g. "juli_2026"
    
    print(f"📅 Periode iuran saat ini: {current_col}")

    # Olah data
    local_dues = {}
    updates_pg = []
    
    for row in supabase_data:
        warga_str = row.get("warga", "")
        if not warga_str:
            continue
            
        # Parse warga format: "Block - Number - Name"
        parts = [p.strip() for p in warga_str.split(" - ")]
        if len(parts) >= 3:
            block = f"{parts[0]}-{parts[1]}"
            name = parts[2]
        else:
            block = "Unknown"
            name = warga_str
            
        # Cari pencocokan dengan kontak lokal
        matched_jid = None
        matched_profile = None
        
        for contact in local_contacts:
            c_name = contact["name"].lower()
            # Cek kecocokan nama atau blok di metadata jika ada
            meta_block = contact["metadata"].get("block", "")
            if name.lower() in c_name or c_name in name.lower() or (meta_block and block.lower() == meta_block.lower()):
                matched_jid = contact["whatsapp_id"]
                matched_profile = contact
                break
                
        # Key di ghs_info.json
        key = matched_jid if matched_jid else name.lower().replace(" ", "")
        
        # Cek status pembayaran bulan ini
        payment_val = row.get(current_col, "")
        status = "LUNAS" if payment_val and payment_val.strip() else "BELUM BAYAR"
        amount = 150000 # default
        if payment_val and payment_val.strip().isdigit():
            amount = int(payment_val.strip())
            
        local_dues[key] = {
            "name": name,
            "block": block,
            "status": status,
            "last_paid": datetime.now().strftime("%Y-%m-%d") if status == "LUNAS" else None,
            "amount": amount,
            "monthly_history": {col: row.get(col, "") for col in row if col not in ("no", "warga")}
        }
        
        # Jika kontak lokal ketemu tapi segmentnya belum 'ghs', tandai untuk diupdate ke 'ghs'
        if matched_profile and matched_profile["segment"] != "ghs" and matched_profile["segment"] != "superadmin":
            updates_pg.append((matched_profile["whatsapp_id"], block))

    # Update PostgreSQL segments
    updated_count = 0
    if updates_pg and DATABASE_URL:
***REMOVED***
            with psycopg.connect(DATABASE_URL) as conn:
                with conn.cursor() as cur:
                    for whatsapp_id, block in updates_pg:
                        cur.execute(
                            "UPDATE public.member_profiles SET segment = 'ghs', metadata = jsonb_set(COALESCE(metadata, '{}'::jsonb), '{block}', %s) WHERE whatsapp_id = %s",
                            (json.dumps(block), whatsapp_id)
                        )
                    conn.commit()
            updated_count = len(updates_pg)
            print(f"✅ Berhasil memperbarui {updated_count} segmen kontak di PostgreSQL menjadi 'ghs'.")
        except Exception as e:
            print(f"❌ Gagal memperbarui segmen di PostgreSQL: {e}")

    # Tulis hasil ke ghs_info.json
    out_path = Path("/home/aseps/MCP/storage/admin_data/ghs_info.json")
    try:
        # Load existing GHS info to preserve ronda, announcements, and emergency contacts
        existing_data = {}
        if out_path.exists():
            with open(out_path, 'r') as f:
                existing_data = json.load(f)
                
        existing_data["dues"] = local_dues
        # Pastikan key lain ada
        existing_data.setdefault("ronda_schedule", {d: [] for d in ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]})
        existing_data.setdefault("announcements", [])
        existing_data.setdefault("emergency_contacts", {})
        
        with open(out_path, 'w') as f:
            json.dump(existing_data, f, indent=2)
        print(f"✅ Berhasil menulis data terstruktur iuran ke {out_path}.")
        
    except Exception as e:
        print(f"❌ Gagal menulis data iuran ke ghs_info.json: {e}")
        sys.exit(1)

    print("🎉 Sinkronisasi selesai dengan sukses!")

if __name__ == "__main__":
    main()
