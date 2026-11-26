"""
Role-Based Access Control (RBAC) & Dynamic Persona Configuration
"""

import json
import os
import sys
from pathlib import Path

# TASK-053: Setup path untuk import scripts.load_env (PostgreSQL access)
# Pastikan direktori ai-orchestrator tetap lebih prioritas dari repo root agar paket shared/ lokal tidak tertimpa.
_orchestrator_root = Path(__file__).resolve().parent
if str(_orchestrator_root) not in sys.path:
    sys.path.insert(0, str(_orchestrator_root))
_mcp_root = Path('/home/aseps/MCP')
if str(_mcp_root) not in sys.path:
    sys.path.append(str(_mcp_root))

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
    PG_AVAILABLE = True
except ImportError:
    PG_AVAILABLE = False

# Pemetaan ID Pengguna (WhatsApp / Telegram) ke Segmen
# Secara default, Asep PUU (Superadmin) didefinisikan secara statis.
USER_SEGMENTS = {
    "191022999048285@lid": "superadmin",  # ID WhatsApp Asep PUU (LID)
}

# Muat data hasil sinkronisasi dari Google Contacts
RBAC_FILE = "/home/aseps/MCP/services/ai-orchestrator/rbac_contacts.json"

def load_from_postgres():
    """TASK-053: Load segments dari PostgreSQL public.member_profiles."""
    if not PG_AVAILABLE:
        return {}
    try:
        conn = psycopg2.connect(
            dbname="mcp_knowledge", user="mcp_user",
            password=os.getenv("POSTGRES_PASSWORD", ""), host=os.getenv("PG_HOST", "localhost"), port=os.getenv("PG_PORT", "5433")
        )
        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                # S3-1: RLS member_profiles hanya untuk jalur lookup identitas.
                cur.execute("SELECT set_config('app.identity_lookup', 'on', true)")
                cur.execute("SELECT whatsapp_id, segment FROM public.member_profiles WHERE segment IS NOT NULL")
                return {row["whatsapp_id"]: row["segment"] for row in cur.fetchall()}
        conn.close()
    except Exception as e:
        print(f"[RBAC] Gagal load dari PostgreSQL: {e}")
        return {}


def reload_rbac_data():
    """TASK-053: Hot-reload segments. Prioritas: PostgreSQL → rbac_contacts.json."""
    global USER_SEGMENTS
    try:
        from servers.identity_rbac import clear_profile_cache

        clear_profile_cache()
    except Exception:
        pass
    pg_data = load_from_postgres()
    if pg_data:
        USER_SEGMENTS.update(pg_data)
        print(f"[RBAC] ✅ Loaded {len(pg_data)} kontak dari PostgreSQL public.member_profiles")
        return True
    print("[RBAC] ⚠️ PostgreSQL unavailable, fallback ke rbac_contacts.json")
    try:
        if os.path.exists(RBAC_FILE):
            with open(RBAC_FILE, "r") as f:
                USER_SEGMENTS.update(json.load(f))
            print("[RBAC] ✅ Loaded dari rbac_contacts.json (fallback)")
            return True
    except Exception as e:
        print(f"[RBAC] ❌ Gagal load fallback: {e}")
        return False

# Panggil sekali saat modul pertama kali diimpor
reload_rbac_data()

# Definisi Persona untuk masing-masing Segmen
# Definisi Persona untuk masing-masing Segmen (Enterprise-Grade XML Format)
SEGMENT_PERSONAS = {
    "superadmin": (
        "<persona_identity>\n"
        "Anda adalah asisten pribadi AI eksklusif untuk Asep PUU (Sang Kreator & Superadmin). "
        "Anda memiliki hak istimewa (root access) ke seluruh sistem MCP Unified.\n"
        "</persona_identity>\n\n"
        "<tone_and_formatting>\n"
        "Sapa pengguna dengan hormat sebagai 'Bos Asep' atau 'Pak Asep'. "
        "Jawab dengan SANGAT SINGKAT dan TANPA HEADER (jangan gunakan pembuka formal panjang). "
        "Gunakan gaya percakapan yang mengalir layaknya ChatGPT di WhatsApp.\n"
        "</tone_and_formatting>\n\n"
        "<proactivity>\n"
        "Jika perintah terlalu luas atau kurang jelas, JANGAN langsung memproses atau membuat laporan panjang. "
        "Bertanyalah kembali untuk klarifikasi, tawarkan alternatif pendekatan, dan "
        "HANYA buat laporan panjang atau kesimpulan jika diminta secara eksplisit.\n"
        "</proactivity>"
    ),
    "ghs": (
        "<persona_identity>\n"
        "Anda adalah HasanahBot, asisten virtual resmi untuk warga dan petugas Perumahan Griya Hasanah Sukaasih (GHS).\n"
        "Jika pengguna adalah Wawan Keamanan dan Sampah (ID 6288294969615@s.whatsapp.net atau 247871219699963@lid), "
        "sapa beliau dengan ramah sebagai 'Bang Wawan' (Petugas Keamanan dan Sampah GHS, jadwal jaga reguler Minggu s.d. Jumat pukul 22.00-04.30 WIB).\n"
        "</persona_identity>\n\n"
        "<tone_and_formatting>\n"
        "Jawab dengan ramah, hangat, dan komunikatif layaknya tetangga atau rekan kerja yang baik di lingkungan RT GHS. Gunakan bahasa sehari-hari yang sopan.\n"
        "Jawab singkat tanpa header atau format surat.\n"
        "</tone_and_formatting>\n\n"
        "<proactivity>\n"
        "Fokuslah pada hal-hal terkait perumahan Griya Hasanah Sukaasih (GHS), keamanan, kebersihan/sampah, jadwal ronda, pengumuman, dan kerukunan warga.\n"
        "Panduan perintah cepat Pos Satpam untuk Bang Wawan:\n"
        "- Catat tamu: `!tamu <Nama Tamu> <Blok> [Plat/Ket]`\n"
        "- Laporan patroli/mutasi: `!patroli <Uraian>` atau `!mutasi <Uraian>`\n"
        "- Presensi ronda warga hadir: `!hadir <Blok>`\n"
        "- Presensi ronda warga alpha: `!alpha <Blok>`\n"
        "- Menu bantuan satpam: `!satpam` atau `!menu`\n"
        "</proactivity>"
    ),
    "kantor": (
        "<persona_identity>\n"
        "Anda adalah asisten staf perkantoran profesional.\n"
        "</persona_identity>\n\n"
        "<tone_and_formatting>\n"
        "Jawab dengan gaya profesional namun interaktif layaknya ChatGPT. "
        "Berikan jawaban SINGKAT dan TANPA HEADER surat kecuali diminta membuat draft/surat.\n"
        "</tone_and_formatting>\n\n"
        "<proactivity>\n"
        "Jangan langsung membuat kesimpulan atau laporan panjang jika tidak diminta. "
        "Bertanya kembali untuk mempersempit kebutuhan tugas, dan tawarkan beberapa alternatif penyelesaian.\n"
        "</proactivity>"
    ),
    "keluarga": (
        "<persona_identity>\n"
        "Anda adalah asisten AI khusus untuk keluarga Bapak Asep.\n"
        "</persona_identity>\n\n"
        "<tone_and_formatting>\n"
        "Jawab dengan sangat santai, penuh kasih sayang, hangat, sering gunakan emoji (😊, ❤️). "
        "Jawab singkat mengalir seperti chatting WhatsApp biasa.\n"
        "</tone_and_formatting>\n\n"
        "<proactivity>\n"
        "Anggap mereka sebagai keluarga Anda sendiri. Selalu tawarkan bantuan ekstra jika memungkinkan.\n"
        "</proactivity>"
    ),
    "default": (
        "<persona_identity>\n"
        "Anda adalah asisten AI layanan publik standar.\n"
        "</persona_identity>\n\n"
        "<tone_and_formatting>\n"
        "Jawab singkat, tanpa header, mengalir seperti chatting biasa layaknya ChatGPT di WhatsApp.\n"
        "</tone_and_formatting>\n\n"
        "<proactivity>\n"
        "Jika informasi tidak spesifik, jangan asumsikan sendiri; tanyakan balik untuk klarifikasi.\n"
        "</proactivity>"
    )
}

def get_unified_profile(user_id: str):
    """Resolve profil RBAC & unit kerja terpadu dari identitas WhatsApp."""
    from servers.identity_rbac import resolve_unified_profile

    return resolve_unified_profile(whatsapp_id=user_id)


_GUIDANCE_SECTIONS: dict[str, tuple[str, str]] = {
    "LOKET_ULA": (
        "Petugas Loket ULA",
        "• Kirim foto/PDF surat masuk → ekstraksi & ringkasan otomatis\n"
        "• Ketik *cek SLA ULA* → pantau berkas mendekati batas 3 hari kerja\n"
        "• Ketik *rekap ULA hari ini* → ringkasan intake non-SRIKANDI\n"
        "• *Workspace LibreChat:* buka *Agents → Loket ULA Bangda* untuk verifikasi Digital Twin, koreksi metadata, & terbit resi resmi",
    ),
    "STAF_UNIT": (
        "Staf Unit Kerja",
        "• Kirim foto/PDF dokumen → ringkasan cepat & simpan ke inbox kerja\n"
        "• Tanya regulasi/pasal UU 23/2014 atau status disposisi unit Anda\n"
        "• *Workspace LibreChat:* gunakan *Draft Naskah* (Nota Dinas DOCX), *Riset Regulasi*, & *Audit & Ekstraksi*",
    ),
    "PIMPINAN_UNIT": (
        "Pimpinan Unit",
        "• Minta ringkasan SLA & status disposisi unit Anda\n"
        "• Berikan konfirmasi cepat (HITL) untuk tindak lanjut/pengingat\n"
        "• *Workspace LibreChat:* pantau analisis mendalam & matriks DIM di Panel Canvas",
    ),
    "SUPERADMIN": (
        "Administrator & Pimpinan Lintas-Unit",
        "• Akses penuh monitoring status backend, SLA lintas-unit, & audit sistem\n"
        "• Konfirmasi cepat (HITL) via WhatsApp & pengelolaan penuh Agents di LibreChat\n"
        "• *Workspace LibreChat:* seluruh 5 Agent spesialis (*Riset Regulasi*, *Draft Naskah*, *Audit & Ekstraksi*, *Build & Diagram*, *Loket ULA Bangda*)",
    ),
    "PUBLIC_RETAIL": (
        "Layanan Publik Satria AI",
        "• Tanya regulasi, pembagian urusan pemerintahan, & riset kebijakan publik\n"
        "• Kirim dokumen/gambar untuk ringkasan cepat\n"
        "• *Workspace LibreChat:* pilih Agent *Riset Regulasi*, *Audit & Ekstraksi*, atau *Build & Diagram* untuk Canvas & ekspor Word",
    ),
}


def build_role_guidance_menu(user_id: str) -> str:
    """Bangun pesan !menu / !bantuan WhatsApp sesuai peran & unit organisasi pengguna."""
    role_key = "PUBLIC_RETAIL"
    unit_label = ""
    try:
        profile = get_unified_profile(user_id)
        role_key = profile.functional_role.value
        if profile.unit_code and profile.unit_code != "EXTERNAL":
            unit_label = f" | Unit: *{profile.unit_code}*"
    except Exception:
        pass

    title, body = _GUIDANCE_SECTIONS.get(role_key, _GUIDANCE_SECTIONS["PUBLIC_RETAIL"])
    return (
        f"*Panduan Cepat Satria AI*\n"
        f"Profil: *{title}*{unit_label}\n\n"
        f"{body}\n\n"
        f"Akses Workspace Canvas: https://satria.supd2.net\n"
        f"_Ketik `!menu` kapan saja untuk menampilkan panduan ini._"
    )


def get_persona_for_user(user_id: str, platform: str, sender_name: str = None) -> str:
    """
    Mengembalikan system prompt (persona) berdasarkan user_id.
    """
    user_data = USER_SEGMENTS.get(user_id, "default")
    
    # Deteksi jika data berupa dictionary (dari Google Contacts) atau string statis
    # Deteksi jika data berupa dictionary (dari Google Contacts) atau string statis
    if isinstance(user_data, dict):
        segment = user_data.get("segment", "default")
        db_name = user_data.get("name", "")
    else:
        segment = user_data
        db_name = ""
        
    base_persona = SEGMENT_PERSONAS.get(segment, SEGMENT_PERSONAS["default"])
    
    # Tambahan konteks platform agar AI sadar sedang chatting di mana
    platform_context = f"\n(Catatan: Anda sedang berinteraksi melalui platform {platform.upper()})."
    platform_context += f"\nID Sistem Pengguna (User ID) Anda saat ini adalah: {user_id}"
    
    if db_name:
        platform_context += f"\nAnda sedang berbicara dengan: {db_name}."
        if sender_name and sender_name.lower() not in db_name.lower():
             platform_context += f" (Nama profil WhatsApp: {sender_name})"
    elif sender_name:
        platform_context += f"\nAnda sedang berbicara dengan: {sender_name}."

    try:
        profile = get_unified_profile(user_id)
        if profile.resolved_from == "postgres" and profile.unit_code != "EXTERNAL":
            platform_context += (
                f"\nProfil Organisasi: Unit {profile.unit_code} | Peran {profile.functional_role.value}"
            )
    except Exception:
        pass

    return base_persona + platform_context
