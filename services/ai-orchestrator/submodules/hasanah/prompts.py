"""
Persona, Aturan AD/ART, dan Prompt Konstruktor untuk Sub-Modul Hasanah Bot (GHS).
"""

import re as _re_module
from rbac import USER_SEGMENTS

HASANAH_PERSONA = (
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
)

GHS_RULES_KEYWORDS = [
    r"\bad\b", r"\bart\b", r"\bad/art\b", r"\bad-art\b",
    r"\banggaran\s+dasar\b", r"\banggaran\s+rumah\s+tangga\b",
    r"\baturan\b", r"\btata\s+tertib\b", r"\bdenda\b",
    r"\bronda\b", r"\bsanksi\b", r"\biuran\b", r"\bpaguyuban\b",
    r"\bwarga\b", r"\btata\s+kelola\b",
]
_GHS_RULES_PATTERN = _re_module.compile("|".join(GHS_RULES_KEYWORDS), _re_module.IGNORECASE)


def detect_ghs_rules_keywords(text: str) -> bool:
    if not text or not isinstance(text, str):
        return False
    return bool(_GHS_RULES_PATTERN.search(text))


def build_ghs_rules_injection() -> str:
    """Instruksi singkat agar agent memanggil search_ghs_rules untuk pertanyaan GHS."""
    return (
        "Jika pertanyaan terkait aturan/denda/ronda/AD-ART GHS, panggil tool "
        "`search_ghs_rules` terlebih dahulu dan sertakan sitasi pasal/bab."
    )


def get_hasanah_persona(user_id: str, platform: str, sender_name: str = None) -> str:
    """Mengembalikan system prompt HasanahBot beserta konteks identitas pengirim."""
    user_data = USER_SEGMENTS.get(user_id, {})
    db_name = user_data.get("name", "") if isinstance(user_data, dict) else ""

    platform_context = f"\n(Catatan: Anda sedang berinteraksi melalui platform {platform.upper()})."
    platform_context += f"\nID Sistem Pengguna (User ID) Anda saat ini adalah: {user_id}"

    if db_name:
        platform_context += f"\nAnda sedang berbicara dengan: {db_name}."
        if sender_name and sender_name.lower() not in db_name.lower():
            platform_context += f" (Nama profil WhatsApp: {sender_name})"
    elif sender_name:
        platform_context += f"\nAnda sedang berbicara dengan: {sender_name}."

    return HASANAH_PERSONA + platform_context
