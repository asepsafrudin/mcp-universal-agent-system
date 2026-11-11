---
name: code-and-ui-audit
description: Audit ganda proyek — kode (typecheck/build TS, ruff Python, higiene workspace sudo/secret/namespace) dan tampilan anti-"AI slop" (gate frontend_detect/Impeccable 59 aturan + screenshot desktop/mobile untuk kritik visual). Gunakan saat "audit kode", "audit UI", "cek AI slop", "audit projek", "code and ui audit", "review komprehensif".
argument-hint: "<target_path> [--url URL] [--semantic]"
---

# Code & UI Anti-Slop Audit

Runner: `scripts/run_project_dual_audit.py` · Tool MCP: `run_project_audit` · Gate: `make dual-audit-check` · Test: `tests/test_run_project_dual_audit.py`.

## Menjalankan

```bash
.venv/bin/python scripts/run_project_dual_audit.py <path_proyek> [--url http://127.0.0.1:<port>/] [--semantic] [--json] [--output FILE]
```

- `--url`: aktifkan screenshot desktop (1440×900) + mobile (375×812) via Playwright. Pakai port dari
  `config/port-registry.json` (mis. `vite preview --port <port> --strictPort`). Jangan pakai `file://`
  untuk build Vite (aset absolut gagal dimuat → screenshot kosong).
- `--semantic`: aktifkan pass review semantik LLM (`httpx.AsyncClient`, rantai Groq → OpenRouter) ala Qodo PR-Agent.
- Exit: `0` PASSED · `2` NEEDS_REVISION · `1` galat operasional.
- Laporan & screenshot → `storage/reports/dual-audit/`.

## Yang diperiksa (sesuai kode)

| Track | Pemeriksaan | Blocker bila |
|---|---|---|
| A | `tsc --noEmit` (bila ada `tsconfig.json`) | ada `error TS` |
| A | `vite build` ke **dir sementara** (tanpa menimpa `dist/`) | build gagal |
| A | `ruff --select E9,F,B,S` (bila ada `.py`) | E9/F821/S* |
| A | `sudo` (selain `sudo chown`) di `.sh/.py` | ditemukan |
| A | secret hardcode (snippet disensor) | ditemukan |
| A | `namespace="default"` | ditemukan |
| A | review semantik LLM (bila `--semantic`) | temuan `severity: error` |
| B | `frontend_detect` | exit ≠ 0 atau galat operasional |
| B | screenshot (opsional `--url`) | — (bahan kritik visual) |

Skor 0–100 hanya **indikator**; gate ditentukan blocker + exit code detector.

## Alur agen

1. Jalankan runner (atau tool MCP `run_project_audit`); baca laporan.
2. Perbaiki blocker kode di sumbernya (bukan menonaktifkan pemeriksaan).
3. Temuan UI: perbaiki desain. Bila **false positive** terbukti, pakai waiver beralasan —
   `// impeccable-disable-next-line <rule>: alasan` — **jangan hapus fitur demi lolos gate**.
4. Bila ada `--url`: lihat screenshot, kritik hierarki, spacing, kontras, konsistensi font, density.
   Detector bukan penilai rasa desain.
5. Jalankan ulang hingga exit 0; sertakan path laporan sebagai bukti.

## Batasan yang diketahui

- Review semantik LLM (`--semantic`) memindai maksimal 5 berkas terbaru (≤10.000 karakter) per eksekusi.
- Deteksi secret berbasis regex (heuristik), bukan pengganti secret scanner khusus.
- Tool MCP `run_project_audit` aktif di sesi baru setelah `mcp-unified.service` di-reload.
