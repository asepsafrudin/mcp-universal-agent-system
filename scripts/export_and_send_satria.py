"""
scripts/export_and_send_satria.py — Generator HTML Laporan Eksekutif NSPK Urusan C
dan Pengiriman Berkas Attachment ke WhatsApp via Satria Bot Gateway.
"""

import os
import sys
import json
import httpx
from pathlib import Path
import markdown

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
from scripts.load_env import load_env  # noqa: E402

load_env(verbose=False)
MD_PATH = ROOT_DIR / "workspace/nspk-registry/docs/evidence-packs/laporan_eksekutif_urusan_c_pupr.md"
STORAGE_DIR = ROOT_DIR / "storage/reports"
STORAGE_DIR.mkdir(parents=True, exist_ok=True)
HTML_OUTPUT_PATH = STORAGE_DIR / "Laporan_Eksekutif_NSPK_Urusan_C_PUPR.html"

# Pastikan juga ada di workspace/nspk-registry/storage/reports/
NSPK_STORAGE = ROOT_DIR / "workspace/nspk-registry/storage/reports"
NSPK_STORAGE.mkdir(parents=True, exist_ok=True)
HTML_NSPK_COPY = NSPK_STORAGE / "Laporan_Eksekutif_NSPK_Urusan_C_PUPR.html"

TARGET_PHONE = "6285717223889"
TARGET_JID = f"{TARGET_PHONE}@s.whatsapp.net"
WEBHOOK_URL = "http://127.0.0.1:3001/webhook/whatsapp"
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET") or os.getenv("MCP_WEBHOOK_SECRET", "")

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Laporan Telaah Eksekutif NSPK Urusan C (PUPR) - Berporos UU 23/2014</title>
    <style>
        :root {{
            --primary: #1e3a8a;
            --primary-light: #3b82f6;
            --secondary: #0f172a;
            --accent: #d97706;
            --bg-page: #f8fafc;
            --bg-card: #ffffff;
            --text-main: #1e293b;
            --text-muted: #64748b;
            --border: #e2e8f0;
            --success: #15803d;
            --danger: #b91c1c;
            --warning: #b45309;
        }}
        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background-color: var(--bg-page);
            color: var(--text-main);
            line-height: 1.65;
            padding: 30px 15px;
        }}
        .container {{
            max-width: 900px;
            margin: 0 auto;
            background: var(--bg-card);
            padding: 45px 50px;
            border-radius: 12px;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.06);
            border: 1px solid var(--border);
        }}
        .header-brand {{
            border-bottom: 3px double var(--primary);
            padding-bottom: 20px;
            margin-bottom: 30px;
            display: flex;
            align-items: center;
            justify-content: space-between;
        }}
        .header-brand .title-kemen {{
            font-size: 13px;
            font-weight: 700;
            letter-spacing: 1px;
            text-transform: uppercase;
            color: var(--primary);
        }}
        .header-brand .release-badge {{
            background: #eff6ff;
            color: var(--primary);
            border: 1px solid #bfdbfe;
            padding: 4px 10px;
            border-radius: 20px;
            font-size: 11px;
            font-weight: 600;
        }}
        h1 {{
            color: var(--secondary);
            font-size: 24px;
            line-height: 1.35;
            margin-bottom: 12px;
            font-weight: 800;
        }}
        h2 {{
            color: var(--primary);
            font-size: 18px;
            line-height: 1.4;
            margin-top: 30px;
            margin-bottom: 15px;
            padding-bottom: 8px;
            border-bottom: 1.5px solid var(--border);
            font-weight: 700;
        }}
        h3 {{
            color: var(--secondary);
            font-size: 15px;
            margin-top: 20px;
            margin-bottom: 8px;
            font-weight: 600;
        }}
        p {{
            margin-bottom: 14px;
            font-size: 14.5px;
            color: var(--text-main);
        }}
        ul, ol {{
            margin-left: 24px;
            margin-bottom: 16px;
            font-size: 14.5px;
        }}
        li {{
            margin-bottom: 6px;
        }}
        hr {{
            border: 0;
            height: 1px;
            background: var(--border);
            margin: 25px 0;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
            font-size: 13.5px;
        }}
        th, td {{
            padding: 10px 12px;
            border: 1px solid var(--border);
            text-align: left;
            vertical-align: top;
        }}
        th {{
            background-color: #f1f5f9;
            color: var(--secondary);
            font-weight: 700;
        }}
        tr:nth-child(even) td {{
            background-color: #f8fafc;
        }}
        pre, code {{
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
        }}
        pre {{
            background: #0f172a;
            color: #f8fafc;
            padding: 16px;
            border-radius: 8px;
            overflow-x: auto;
            margin: 20px 0;
            font-size: 12.5px;
            line-height: 1.5;
        }}
        code {{
            background: #f1f5f9;
            color: #0f172a;
            padding: 2px 6px;
            border-radius: 4px;
            font-size: 12.5px;
        }}
        pre code {{
            background: transparent;
            color: inherit;
            padding: 0;
        }}
        .footer-note {{
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid var(--border);
            font-size: 12px;
            color: var(--text-muted);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        @media print {{
            body {{
                background: white;
                padding: 0;
            }}
            .container {{
                box-shadow: none;
                border: none;
                padding: 0;
                max-width: 100%;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header-brand">
            <div class="title-kemen">KEMENTERIAN DALAM NEGERI RI &bull; DITJEN BINA PEMBANGUNAN DAERAH</div>
            <div class="release-badge">RELEASE: REL-2026-PILOT-C-001</div>
        </div>
        {content}
        <div class="footer-note">
            <span>Disusun secara otomatis oleh <strong>NSPK Registry Engine v1.0.0</strong></span>
            <span>Berporos pada Pembagian Urusan Konkuren UU No. 23 Tahun 2014</span>
        </div>
    </div>
</body>
</html>
"""

def generate_html():
    if not MD_PATH.exists():
        print(f"Error: {MD_PATH} tidak ditemukan.")
        sys.exit(1)

    with open(MD_PATH, "r", encoding="utf-8") as f:
        md_text = f.read()

    # Ekstensi markdown untuk tabel, fenced code, dan atribut
    html_body = markdown.markdown(
        md_text,
        extensions=["tables", "fenced_code", "nl2br", "sane_lists"]
    )

    full_html = HTML_TEMPLATE.format(content=html_body)

    with open(HTML_OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(full_html)
    with open(HTML_NSPK_COPY, "w", encoding="utf-8") as f:
        f.write(full_html)

    print(f"Berhasil menghasilkan HTML di:\n1. {HTML_OUTPUT_PATH}\n2. {HTML_NSPK_COPY}")
    return HTML_OUTPUT_PATH

def send_via_satria_bot(html_path: Path):
    caption_intro = (
        "🏛️ *RINGKASAN KEBIJAKAN EKSEKUTIF (PILOT URUSAN C PUPR)*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Halo Pak Asep, berikut disampaikan penyempurnaan resmi dokumen pengkajian kebijakan pimpinan hasil evaluasi "
        "keselarasan regulasi sektoral terhadap pembagian urusan konkuren UU No. 23 Tahun 2014 (telah diselaraskan sesuai EYD V dan peristilahan baku pemerintahan).\n\n"
        "📊 *Papan Pemantau Tiga Pilar Indikator Pokok Urusan C:*\n"
        "• *Indeks Keselarasan (AI):* 33,33% (PP 34/2006 Jalan)\n"
        "• *Indeks Erosi Otonomi (AES):* 33,33% (PP 21/2021 Penataan Ruang via OSS)\n"
        "• *Rasio Mandat Tak Berdana (UMR):* 33,33% (Permen PUPR 13/2023 Beban Mandat Wajib APBD)\n\n"
        "📄 *Berkas Lampiran:* Dokumen lengkap terlampir dalam format *HTML Standalone* (dapat langsung dibuka di peramban ponsel/komputer dan ramah cetak PDF).\n\n"
        "_Sistem Data NSPK Direktorat Jenderal Bina Pembangunan Daerah Kemendagri_"
    )

    payload = {
        "user_id": TARGET_JID,
        "response": caption_intro,
        "request_id": f"exec_brief_c_{os.urandom(4).hex()}",
        "document_path": str(html_path.resolve()),
        "document_name": "Laporan_Eksekutif_NSPK_Urusan_C_PUPR.html",
        "document_mimetype": "text/html"
    }

    headers = {
        "Content-Type": "application/json",
        "X-Webhook-Secret": WEBHOOK_SECRET
    }

    print(f"\nMengirim payload ke webhook Satria: {WEBHOOK_URL} untuk {TARGET_JID}...")
    try:
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(WEBHOOK_URL, json=payload, headers=headers)
            print(f"Status HTTP: {resp.status_code}")
            print(f"Respons: {resp.text}")
            if resp.status_code == 200:
                print("✅ Laporan HTML berhasil di-enqueue dan dikirim oleh SATRIA Bot!")
            else:
                print("⚠️ Webhook mengembalikan kode non-200.")
    except Exception as e:
        print(f"❌ Error saat mengirim via webhook: {e}")

if __name__ == "__main__":
    generated_path = generate_html()
    send_via_satria_bot(generated_path)

