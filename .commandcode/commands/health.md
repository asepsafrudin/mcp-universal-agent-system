Jalankan health check sistem dan ringkas hasilnya.

1. Jalankan `bash scripts/ops/mcp_health_check.sh` (tambahkan `--json` bila perlu di-parse).
2. Ringkas dalam **Bahasa Indonesia**: status tiap seksi (PostgreSQL, Redis, MCP SSE, jumlah tool, SQLite, LTM, workspace hygiene, port/cron registry, skills), apa yang gagal, dan kesimpulan.
3. Sertakan exit code dan perintah persis yang dijalankan sebagai bukti. Jangan mengklaim hijau tanpa keluaran.

Fokus tambahan: $ARGUMENTS
