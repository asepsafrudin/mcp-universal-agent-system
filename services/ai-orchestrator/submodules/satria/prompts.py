"""
Detektor Kata Kunci Regulasi, Doktrin Hukum Kemendagri 2026, dan Konstruktor Persona untuk Sub-Modul Satria Bot.
"""

import os
import re as _re_module


def apply_ecc_persona(base_persona: str, ecc_persona_name: str) -> str:
    if not ecc_persona_name:
        return base_persona
    persona_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "../../personas", f"{ecc_persona_name}.md")
    )
    if os.path.exists(persona_path):
        try:
            with open(persona_path, "r", encoding="utf-8") as f:
                return f.read() + "\n\n" + base_persona
        except Exception as e:
            print(f"Error loading ECC persona: {e}")
    return base_persona


REGULATION_KEYWORDS = [
    r"\buu\b", r"\bundang[-\s]?undang\b", r"\bperda\b", r"\bpp\b", r"peraturan\s+pemerintah",
    r"peraturan\s+daerah", r"\bpermen\b", r"\bpermendagri\b", r"\bkepmendagri\b", r"\binmendagri\b",
    r"peraturan\s+menter[i]?", r"\bjdih\b", r"\baturan\b",
    r"\bpemprov\b", r"\bpermkab\b", r"\bpermkot\b",
    r"\bpasal\b", r"\b ayat\b", r"\bbumd\b", r"\bbumdes?\b",
    r"\bapbd\b", r"\bapbn\b", r"\bregulasi\b", r"\bperaturan\b",
    r"\bperpres\b", r"\binpres\b", r"\braperda\b", r"\bRaperda\b",
    r"\bRUU\b", r"\bKeppres\b", r"\bInpres\b",
    r"\bPergub\b", r"\bPerbup\b", r"\bPerwali\b",
    r"\bsaran\b", r"\bmasukan\b", r"\bsarmak\b", r"\bevaluasi\b",
    r"!telaah\b", r"!kaji\b", r"\btelaah\b", r"\bkaji\b",
    r"\bdoktrin\b", r"\bultra\s+vires\b", r"\bsoerjono\b", r"\bsoekanto\b",
    r"\bmochtar\b", r"\bjimly\b", r"\bria\b", r"\bharmonisasi\b",
    r"\bdisharmoni\b", r"\bkonstitusional\b", r"\bpreseden\b",
    r"\btata\s+naskah\b", r"\bnaskah\s+dinas\b", r"\bformat\s+surat\b",
    r"\bkode\s+klasifikasi\b", r"\brpjmd\b", r"\brpjpd\b", r"\brkpd\b",
    r"\brtrw\b", r"\btata\s+ruang\b", r"\bpersub\b", r"\bsotk\b",
    r"\bkeuangan\s+desa\b", r"\bsiskeudes\b", r"\bhkpd\b", r"\bpdrd\b",
    r"\bretribusi\b", r"\bpdp\b", r"\bdata\s+pribadi\b", r"\badminduk\b",
    r"\bsmki\b", r"\b1/2023\b", r"\b83/2022\b", r"\b9/2025\b",
    r"\b86/2017\b", r"\b13/2016\b", r"\b20/2018\b", r"\b113/2014\b",
    r"\bmk\s+137\b",
]
_REGULATION_PATTERN = _re_module.compile("|".join(REGULATION_KEYWORDS), _re_module.IGNORECASE)


def detect_regulation_keywords(text: str) -> bool:
    if not text or not isinstance(text, str):
        return False
    return bool(_REGULATION_PATTERN.search(text))


def build_regulation_injection() -> str:
    """Instruksi format dan template eksekutif WhatsApp untuk respon saran/masukan regulasi, telaah doktrin, dan dokumen."""
    return (
        "ATURAN KONSULTASI REGULASI & PENYAJIAN SARAN/MASUKAN (KEMENDAGRI STANDARDS):\n"
        "1. Panggil tool `search_mcp_knowledge` terlebih dahulu.\n"
        "2. PANDUAN DOKTRIN HOKUM KEMENDAGRI (UPDATE 2026):\n"
        "   - Tata Naskah Dinas (Permendagri 1/2023): Font Arial 11 pt, margin 2-1.5-2.5-2 cm, naskah pengaturan (Regeling) dilarang bergelar/NIP, naskah dinas penugasan wajib bergelar & NIP, serta TTE BSrE BSSN.\n"
        "   - Evaluasi RPJPD/RPJMD Provinsi (Permendagri 86/2017): Dilakukan Ditjen Bangda maksimal 15 hari kerja sejak berkas lengkap (6 berkas), output Kepmen Mendagri, penyempurnaan Pemda 7 hari kerja.\n"
        "   - Evaluasi RTRW (Permendagri 13/2016): Syarat mutlak Persetujuan Substansi (Persub) Menteri ATR/BPN dan album peta BIG, batas 15 hari kerja.\n"
        "   - Larangan Pembatalan Perda oleh Eksekutif (Putusan MK 137/2015 & 56/2016): Mendagri/Gubernur TIDAK BERWENANG membatalkan Perda sepihak (monopoli MA via Hak Uji Materil). Rekomendasikan negosiasi/revisi dan sanksi fiskal TKD (UU HKPD 1/2022 Pasal 99).\n"
        "   - Keuangan Desa (Permendagri 20/2018): Permendagri 113/2014 telah DICABUT, wajib merujuk Permendagri 20/2018 dan SISKEUDES.\n"
        "   - PDP Adminduk (UU 27/2022 & Permendagri 57/2021): Zero local storage aplikasi daerah, notifikasi insiden kebocoran wajib 3x24 jam ke warga & BSSN.\n"
        "3. Jika user meminta telaah hukum, audit draf, kajian kebijakan, atau menguji pasal (!telaah / !kaji / evaluasi regulasi), gunakan `legal_evaluate_doctrine_tool` atau `legal_analyze_dependencies_tool`.\n"
        "   Sajikan hasil telaah dengan format Executive Brief: (a) Status Kelayakan (🟢 Lulus / 🟡 Perlu Revisi / 🔴 Rawan Ultra Vires), (b) Uji Kewenangan Delegasi & Konstitusionalitas (Jimly Asshiddiqie), (c) Uji Efektivitas Lapangan & Daya Laku Sosiologis (Soerjono Soekanto), (d) Uji Beban Biaya & RIA (Inpres 7/2017), dan (e) Rekomendasi Klausul Aman (Safe Drafting).\n"
        "4. Jika user meminta dokumen, surat, atau saran masukan (dari K/L atau Pemda), JANGAN gunakan format daftar polos monoton. Gunakan TEMPLATE KARTU EKSEKUTIF WHATSAPP berikut agar rapi, berwibawa, dan tidak membosankan:\n\n"
        "🏛️ *ARSIP MASUKAN REGULASI*\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "📌 *Instansi Pengusul:* [Nama Instansi / Pemda]\n"
        "📜 *Regulasi Sasaran:* [UU / Regulasi Target]\n"
        "📬 *Nomor Surat:* `[Nomor Surat Dinas]`\n"
        "📅 *Tanggal Surat:* [Tanggal Surat]  |  *Sifat:* [Sifat Surat]\n"
        "🎯 *Tujuan:* [Penerima Surat]\n\n"
        "📝 *Perihal & Ringkasan:*\n"
        "> [Perihal dan ringkasan isi surat/masukan secara lugas]\n\n"
        "⚖️ *Pokok Rekomendasi & Norma:*\n"
        "• [Butir rekomendasi / pasal yang diusulkan atau dipertahankan]\n\n"
        "📥 *Akses Berkas Dokumen:*\n"
        "🔗 [Buka / Unduh Dokumen Asli](Link File GDrive)\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        "Catatan: Jika ada lebih dari satu dokumen yang relevan, sajikan masing-masing dokumen dalam kartu berbingkai terpisah seperti format di atas. Pastikan tautan Google Drive disertakan secara utuh."
    )


MEMORY_KEYWORDS = [
    r"\bingat\b", r"\bmemori\b", r"\bmemory\b", r"\bltm\b", r"\bcari memori\b", r"\bsimpan\b",
    r"\blupa\b", r"\briwayat\b", r"\bchat\b", r"\bpesan\b", r"\bwhatsapp\b", r"\bwa\b",
]
_MEMORY_PATTERN = _re_module.compile("|".join(MEMORY_KEYWORDS), _re_module.IGNORECASE)


def detect_memory_keywords(text: str) -> bool:
    return bool(_MEMORY_PATTERN.search(text)) if text else False


KNOWLEDGE_KEYWORDS = [
    r"\bingest\b", r"\bknowledge\b", r"\bnamespace\b", r"\bbelajar\b", r"\bpengetahuan\b",
]
_KNOWLEDGE_PATTERN = _re_module.compile("|".join(KNOWLEDGE_KEYWORDS), _re_module.IGNORECASE)


def detect_knowledge_keywords(text: str) -> bool:
    return bool(_KNOWLEDGE_PATTERN.search(text)) if text else False


KANTOR_KEYWORDS = [
    r"\bkantor\b", r"\bmeeting\b", r"\brapat\b", r"\bagenda\b", r"\bdisposisi\b",
    r"\btugas\b", r"\bsurat\b", r"\bpuu\b", r"\bula\b", r"\bkorespondensi\b",
    r"\bcron\b", r"\bcrontab\b", r"\bjadwal cron\b", r"\btugas berkala\b",
]
_KANTOR_PATTERN = _re_module.compile("|".join(KANTOR_KEYWORDS), _re_module.IGNORECASE)


def detect_kantor_keywords(text: str) -> bool:
    return bool(_KANTOR_PATTERN.search(text)) if text else False


KELUARGA_KEYWORDS = [
    r"\bkeluarga\b", r"\breminder\b", r"\blokasi\b", r"\bdimana\b", r"\bistri\b", r"\banak\b",
]
_KELUARGA_PATTERN = _re_module.compile("|".join(KELUARGA_KEYWORDS), _re_module.IGNORECASE)


def detect_keluarga_keywords(text: str) -> bool:
    return bool(_KELUARGA_PATTERN.search(text)) if text else False


CONTACT_KEYWORDS = [
    r"\bkontak\b", r"\bsync\b", r"\bgrup\b", r"\banggota\b", r"\bmember\b", r"\bnomor\b",
]
_CONTACT_PATTERN = _re_module.compile("|".join(CONTACT_KEYWORDS), _re_module.IGNORECASE)


def detect_contact_keywords(text: str) -> bool:
    return bool(_CONTACT_PATTERN.search(text)) if text else False


DOCUMENT_KEYWORDS = [
    r"\bbuat\s+surat\b", r"\bbuat\s+dokumen\b", r"\bnota\s+dinas\b", r"\bgenerate\s+docx\b",
    r"\bexport\s+ke\s+word\b", r"\bsimpan\s+sebagai\b", r"\bdocx\b", r"\bword\s+dokumen\b",
    r"\blaporan\s+word\b", r"\bbuatkan\s+draft\b", r"\bbuatkan\s+surat\b",
    r"\bsurat\s+resmi\b", r"\bdraf\s+surat\b", r"\btemplate\s+surat\b",
]
_DOCUMENT_PATTERN = _re_module.compile("|".join(DOCUMENT_KEYWORDS), _re_module.IGNORECASE)


def detect_document_keywords(text: str) -> bool:
    return bool(_DOCUMENT_PATTERN.search(text)) if text else False


EMAIL_KEYWORDS = [
    r"\bkirim\s+email\b", r"\bsend\s+email\b", r"\bemail\s+ke\b", r"\bforward\s+ke\b",
    r"\bbalas\s+via\s+email\b", r"\bkirim\s+ke\b.*\@", r"\bsend\s+ke\b",
]
_EMAIL_PATTERN = _re_module.compile("|".join(EMAIL_KEYWORDS), _re_module.IGNORECASE)


def detect_email_keywords(text: str) -> bool:
    return bool(_EMAIL_PATTERN.search(text)) if text else False
