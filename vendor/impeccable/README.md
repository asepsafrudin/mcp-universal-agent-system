# vendor/impeccable — Engine Detector Impeccable

Binary Rust native berdiri sendiri (**static-pie ELF**, linux-x64) untuk deteksi
anti-pattern desain frontend. Berjalan **tanpa node dan tanpa cargo**.

## Isi direktori

| Berkas | Peran |
|--------|-------|
| `bin/impeccable` | Engine binary (engine v4.0.0) — *gitignored* (~20MB) |
| `LICENSE` | Apache-2.0 |
| `VERSION` | Pin provenance (versi + checksum + sumber) |
| `CHECKSUM.sha256` | Checksum untuk verifikasi integritas |
| `fetch.sh` | Unduh ulang + verifikasi (reproducible, tanpa sudo) |
| `NOTICE.md` | Atribusi & lingkup adopsi |

## Memasang / memverifikasi

```bash
# Jika binary belum ada (di-gitignore), unduh & verifikasi:
bash vendor/impeccable/fetch.sh

# Verifikasi checksum binary yang sudah ada:
cd vendor/impeccable && sha256sum -c CHECKSUM.sha256
```

## Penggunaan dasar

```bash
# Telemetry WAJIB dimatikan via env:
DO_NOT_TRACK=1 vendor/impeccable/bin/impeccable detect --json path/ke/file.html
# exit 0 = bersih (tidak ada primary findings)
# exit 2 = ada primary findings
# exit 1 = minimal satu target tak terbaca (operasional)
```

## Catatan lingkungan

- Binary di-*gitignore* (ukuran ~20MB). Reproducible via `fetch.sh` + checksum ter-pin.
- Hanya `detect` (deterministik, **no LLM, no API key**) yang dipakai.
- URL scan butuh Chromium (Puppeteer). Di lingkungan ini **tidak ada Chrome sistem**;
  gunakan scan file HTML/CSS (default), atau arahkan ke Playwright Chromium di
  `~/.cache/ms-playwright/` bila perlu scan URL.
