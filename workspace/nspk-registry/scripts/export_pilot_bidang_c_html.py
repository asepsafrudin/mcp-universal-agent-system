"""
scripts/export_pilot_bidang_c_html.py
Menghasilkan dokumen single HTML untuk Laporan Indeks Pemetaan Kewenangan Bidang C (Pilot).
"""

import sys
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
MODULE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MODULE_ROOT))

from nspk_core.db import get_db

def generate_html_report() -> Path:
    with get_db() as conn:
        with conn.cursor() as cur:
            # 1. Ambil Ringkasan Indikator L3
            cur.execute("""
                SELECT 
                    bidang_kode, nama_bidang, total_regulasi_terdaftar, total_klausul_terekstrak,
                    total_edges_draf, total_edges_tervalidasi, alignment_index_pct,
                    autonomy_erosion_score_pct, unfunded_mandate_ratio_pct, count_beban_apbd
                FROM vw_nspk_indikator_urusan
                WHERE bidang_kode = 'C';
            """)
            row_l3 = cur.fetchone()

            # 2. Ambil Rincian 18 Edge Pilot
            cur.execute("""
                SELECT 
                    e.id,
                    e.kode_lampiran_kanonik,
                    e.tipe_relasi,
                    e.subtipe_beban,
                    e.status_validasi,
                    e.skor_keyakinan,
                    e.alasan_telaah,
                    r.jenis_regulasi,
                    r.nomor,
                    r.tahun,
                    r.judul,
                    k.nomor_pasal,
                    k.nomor_ayat,
                    k.teks_klausul
                FROM nspk_edge_relasi e
                JOIN nspk_klausul_pasal k ON e.klausul_id = k.id
                JOIN nspk_regulasi_master r ON k.regulasi_id = r.id
                WHERE e.bidang_kode = 'C'
                ORDER BY e.kode_lampiran_kanonik, k.nomor_pasal, e.id;
            """)
            edges = cur.fetchall()

    export_dir = REPO_ROOT / "workspace" / "nspk-registry" / "storage" / "reports"
    export_dir.mkdir(parents=True, exist_ok=True)
    export_file = export_dir / "index_kewenangan_bidang_c_pilot.html"

    kanonik_desc = {
        "C.02.01.KAB": ("Sub-2 Air Minum", "Kabupaten/Kota", "Pengelolaan dan pengembangan SPAM di Daerah kabupaten/kota"),
        "C.07.01.KAB": ("Sub-7 Bangunan Gedung", "Kabupaten/Kota", "Penyelenggaraan bangunan gedung di wilayah kabupaten/kota & IMB/PBG"),
        "C.09.01.PROV": ("Sub-9 Jalan", "Provinsi & Kab/Kota", "Penyelenggaraan jalan provinsi dan jalan kabupaten/kota sesuai status"),
        "C.11.01.KAB": ("Sub-11 Penataan Ruang", "Kabupaten/Kota", "Penyelenggaraan penataan ruang daerah kabupaten/kota & KKPR lokal"),
    }

    rows_html = ""
    for e in edges:
        e_id, kanonik, tipe, beban, status, skor, telaah, reg_jenis, reg_no, reg_th, reg_judul, psl, ayat, teks = e
        sub_info, level_info, butir_info = kanonik_desc.get(kanonik, ("Sub-urusan Lain", "Daerah", "Kewenangan UU 23"))
        
        badge_tipe = "badge-sejalan" if tipe == "SEJALAN" else ("badge-menggeser" if "MENGGESER" in tipe else "badge-membebani")
        clean_teks = teks.replace("\n", " ").strip()
        if len(clean_teks) > 240:
            clean_teks = clean_teks[:240] + "..."

        beban_html = f'<br><span class="badge badge-beban">{beban}</span>' if beban else ""

        rows_html += f"""
                    <tr>
                        <td>
                            <span class="code-pill">{kanonik}</span><br>
                            <span class="badge badge-level" style="margin-top: 5px;">{level_info}</span><br>
                            <span style="font-size: 0.75rem; color: #94a3b8; display:inline-block; margin-top:4px;">{sub_info}</span>
                        </td>
                        <td>
                            <strong style="color: #fff;">{reg_jenis} {reg_no}/{reg_th}</strong><br>
                            <span style="font-size: 0.78rem; color: #94a3b8;">Pasal {psl} ayat ({ayat})</span>
                        </td>
                        <td>
                            <span class="badge {badge_tipe}">{tipe}</span>{beban_html}<br>
                            <span style="font-size: 0.72rem; color: #94a3b8; display:inline-block; margin-top:4px;">Confidence: {skor}</span>
                        </td>
                        <td>
                            <div class="telaah-text"><strong>Telaah Analis:</strong> {telaah}</div>
                            <div class="clause-box"><strong>Kutipan Naskah:</strong> {clean_teks}</div>
                        </td>
                    </tr>
        """

    html = f"""<!DOCTYPE html>
<html lang="id">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Indeks Pemetaan Kewenangan Bidang C (PUPR) - NSPK Living Registry</title>
    <style>
        :root {{
            --bg-main: #0f172a;
            --card-bg: #1e293b;
            --text-main: #f8fafc;
            --text-muted: #94a3b8;
            --border-color: #334155;
            --accent-blue: #38bdf8;
            --accent-green: #4ade80;
            --accent-yellow: #facc15;
            --accent-red: #f87171;
            --accent-purple: #c084fc;
        }}
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background-color: var(--bg-main);
            color: var(--text-main);
            padding: 24px;
            line-height: 1.5;
        }}
        .container {{ max-width: 1280px; margin: 0 auto; }}
        header {{
            background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
            border: 1px solid var(--border-color);
            padding: 32px;
            border-radius: 16px;
            margin-bottom: 24px;
            box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.3);
        }}
        .badge-header {{
            display: inline-block;
            background: rgba(56, 189, 248, 0.15);
            color: var(--accent-blue);
            font-size: 0.8rem;
            font-weight: 700;
            padding: 4px 12px;
            border-radius: 9999px;
            letter-spacing: 0.05em;
            margin-bottom: 12px;
            border: 1px solid rgba(56, 189, 248, 0.3);
        }}
        h1 {{ font-size: 1.85rem; font-weight: 800; color: #fff; margin-bottom: 8px; }}
        p.subtitle {{ color: var(--text-muted); font-size: 0.95rem; margin-bottom: 16px; }}
        .meta-bar {{
            display: flex;
            flex-wrap: wrap;
            gap: 16px;
            font-size: 0.85rem;
            color: var(--text-muted);
            border-top: 1px solid var(--border-color);
            padding-top: 16px;
        }}
        .meta-bar span strong {{ color: #fff; }}
        
        .kpi-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 16px;
            margin-bottom: 24px;
        }}
        .kpi-card {{
            background: var(--card-bg);
            border: 1px solid var(--border-color);
            padding: 20px;
            border-radius: 12px;
        }}
        .kpi-label {{ font-size: 0.8rem; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 6px; }}
        .kpi-value {{ font-size: 1.8rem; font-weight: 800; color: #fff; margin-bottom: 4px; }}
        .kpi-desc {{ font-size: 0.75rem; color: var(--text-muted); }}

        .table-card {{
            background: var(--card-bg);
            border: 1px solid var(--border-color);
            border-radius: 14px;
            overflow: hidden;
            margin-bottom: 24px;
            box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.2);
        }}
        .table-header-box {{
            padding: 20px 24px;
            border-bottom: 1px solid var(--border-color);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        .table-title {{ font-size: 1.15rem; font-weight: 700; color: #fff; }}
        table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 0.875rem;
            text-align: left;
        }}
        th {{
            background-color: rgba(15, 23, 42, 0.6);
            color: var(--text-muted);
            font-weight: 600;
            padding: 14px 18px;
            border-bottom: 1px solid var(--border-color);
            text-transform: uppercase;
            font-size: 0.75rem;
            letter-spacing: 0.05em;
        }}
        td {{
            padding: 16px 18px;
            border-bottom: 1px solid var(--border-color);
            vertical-align: top;
        }}
        tr:last-child td {{ border-bottom: none; }}
        tr:hover td {{ background-color: rgba(255, 255, 255, 0.02); }}
        
        .badge {{
            display: inline-block;
            font-size: 0.72rem;
            font-weight: 700;
            padding: 3px 8px;
            border-radius: 6px;
            text-transform: uppercase;
            white-space: nowrap;
        }}
        .badge-sejalan {{ background: rgba(74, 222, 128, 0.15); color: var(--accent-green); border: 1px solid rgba(74, 222, 128, 0.3); }}
        .badge-menggeser {{ background: rgba(248, 113, 113, 0.15); color: var(--accent-red); border: 1px solid rgba(248, 113, 113, 0.3); }}
        .badge-membebani {{ background: rgba(250, 204, 21, 0.15); color: var(--accent-yellow); border: 1px solid rgba(250, 204, 21, 0.3); }}
        .badge-beban {{ background: rgba(192, 132, 252, 0.15); color: var(--accent-purple); border: 1px solid rgba(192, 132, 252, 0.3); }}
        .badge-level {{ background: rgba(56, 189, 248, 0.15); color: var(--accent-blue); border: 1px solid rgba(56, 189, 248, 0.3); }}

        .code-pill {{
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            background: #0f172a;
            padding: 3px 6px;
            border-radius: 4px;
            font-size: 0.8rem;
            color: var(--accent-blue);
            border: 1px solid var(--border-color);
        }}
        .clause-box {{
            background: rgba(15, 23, 42, 0.5);
            border: 1px solid rgba(255, 255, 255, 0.07);
            padding: 10px 12px;
            border-radius: 8px;
            font-size: 0.82rem;
            color: #cbd5e1;
            margin-top: 6px;
        }}
        .telaah-text {{
            font-size: 0.82rem;
            color: #e2e8f0;
            line-height: 1.4;
        }}
        footer {{
            text-align: center;
            padding: 24px;
            font-size: 0.8rem;
            color: var(--text-muted);
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <span class="badge-header">LAPORAN HASIL PILOT &middot; NSPK LIVING REGISTRY</span>
            <h1>Indeks Pemetaan Kewenangan: Bidang C (Pekerjaan Umum & Penataan Ruang)</h1>
            <p class="subtitle">Hasil Telaah Relasi Klausul Regulasi Sektoral terhadap Butir Pembagian Kewenangan Kanonik UU No. 23 Tahun 2014</p>
            <div class="meta-bar">
                <span>Rilis Dataset: <strong>RELEASE-2026.11-PILOT</strong></span>
                <span>Status Validasi: <strong>{row_l3[5]} Tervalidasi G2 Analis Kemendagri</strong></span>
                <span>Poros Sentral: <strong>Lampiran UU 23/2014 (Bidang C: Sub 1 s.d. 11)</strong></span>
                <span>Generated At: <strong>{datetime.now().strftime("%d %b %Y %H:%M WIB")}</strong></span>
            </div>
        </header>

        <div class="kpi-grid">
            <div class="kpi-card">
                <div class="kpi-label">Alignment Index (AI)</div>
                <div class="kpi-value" style="color: var(--accent-green);">{row_l3[6]}%</div>
                <div class="kpi-desc">Klausul harmonis & selaras dengan hierarki kewenangan daerah</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Autonomy Erosion Score (AES)</div>
                <div class="kpi-value" style="color: var(--accent-red);">{row_l3[7]}%</div>
                <div class="kpi-desc">Resentralisasi fungsional via OSS/SIMBG & pengambilalihan pusat</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Unfunded Mandate Ratio (UMR)</div>
                <div class="kpi-value" style="color: var(--accent-yellow);">{row_l3[8]}%</div>
                <div class="kpi-desc">Beban pemenuhan SPM Air Minum wajib mutlak APBD</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Total Klausul Terekstrak</div>
                <div class="kpi-value">{row_l3[3]:,}</div>
                <div class="kpi-desc">Dari 12 regulasi teknis (UU Cipta Kerja, PP, Permen PUPR)</div>
            </div>
        </div>

        <div class="table-card">
            <div class="table-header-box">
                <div class="table-title">Matriks Pemetaan 18 Edge Klausul ke Butir Kewenangan 3 Tingkat</div>
                <span class="badge badge-sejalan">Status: DIVALIDASI_G2</span>
            </div>
            <table>
                <thead>
                    <tr>
                        <th style="width: 150px;">Alamat Kanonik L0</th>
                        <th style="width: 180px;">Regulasi & Klausul L1</th>
                        <th style="width: 160px;">Tipologi Relasi L2</th>
                        <th>Kutipan Klausul & Analisis Telaah Kewenangan</th>
                    </tr>
                </thead>
                <tbody>
{rows_html}
                </tbody>
            </table>
        </div>

        <footer>
            NSPK Living Registry & Harvester Engine &middot; Direktorat Jenderal Bina Pembangunan Daerah, Kementerian Dalam Negeri
        </footer>
    </div>
</body>
</html>
"""
    with open(export_file, "w", encoding="utf-8") as f:
        f.write(html)

    return export_file

if __name__ == "__main__":
    out = generate_html_report()
    print(f"Generated HTML Report: {out} ({out.stat().st_size} bytes)")
