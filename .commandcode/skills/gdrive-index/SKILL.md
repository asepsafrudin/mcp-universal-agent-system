---
name: gdrive-index
description: Menjalankan dan memelihara generator indeks peraturan/kebijakan Google Drive pada README folder Dokumentasi Produk Hukum dan Kebijakan. Gunakan saat pengguna minta "update indeks README", "tambah/backfill tahun 2025", "sinkronkan daftar peraturan", "jalankan build_index_readme", atau "verifikasi indeks GDrive".
argument-hint: "[tahun|dry-run|verify]"
---

# GDrive Index — Generator README Peraturan

Playbook untuk memperbarui tabel peraturan/kebijakan di README dari folder
Google Drive, baik dijalankan langsung, lewat MCP `script_pipeline_run`, maupun
oleh MAF.

## Ruang lingkup

- Proyek: `/home/aseps/MCP/workspace/Gdrive-sync/dokumentasi-produk-hukum-kebijakan`
- Generator: `build_index_readme.py` (di direktori proyek)
- Wrapper MCP/MAF: `/home/aseps/MCP/scripts/run_gdrive_index.py`
- Cache & override: `/home/aseps/MCP/storage/admin_data/gdrive_index/`
- README: `README.md` (blok `BEGIN:INDEX` … `END:INDEX`)
- Laporan validasi: `/home/aseps/MCP/storage/reports/gdrive-index-validation-{tahun}.md`
- Kredensial utama: `/home/aseps/MCP/config/credentials/google/asepsafrudin/sa-new-mcp-unified.json`

## Prasyarat

- Interpreter: `/home/aseps/MCP/.venv/bin/python`
- **Dilarang `sudo`** untuk seluruh operasi.
- Service account harus tersedia; OAuth token lama bisa `invalid_grant`.
- Wrapper wajib dipanggil dari `scripts/` agar lolos allowlist
  `EnforcementMiddleware` (`scripts/`, `storage/`, `scratch/`, `brain/`).

## Cara menjalankan

### 1. Langsung dari shell

```bash
cd /home/aseps/MCP
/home/aseps/MCP/.venv/bin/python scripts/run_gdrive_index.py --year 2026 --dry-run
/home/aseps/MCP/.venv/bin/python scripts/run_gdrive_index.py --year 2026
```

### 2. MCP `script_pipeline_run`

```text
script_pipeline_run(
  script_path="/home/aseps/MCP/scripts/run_gdrive_index.py",
  args='["--year","2026","--dry-run"]'
)
```

Ulangi tanpa `--dry-run` setelah hasil pratinjau sesuai.

### 3. MAF

```python
from core.agent_framework.code_agent import MAFCodeAgent

agent = MAFCodeAgent(profile="gdrive-index")
await agent.execute_task(
    "Perbarui indeks README tahun 2026 memakai "
    "/home/aseps/MCP/scripts/run_gdrive_index.py. "
    "Jalankan --dry-run dulu, lalu apply, dan verifikasi hasilnya."
)
```

Atau ekspos sebagai MCP server:

```bash
/home/aseps/MCP/.venv/bin/python core/agent-framework/bidirectional_server.py --agent gdrive
```

**Jangan memakai `run_shell`** untuk menjalankan generator: whitelist-nya hanya
perintah read-only dan tidak mengizinkan `python3 <script>`.

## Alur wajib

1. Jalankan `--dry-run` dan periksa ringkasan.
2. Untuk 2026, baseline yang benar: **16 dokumen**, **0 needs_review**,
   **1 dikecualikan** (TOR), **8 duplikat konten** digabung.
3. Jalankan tanpa `--dry-run`.
4. Verifikasi:
   - tepat satu pasang marker `BEGIN:INDEX`/`END:INDEX` di awal baris;
   - tree 946 baris identik dengan `tree_output.txt`;
   - 16 baris berisi `[PDF](` di blok indeks;
   - laporan validasi diperbarui di `storage/reports/`.
5. Jalankan ulang generator: README harus **idempoten** (diff kosong).

## Menambah tahun lain

- Ganti `--year`.
- Jika tahun tersebut belum punya dokumen indeks Google Docs, sediakan
  `storage/admin_data/gdrive_index/overrides_{tahun}.json` untuk dokumen scan
  atau metadata yang sudah diverifikasi manual.
- Jangan mengarang nomor/judul. Item yang tidak lolos validasi harus muncul
  sebagai `needs_review` di laporan, bukan dihapus diam-diam.

## Guardrails

- **No sudo** dan tidak menulis state ke `core/`, `scripts/`, atau `docs/00-meta/`.
- Jangan mengedit blok indeks README secara manual; generator adalah satu-satunya penulis.
- Jangan menaruh literal `<!-- BEGIN:INDEX -->` di prosa README (bisa memicu marker ganda).
- OCR dokumen scan memakai RunPod (`runpod_ocr_process` /
  `runpod_process_heavy_document`), bukan Google Cloud Vision untuk jalur baru.
- Memori/knowledge memakai namespace resmi (`shared_legal` atau
  `puu:regulasi:pencari`); namespace `default` dilarang.

## Troubleshooting

- `invalid_grant: Bad Request` → gunakan service account, atau
  `--credentials <path>`.
- `Marker indeks tidak konsisten` → pastikan hanya ada satu pasang marker di
  awal baris; periksa prosa yang memuat literal marker.
- `Akses Ditolak: Path ... di luar allowlist` → panggil wrapper di `scripts/`,
  jangan memanggil generator langsung lewat `script_pipeline_run`.
- `Command ... is not in the allowed whitelist` → jangan `run_shell`; gunakan
  `script_pipeline_run`.
