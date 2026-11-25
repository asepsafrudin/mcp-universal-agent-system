# Bukti TDD — Fase 3: Reliabilitas dan Observabilitas

## Cakupan dan keputusan

User journey: pemanggil mengirim request ke server MCP, request dapat ditelusuri lewat downstream dengan ID yang tervalidasi, readiness hanya bergantung pada dependensi keras, dan operasi gagal tidak diulang kecuali metadata tool secara eksplisit menyatakan idempoten.

Keputusan pengguna: log JSON tanpa endpoint metrics/dependensi baru; readiness mengikuti dependensi keras manifest; retry dan fallback hanya untuk tool yang ditandai idempoten.

## Bukti RED/GREEN

| Perilaku | Bukti RED | Bukti GREEN | Jaminan |
|---|---|---|---|
| Request ID tervalidasi, masuk ke event request/tool, dan diteruskan ke downstream | Checkpoint tes `5701184`; sebelum implementasi, 19 tes Fase 3 gagal pada readiness, metadata, dan korelasi | `python -m pytest servers/tests/test_observability.py servers/orchestrator/tests/test_orchestrator.py servers/tests/security/test_phase1_core_boundary.py -q` — 116 passed | ID invalid diganti UUID; event JSON mencatat status/durasi tanpa payload/error; header ID sampai pada lookup metadata dan pemanggilan tool downstream |
| Liveness dan readiness dibedakan pada semua entrypoint HTTP | Tes route health gagal sebelum helper bersama ditambahkan | Perintah targeted di atas — 116 passed; `make test` — 376 passed | `/health/live` tetap sehat saat dependency gagal; `/health/ready` memberi 503; Orchestrator hanya memeriksa `config.PLANNING_DEPENDENCY` |
| Tool memiliki metadata idempotensi dengan default aman | Tes metadata gagal sebelum field ditambahkan | Perintah targeted di atas — 116 passed | Metadata default `false`; hanya operasi baca file yang ditandai `true` |
| Retry/fallback hanya memutar ulang operasi idempoten | Tes retry-safe gagal sebelum executor menggunakan metadata; checkpoint tes `5701184` | Perintah targeted di atas — 116 passed | Tool non-idempoten dicoba sekali; kegagalan/missing metadata fail-closed; fallback mensyaratkan metadata idempoten pada server fallback |

Checkpoint implementasi GREEN setelah tes dan lint: dicatat pada commit implementasi Fase 3.

## Validasi akhir

- `make test` — 376 passed, 9 warning deprecation dari dependensi/kode yang sudah ada.
- `make lint` — lulus.
- Lint terarah untuk berkas Fase 3 — lulus.
- Coverage terarah pada modul yang disentuh — 70% total; executor 98%, base 79%, client 61%, main 46%, security primitives 68%. Angka modul gabungan dipengaruhi fungsi lama di berkas luas yang tidak menjadi sasaran fase ini; coverage global 80% tidak dibuktikan.
- `python3 scripts/ops/mcp_servers.py status` — 4/11 server hidup pada lingkungan ini.
- `bash scripts/ops/mcp_health_check.sh` — tidak selesai: `SYS_DB_USER not set`. Health/readiness operasional tidak dapat diverifikasi end-to-end karena konfigurasi lingkungan dan beberapa layanan tidak tersedia.

## Batas dan tindak lanjut

- Tidak ada endpoint metrics atau dependency observability baru.
- Tidak ada pengujian dengan layanan downstream production; propagasi dan retry diuji menggunakan test doubles.
- Pemeriksaan readiness telah dikonfirmasi melalui tes unit/integrasi; readiness pada layanan yang berjalan perlu diverifikasi kembali setelah `SYS_DB_USER` tersedia dan dependensi dijalankan.
