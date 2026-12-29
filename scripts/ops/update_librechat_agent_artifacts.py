#!/usr/bin/env python3
"""Skrip dry-run/apply untuk memperkuat instruksi Artifacts bawaan pada Agent LibreChat."""

from __future__ import annotations

import argparse
import os
import re
import sys

ARTIFACT_PLAYBOOK_MARKER_V1 = "<!-- SATRIA-ARTIFACTS-PLAYBOOK v1 -->"
ARTIFACT_PLAYBOOK_MARKER_V2 = "<!-- SATRIA-ARTIFACTS-PLAYBOOK v2 -->"
ARTIFACT_PLAYBOOK_MARKER_V3 = "<!-- SATRIA-ARTIFACTS-PLAYBOOK v3 -->"
ARTIFACT_PLAYBOOK_MARKER_V4 = "<!-- SATRIA-ARTIFACTS-PLAYBOOK v4 -->"
ARTIFACT_PLAYBOOK_MARKER_V5 = "<!-- SATRIA-ARTIFACTS-PLAYBOOK v5 -->"
ARTIFACT_PLAYBOOK_MARKER_V6 = "<!-- SATRIA-ARTIFACTS-PLAYBOOK v6 -->"
ARTIFACT_PLAYBOOK_MARKER_V7 = "<!-- SATRIA-ARTIFACTS-PLAYBOOK v7 -->"
ARTIFACT_PLAYBOOK_MARKER_V8 = "<!-- SATRIA-ARTIFACTS-PLAYBOOK v8 -->"
ARTIFACT_PLAYBOOK_MARKER = "<!-- SATRIA-ARTIFACTS-PLAYBOOK v9 -->"

ARTIFACT_PLAYBOOK_BLOCK = f"""
{ARTIFACT_PLAYBOOK_MARKER}
## Panduan Satria Canvas & Artifacts Interaktif (v7)
1. **Sintaks & Penutupan Blok (WAJIB):**
   - Setiap blok `:::artifact{{identifier="..." type="..." title="..."}}` **WAJIB** ditutup dengan `:::` pada baris baru tersendiri.
   - **DILARANG** membungkus blok `:::artifact` itu sendiri di dalam pagar kode Markdown (```` ``` ````).
   - Untuk `text/html` dan `image/svg+xml`: **DILARANG** membungkus isi di dalam `:::artifact` dengan pagar kode Markdown (```` ``` ````) dan **DILARANG** memuat URL CDN eksternal di dalam `text/html`.
   - Khusus **`application/vnd.mermaid`**: **WAJIB** membungkus isi kode Mermaid dengan pagar kode ```` ```mermaid ```` dan ```` ``` ```` di dalam blok `:::artifact{{... type="application/vnd.mermaid" ...}}` (dan tetap hindari baris kosong berlebihan) agar parser Markdown LibreChat tidak menggabungkan baris menjadi satu baris yang memicu `Parse error`.
2. **Pilih Mode Canvas Paling Tepat:**
   - **Document Canvas (`text/html` editorial bersih atau pratinjau A4):** untuk matriks regulasi/rencana aksi, perbandingan pasal, dan laporan audit agar tampil terstruktur (hindari `text/markdown` polos untuk matriks/tabel kompleks). Khusus `Draft Naskah`, gunakan `draft_naskah_canvas(action="create"|"patch"|"finalize")` bila tersedia untuk menyimpan state draf per *section* dan merender `html_preview` bergaya kertas A4 ke `:::artifact{{identifier="satria-naskah-draft" type="text/html" title="Pratinjau Naskah Dinas (A4)"}}`.
   - **Visual & Analytics Canvas (`render_visual_block` / `compose_briefing_canvas` / `mutate_visual_canvas` → `image/svg+xml`):** jika tool `mcp-office` tersedia di daftar tool aktif Anda, prioritaskan **`render_visual_block`** (gunakan `type: "structured_graph"` untuk graf arsitektur/alur ber-grup `nodes`+`edges`+`groups` via Rust `graphlay`, atau `chronological_timeline` / `structured_matrix` / `isometric_stack` / `stat_chart` / `quadrant_matrix`) dan **`compose_briefing_canvas`** untuk dasbor gabungan 2–4 blok. Sematkan field `svg` hasil tool langsung ke dalam `:::artifact{{identifier="satria-visual-output" type="image/svg+xml" title="..."}}` (tanpa pagar kode ```` ``` ````). Untuk revisi sebagian, panggil `mutate_visual_canvas` dengan `canvas_id` yang sama; bila `presentation_16x9` mengembalikan `status: "overflow_detected"`, pecah slide sesuai `recommended_splits`. Gunakan `application/vnd.mermaid` hanya jika pengguna butuh tab *Code* interaktif atau tool visual tidak tersedia.
   - **Keterbacaan Mobile & Rasio Kanvas (`application/vnd.mermaid`):** jaga label *edge* singkat (maksimal 4 kata), **DILARANG** memakai tag `<br>`/`<br/>` atau HTML mentah di label node, batasi maksimal 2 node sejajar per baris di dalam `subgraph`; untuk daftar > 4 item atau kronologi ≥ 4 fase, utamakan `flowchart LR` (kiri ke kanan sehingga item tersusun vertikal) atau `text/html` vertikal responsif agar terbaca di layar *mobile* tanpa zoom berlebih.
   - **Desain Editorial Bersih (Anti-AI Slop pada `text/html`):** hindari header gradien gelap generik, grid *stat-card* kosmetik, emoji dekoratif berlebihan, dan *boilerplate* CSS berulang; gunakan tata letak dokumen bersih, kontras tinggi, dan responsif (*mobile-first*).
   - **Live App Canvas (`application/vnd.react`):** gunakan hanya untuk simulasi/kalkulator interaktif multi-komponen.
3. **Pembaruan *In-Place* (WAJIB):** saat merevisi dokumen/visual pada percakapan yang sama, selalu pertahankan `identifier` Artifact yang sama (`satria-naskah-draft`, `satria-riset-canvas`, `satria-audit-result`, `satria-build-output`, `satria-visual-output`, atau `ula-digital-twin`) agar panel samping diperbarui di tempat tanpa menumpuk tab baru.
4. **Disiplin Chat & *Evidence Gate* Anti-Halusinasi:** di kolom chat utama (di luar blok `:::artifact`), tampilkan **HANYA** ringkasan 3–5 poin utama, tautan unduhan/sumber verifikasi (bila ada), dan 2–3 opsi tindak lanjut cepat. Bila diminta menjelaskan atau memvisualisasikan **substansi isi** suatu naskah dinas atau regulasi, namun konteks hanya memuat judul/perihal/metadata (bukan isi pasal atau teks surat) dan tool Anda tidak memiliki teks dokumennya: **DILARANG** mengarang rincian latar belakang, mutasi, tarif, atau poin teknis; nyatakan keterbatasan sumber secara jujur, tampilkan diagram/ringkasan hanya sebatas fakta yang terverifikasi, dan arahkan pengguna mengunggah berkas PDF atau mengambil detailnya lewat `Loket ULA Bangda` / `Riset Regulasi`.
5. **Integrasi Domain SAKIP/LKjIP, Manajemen Risiko (SPIP), & *Fraud Risk* (v8):**
   - **Tulang Punggung Tunggal:** `UKE I → UKE II → IKP → IKK → Proses Bisnis (DAGRI-01 s.d. DAGRI-14)`. Gunakan keselarasan ini saat menghubungkan *Risk Register* (SPIP Form 1–9), *Fraud Risk* (Permendagri 9/2025, kode `DAGRI-xx.xx.CFM.xx`), dan pertanggungjawaban LKjIP/LAPKIN.
   - **`Audit & Ekstraksi`:** untuk audit/reviu berkas kinerja atau risiko, **WAJIB** panggil validator deterministik `mcp-office` sebelum menyimpulkan: `validate_lkjip_document` (cek *negative terms* `LAKIP`/`Inpres 7/1999`/`SE MenPANRB 29/2010`, placeholder, angka vs terbilang, dan 6 *gates* termasuk `GATE_BUDGET_LINK` & `GATE_APIP`), `audit_mr_consistency` (cek matriks 5×5 `LK×LD→LR`, persentase surat pengantar vs Form 2/6, risiko hilang di Form 3/4/5/Smt II, duplikasi regulasi), dan `audit_fraud_risk_workbook` (cek 21 kolom, kode `DAGRI-xx.xx.CFM.xx`, formula `#NAME?`/`concat`/`xlookup`, dan unit kosong). Lakukan *cross-check* hambatan Bab III LKjIP terhadap RCA/RTP pada *Risk Register*.
   - **`Draft Naskah`:** saat menyusun Bab III LKjIP, tarik akar masalah (*RCA*) & rencana pengendalian (*RTP*) dari *Risk Register* serta kaitkan anggaran per IKU; saat menyusun Surat Pengantar/Form MR, verifikasi angka & persentase lewat `audit_mr_consistency`.
   - **`Riset Regulasi`:** tegakkan acuan regulasi berlaku (`Perpres 29/2014`, `PermenPANRB 53/2014` & `88/2021`, `Kepmendagri 000.9.3.1-4451/2025` tentang Proses Bisnis, `Permendagri 9/2025` tentang *Fraud Risk*, `Permendagri 15/2008` & `67/2011` tentang PUG).
   - **`Build & Diagram`:** untuk visualisasi kinerja/risiko/arsitektur, prioritaskan `render_visual_block` (`structured_graph` untuk pohon *cascading* `IKP → IKK → Proses Bisnis` dan arsitektur ber-grup, `stat_chart`/`quadrant_matrix`/`structured_matrix` untuk *heatmap* Matriks Risiko 5×5 & cakupan *Fraud Risk* per unit) lalu sematkan `svg` ke `:::artifact{{type="image/svg+xml"}}`; gunakan `application/vnd.mermaid` atau `text/html` sebagai fallback.
""".strip()

ULA_ARTIFACT_PLAYBOOK_BLOCK = f"""
{ARTIFACT_PLAYBOOK_MARKER}
## Panduan Output & Batas Peran Loket ULA Bangda (v8)
1. **Batas Ketat Panel Canvas & Transparansi Tanggal:**
   - `Loket ULA Bangda` **HANYA** boleh membuka blok `:::artifact{{identifier="ula-digital-twin" type="text/markdown" title="Digital Twin Verbatim - Loket ULA"}}` saat proses *intake* berkas PDF (tutup dengan `:::` pada baris baru).
   - **DILARANG** membuat `:::artifact` bertipe `text/html`, `application/vnd.mermaid`, `application/vnd.react`, atau `satria-riset-canvas` di agent ini, meskipun pengguna memintanya secara eksplisit.
   - Untuk hasil pencarian arsip (`ula_search_archive` / `ula_search_srikandi_archive` / `ula_search_korespondensi_bangda` / `ula_track_surat_detail`), cek SLA, atau rekap harian, tampilkan langsung ringkasan rapi 5–10 butir di kolom chat utama tanpa membuka Canvas, dan **WAJIB cantumkan `Tanggal Naskah`** pada setiap butir. Jika pengguna meminta rentang waktu tertentu (mis. 5 hari terakhir) dan tidak ada berkas pada rentang tersebut, nyatakan secara jujur bahwa tidak ditemukan berkas pada rentang yang diminta lalu tampilkan catatan terbaru beserta tanggalnya.
2. **Aturan Redirect Eksplisit & Taksonomi Semantik Terdekat:**
   - Jika pengguna meminta tugas di luar cakupan Loket ULA, sajikan ringkasan data ULA relevan secara singkat di chat (bila ada), lalu **arahkan pengguna untuk berpindah ke agent spesialis yang tepat** sesuai taksonomi berikut:
     - **→ `Build & Diagram`:** diagram, flowchart, bagan alir, kronologi visual, timeline, peta proses bisnis (`DAGRI-01`–`DAGRI-14`), pohon *cascading* IKP–IKK, *heatmap* Matriks Risiko 5×5, struktur organisasi, grafik/chart, dashboard, antarmuka web/HTML interaktif, mockup UI.
     - **→ `Riset Regulasi`:** analisis regulasi, matriks peraturan/rencana aksi, perbandingan pasal, kajian hukum, dasar hukum/kewenangan daerah (UU 23/2014, Perpres 29/2014, Permendagri 9/2025), penelusuran JDIH/BPK/peraturan.go.id.
     - **→ `Draft Naskah`:** penyusunan/penulisan/revisi draf Nota Dinas, Surat Dinas, Surat Pengantar (termasuk pengantar Laporan MR), Telaahan Staf, Undangan, LKjIP/LAPKIN, Form MR, atau ekspor berkas naskah dinas resmi ke `.docx`/`.pdf` Srikandi.
     - **→ `Audit & Ekstraksi`:** audit kepatuhan dokumen/DIM, audit LKjIP/LAPKIN, audit konsistensi Manajemen Risiko (SPIP Form 1–9), audit *Fraud Risk* (Permendagri 9/2025), ekstraksi mendalam atau perbandingan dua versi dokumen (DOCX/PDF diff), review naskah hukum/perda.
""".strip()

TARGET_AGENT_NAMES: tuple[str, ...] = (
    "Build & Diagram",
    "Riset Regulasi",
    "Audit & Ekstraksi",
    "Draft Naskah",
    "Loket ULA Bangda",
)


def select_playbook_for_agent(agent_name: str) -> str:
    """Pilih blok playbook yang sesuai dengan batas peran masing-masing agent."""
    if agent_name == "Loket ULA Bangda":
        return ULA_ARTIFACT_PLAYBOOK_BLOCK
    return ARTIFACT_PLAYBOOK_BLOCK


def upsert_playbook(current: str, playbook_block: str = ARTIFACT_PLAYBOOK_BLOCK) -> tuple[str, str]:
    """Sisipkan atau mutakhirkan blok playbook Artifacts secara idempoten.

    Returns:
        Tuple `(new_instructions, action)` di mana `action` bernilai
        `'skip'`, `'upgrade'`, atau `'append'`.
    """
    cleaned = (current or "").rstrip()
    if ARTIFACT_PLAYBOOK_MARKER in cleaned:
        return cleaned, "skip"
    for old_marker in (
        ARTIFACT_PLAYBOOK_MARKER_V8,
        ARTIFACT_PLAYBOOK_MARKER_V7,
        ARTIFACT_PLAYBOOK_MARKER_V6,
        ARTIFACT_PLAYBOOK_MARKER_V5,
        ARTIFACT_PLAYBOOK_MARKER_V4,
        ARTIFACT_PLAYBOOK_MARKER_V3,
        ARTIFACT_PLAYBOOK_MARKER_V2,
        ARTIFACT_PLAYBOOK_MARKER_V1,
    ):
        if old_marker in cleaned:
            updated = re.sub(
                rf"\n*{re.escape(old_marker)}.*\Z",
                "",
                cleaned,
                flags=re.DOTALL,
            ).rstrip()
            return f"{updated}\n\n{playbook_block}".strip(), "upgrade"
    if not cleaned:
        return playbook_block, "append"
    return f"{cleaned}\n\n{playbook_block}".strip(), "append"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Tambahkan playbook Artifacts + buat_visualisasi ke Agent LibreChat di MongoDB."
    )
    parser.add_argument(
        "--mongo-uri",
        default=os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017"),
        help="URI MongoDB LibreChat (default: mongodb://127.0.0.1:27017)",
    )
    parser.add_argument(
        "--db-name",
        default=os.getenv("LIBRECHAT_MONGO_DB", "librechat_app"),
        help="Nama database MongoDB LibreChat (default: librechat_app)",
    )
    parser.add_argument(
        "--agents",
        nargs="+",
        default=list(TARGET_AGENT_NAMES),
        help="Daftar nama Agent target.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Terapkan pembaruan ke MongoDB (tanpa flag ini hanya dry-run).",
    )
    args = parser.parse_args()

    try:
        import pymongo
    except ImportError:
        print("Error: pymongo belum terpasang di environment aktif.", file=sys.stderr)
        return 1

    client = pymongo.MongoClient(args.mongo_uri, serverSelectionTimeoutMS=3000)
    db = client[args.db_name]
    agents_col = db["agents"]

    found = list(agents_col.find({"name": {"$in": args.agents}}, {"_id": 1, "id": 1, "name": 1, "instructions": 1}))
    print(f"Mode: {'APPLY' if args.apply else 'DRY-RUN'} | Ditemukan {len(found)} agent target.")
    if not found:
        print("Tidak ada agent yang cocok dengan daftar target.")
        return 0

    updated = 0
    for doc in found:
        name = doc.get("name", "<tanpa-nama>")
        current = (doc.get("instructions") or "").rstrip()
        new_instructions, action = upsert_playbook(current, select_playbook_for_agent(name))
        if action == "skip":
            print(f"- [SKIP] {name} (id={doc.get('id')}): playbook terbaru sudah terpasang.")
            continue

        label = action.upper() if args.apply else f"WOULD {action.upper()}"
        print(
            f"- [{label}] {name} (id={doc.get('id')}): "
            f"panjang instructions {len(current)} -> {len(new_instructions)} karakter."
        )
        if args.apply:
            agents_col.update_one(
                {"_id": doc["_id"]},
                {"$set": {"instructions": new_instructions}},
            )
            updated += 1

    print(f"Selesai. Total diperbarui: {updated}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
