# serve/ — Kanal Baca Statis Proyek

Server **statis read-only** (FastAPI + `StaticFiles`) untuk menyajikan HTML turunan proyek
Evaluasi UU 23 2014 agar dapat dibaca dari sisi luar WSL. Server tidak mengubah data.

## Rute

| Rute | Isi | Sumber (default) |
| :--- | :--- | :--- |
| `/` | landing (daftar seksi + berkas) | dibuat saat request, tanpa PII |
| `/health` | JSON status tiap seksi | — |
| `/dokumen/` | saran/masukan **teredaksi** + indeks | `storage/reports/saran_masukan_html_publik/` |
| `/arsip/` | matriks redline UU 23 (project-scoped) **teredaksi** | `storage/reports/arsip_html_publik/` |
| `/review/` | antrean HITL — hanya `BELUM_DIVERIFIKASI` (teredaksi) | `storage/reports/review_html_publik/` |
| `/review/riwayat/` | riwayat HITL `TERVERIFIKASI` (teredaksi) | `storage/reports/review_html_arsip/` |

> Hanya direktori yang ada yang di-mount. Setiap seksi disajikan dari **salinan teredaksi + ber-sidebar**
> (dibuat oleh `scripts/redact_html_dir.py`), bukan langsung dari sumbernya.

## Sidebar menu (lengkap)

Menu navigasi bersama (modul `serve/sidebar.py`) — menu seksi tetap (Landing · Dokumen · Arsip · Review)
+ panel: **Dokumen (43, dengan pencarian)**, **Arsip (5)**, **Review (n)**, dan **"Isi halaman ini"** (TOC).
Tampil di landing, indeks dokumen, tiap halaman dokumen, halaman **review**, dan halaman **arsip**
(di-inject saat publikasi), sehingga seluruh konten saling terhubung dari mana pun.

## Publikasi seksi (redaksi + sidebar)

```bash
P=/home/aseps/MCP/.venv/bin/python
# Dokumen saran/masukan (43, teredaksi) + laporan redaksi
$P scripts/build_doc_html.py --all --redact \
   --out storage/reports/saran_masukan_html_publik \
   --redact-report storage/reports/saran_masukan_html_publik/REDAKSI.md
# Tabel matriks verbatim dari berkas sumber (TASK-214; contoh Kulon Progo)
$P scripts/build_doc_html.py --slug SARM_DAERAH_16_Kulon_Progo --source-tables --redact \
   --out storage/reports/saran_masukan_html_publik
# Verifikasi verbatim (termasuk sel tabel sumber)
$P scripts/build_doc_html.py --verify --slug SARM_DAERAH_16_Kulon_Progo
# Arsip project-scoped (hanya matriks redline UU 23) + sidebar
$P workspace/evaluasi-uu23-2014/scripts/build_arsip_uu23.py
# Antrean review (BELUM) vs riwayat (TERVERIFIKASI) + sidebar
$P workspace/evaluasi-uu23-2014/scripts/build_review_uu23.py
```

> Mengubah HTML statis **tidak** butuh restart; mengubah kode Python server (`serve/*.py`) **butuh** restart.
>
> **Dashboard landing:** `/` membaca cache `storage/reports/dashboard_status.json` (6 kartu,
> progres HITL, sebaran artefak/target/kategori, kesehatan data, akses cepat, artifact terbaru).
> Regenerasi cache setelah perubahan data:
> ```bash
> $P workspace/evaluasi-uu23-2014/scripts/build_dashboard_status.py
> ```
> Bila cache belum ada, landing jatuh ke daftar seksi lama.
>
> **Anti-duplikasi sidebar:** panel seksi yang sedang dibuka tidak diulang. `/` hanya menu seksi;
> `/dokumen/` tidak menampilkan panel Dokumen (tabel utama sudah berisi daftar); `/arsip/` tidak
> menampilkan panel Arsip; `/review/` dan `/review/riwayat/` tidak menampilkan panel Review.
> Halaman dokumen tunggal tetap menampilkan panel Dokumen + Arsip + TOC.

## Menjalankan

```bash
P=/home/aseps/MCP/.venv/bin/python
cd /home/aseps/MCP/workspace/evaluasi-uu23-2014
PYTHONPATH=. $P -m uvicorn serve.serve_reports:app --host 0.0.0.0 --port 8085
# atau
$P serve/serve_reports.py
```

Port terdaftar: **8085** (`config/port-registry.json`, service `evaluasi-uu23-serve`).

## Env

| Variabel | Default |
| :--- | :--- |
| `UU23_SERVE_PORT` | `8085` |
| `UU23_SERVE_DOKUMEN_DIR` | `<repo>/storage/reports/saran_masukan_html_publik` |
| `UU23_SERVE_ARSIP_DIR` | `<repo>/storage/reports/arsip_html_publik` |
| `UU23_SERVE_REVIEW_DIR` | `<repo>/storage/reports/review_html_publik` |

## systemd

Unit tersedia di `infrastructure/systemd/evaluasi-uu23-serve.service`. Pemasangan butuh `sudo`
(di luar kebijakan workspace) — pemilik yang memasang.

## Batas

- Read-only: hanya GET; tidak menulis dataset/DB/skema.
- Bukan pengganti portal kanonik `/api/uu23` di korespondensi-server.
- Tanpa layanan eksternal; halaman self-contained & print-friendly.
