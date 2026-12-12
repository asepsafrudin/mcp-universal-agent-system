# 09-cron-registry — Protokol Penjadwalan & Cron Job Registry

> **Status**: Aktif sejak 2026-08-07
> **Owner**: 🤖 Antigravity Agent
> **Kategori**: 04 — Operations
> **Lokasi terkait**: [`config/cron-registry.json`](../../config/cron-registry.json), [`scripts/cron_registry_audit.py`](../../scripts/cron_registry_audit.py)

Dokumen ini menjelaskan **Protokol Cron Job Registry** yang wajib dipatuhi oleh seluruh developer dan AI Agent untuk mengelola, mendaftarkan, dan merencanakan tugas berkala (cron jobs) di dalam ekosistem MCP Unified guna menghindari beban kerja tumpang tindih (*resource contention*) dan kegagalan database lock.

---

## 1. Latar Belakang

Ekosistem MCP Unified menjalankan berbagai tugas berkala (seperti sinkronisasi dokumen Google Drive, pembuatan embedding pgvector, pemadatan memori LTM, backup database, dll.). Jika penjadwalan dilakukan tanpa koordinasi, dapat terjadi:
1. **Database Lock**: Dua proses secara bersamaan memodifikasi baris yang sama.
2. **Resource Exhaustion**: CPU/Memory melonjak akibat proses OCR berat yang berjalan bersamaan dengan pembuatan vektor.
3. **API Rate Limiting**: Batas panggilan API Google Drive atau Google Vision terlampaui.

---

## 2. Peta Penjadwalan Aktif (Cron Job Map)

Tugas terjadwal terdaftar resmi saat ini dapat dilihat pada file [`config/cron-registry.json`](../../config/cron-registry.json). Berikut adalah ringkasan pembagian waktu eksekusi:

| Waktu (WIB) | Jadwal (Cron) | Script | Log |
| :--- | :--- | :--- | :--- |
| Setiap 5 menit | `*/5 * * * *` | `scripts/ops/mcp_tier1_monitor.sh` (health + watchdog + web Korespondensi/GHS) | `logs/mcp_tier1_monitor.log` |
| Harian 01:30 | `30 1 * * *` | `scripts/maintenance/sqlite_snapshot.py --all --keep 14` | `logs/sqlite_snapshot.log` |
| Harian 06:00 & 12:00 | `0 6,12 * * *` | `scripts/cron/scrape_srikandi.py --profile default --module surat_masuk --pages 2 --download --sync-db` | `logs/cron_srikandi_sync.log` |
| Harian 07:30 | `30 7 * * *` | `workspace/ghs-keuangan/scripts/cron_ucapan_ulang_tahun.py` (HasanahBot, dedup tahunan) | `logs/cron_ucapan_ulang_tahun.log` |
| Harian 08:15 & 13:15 | `15 8,13 * * *` | `workspace/korespondensi-server/src/scripts/finalize_to_unified_db.py` | `workspace/korespondensi-server/logs/vault_sync.log` |
| Harian 23:30 | `30 23 * * *` | `scripts/ops/verify_wa_notification_policy.py` (verifikasi anti-bloat) | `logs/verify_wa_notification.log` |
| Tiap 5 hari 21:00 | `0 21 */5 * *` | `scripts/cron/cron_monitor_peraturan_bpk.py` | `logs/cron_monitor_peraturan_bpk.log` |
| Tiap 5 hari 21:00 | `0 21 */5 * *` | `scripts/cron/cron_monitor_peraturan_goid.py` | `logs/cron_monitor_peraturan_goid.log` |
| Jumat 09:00 | `0 9 * * 5` | `workspace/ghs-keuangan/scripts/cron_polling_mingguan.py` (HasanahBot) | `logs/cron_polling_mingguan.log` |
| Sabtu 17:00 | `0 17 * * 6` | `workspace/ghs-keuangan/scripts/cron_pengingat_ronda.py` (HasanahBot) | `logs/cron_pengingat_ronda.log` |
| Tiap 2 bulan (tgl 1, bulan ganjil) 05:00 | `0 5 1 1,3,5,7,9,11 *` | `scripts/ops/storage_maintenance_bimonthly.py --apply` | `logs/storage_maintenance.log` |

Total: **11 job**, `python3 scripts/cron_registry_audit.py` → **100 % patuh** (tidak ada job aktif tanpa entri registry).

### 2.1 Kebijakan notifikasi WhatsApp (anti-bloat) & verifikasi harian

Siklus `cron_monitor_peraturan_bpk`/`goid` **tidak boleh** mengirim satu pesan per naskah.
Kebijakan yang ditegakkan:

| Aspek | Aturan | Override |
| :--- | :--- | :--- |
| Alert per-regulasi | **NONAKTIF** default (dulu ±99 pesan/siklus) | `CRON_WA_DETAIL_ALERTS=1` |
| Notifikasi START | **NONAKTIF** default | `CRON_WA_START_NOTIFY=1` |
| Laporan penyelesaian | **Tepat satu** per siklus, dijaga `_report_fingerprint()` (idempoten) | — |
| Jejak audit | `[Notify] Laporan penyelesaian terkirim (fingerprint …)` / `… dilewati` | — |

**Verifikasi otomatis:** `scripts/ops/verify_wa_notification_policy.py` (cron `30 23 * * *`)
membaca log aktif **dan** rotasi (`.log.N`/`.gz`) untuk tanggal berjalan, lalu menetapkan
`PASS` / `FAIL_BLOAT` / `FAIL_MULTI_REPORT` / `WARN_NO_MARKER` / `NO_CYCLE`:

```bash
# cek manual (tanpa mengirim WhatsApp)
/home/aseps/MCP/.venv/bin/python scripts/ops/verify_wa_notification_policy.py --date 2026-12-01 --no-notify
# bukti: storage/reports/wa-notification-verify-<tanggal>.{md,json}
```

Exit code `1` bila terdeteksi regresi (bloat atau laporan ganda), sehingga kegagalan
tidak lolos diam-diam. Ringkasan WhatsApp dikirim **satu kali** per (tanggal, hasil).

### 2.2 Perawatan storage & plafon log

| Mekanisme | Aturan | Bukti/Referensi |
| :--- | :--- | :--- |
| `storage_maintenance_bimonthly.py` | prune backup **>60 hari** via `prune_storage_backups.py` (fail-closed: abort bila daftar rujukan kosong; dry-run default; `--keep-newest-per-family 1`), hapus installer usang >30 hari, tulis laporan + 1 notifikasi | `logs/storage_maintenance.log`, `storage/reports/storage-maintenance-*.md` |
| `prune_storage_backups.py` | wajib `--apply` untuk menghapus, manifest ditulis lebih dulu, exit `2` bila rujukan < `--min-refs` | `storage/reports/prune-backups-*.txt` |
| Plafon journald | `SystemMaxUse=1G`, `SystemMaxFileSize=100M`, `SystemMaxFiles=20` (drop-in `/etc/systemd/journald.conf.d/50-mcp-cap.conf`) | `config/journald-mcp.conf`; cek: `bash scripts/ops/apply_journald_cap.sh --check` |
| Log berkas | `logrotate` (`/etc/logrotate.d/mcp-logs`, weekly/rotate 4/maxsize 50M) | — |


---

## 3. Protokol & SOP Agen (Cron Management Protocol)

Setiap kali AI Agent atau developer ingin menambahkan cron job baru, **WAJIB** mengikuti prosedur berikut:

### Langkah 1: Konsultasi Jadwal Terdaftar
- Baca file [`config/cron-registry.json`](../../config/cron-registry.json) untuk menganalisis beban kerja yang sudah ada.
- **Hindari menumpuk tugas berat di jam yang sama**. Misalnya, jangan menjadwalkan ekstraksi OCR baru tepat di jam `00:00` atau `02:00` karena jam tersebut sudah dialokasikan untuk tugas pemadatan memori dan backup data.

### Langkah 2: Lakukan Audit Sebelum Perubahan
- Jalankan tool audit cron untuk mendeteksi deviasi:
  ```bash
  /home/aseps/MCP/.venv/bin/python /home/aseps/MCP/scripts/cron_registry_audit.py
  ```

### Langkah 3: Daftarkan ke Cron Registry
- Tambahkan entri baru ke file [`config/cron-registry.json`](../../config/cron-registry.json). Format entri wajib mencantumkan:
  - `schedule`: Ekspresi cron standar.
  - `command`: Command lengkap yang dijalankan.
  - `cwd`: Working directory untuk eksekusi.
  - `log_path`: Lokasi file log output (wajib disimpan di folder `logs/` atau `storage/` sesuai aturan *storage isolation*).
  - `description`: Penjelasan rinci fungsi tugas tersebut.

### Langkah 4: Terapkan ke Crontab Sistem
- Terapkan ke crontab user `aseps` tanpa `sudo`:
  ```bash
  crontab -e
  ```
- Lakukan commit perubahan file registry JSON ke git.

---

*Last Updated: 2026-11-29 (sinkron dengan `config/cron-registry.json` 11 job; kebijakan notifikasi WA anti-bloat + verifikasi harian; perawatan storage 2-bulanan)*
