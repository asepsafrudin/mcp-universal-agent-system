# `services/ui-verifier`

Crate verifier UI headless berbasis **`chromiumoxide`** di Cargo workspace `/home/aseps/MCP` untuk pengecekan UI live oleh agent IDE tanpa memerlukan `chrome://inspect/#remote-debugging` pada sesi browser utama pengguna.

## Fitur Utama
- **Validasi URL & SSRF Guard (`policy.rs`)**: menolak skema non-HTTP(S), kredensial pada URL, dan IP privat secara default (`TargetPolicy::PublicOnly`), serta menyediakan mode eksplisit `--allow-local` (`TargetPolicy::AllowLoopbackUi`) untuk uji UI lokal seperti `http://127.0.0.1:3080`.
- **Kontrak Data Aman (`report.rs`)**: menandai keluaran DOM dengan `trust: "untrusted_external"`, pemotongan teks UTF-8 aman, dan penyimpanan tangkapan layar ke `storage/reports/ui-verifier/`.
- **Deteksi Biner Otomatis (`verifier.rs`)**: membaca `--chrome-path`, `CHROME_PATH`, atau lokasi standar Linux (`/usr/bin/google-chrome`, `/usr/bin/chromium`, dll.) dengan error terstruktur `BROWSER_NOT_FOUND` jika belum terpasang.

## Contoh Pemakaian
```bash
PATH="$HOME/.cargo/bin:$PATH" cargo run -p ui-verifier -- \
  --url http://127.0.0.1:3080/ \
  --allow-local \
  --expect "Satria AI" \
  --screenshot storage/reports/ui-verifier/librechat-home.png
```

## Quality Gate
```bash
make rust-lint
make rust-test
```
