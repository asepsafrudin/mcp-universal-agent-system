# Bukti TDD — Health Agent Web Korespondensi dan GHS

**Tanggal:** 12 Desember 2026  
**Sumber kebutuhan:** Persetujuan pengguna dalam sesi operasional 12 Desember 2026.  
**Cakupan:** Pemantauan web Korespondensi dan GHS, pemulihan unit user GHS, serta perlindungan percobaan restart berulang.

## Perjalanan pengguna

1. Sebagai operator, saya ingin melihat status API, frontend, dan tunnel Korespondensi/GHS dalam pemeriksaan health yang sudah berjalan, agar gangguan startup setelah reboot terdeteksi dan dilaporkan.
2. Sebagai operator, saya ingin pemulihan GHS berjalan tanpa sudo dan hanya pada unit yang diizinkan, agar tindakan otomatis terbatas pada layanan milik akun.
3. Sebagai operator, saya ingin restart diverifikasi terhadap kesehatan aplikasi dan dihentikan oleh circuit breaker jika tetap gagal, agar service tidak dicoba ulang tanpa batas.

## Bukti RED/GREEN

- **RED awal:** tes baru gagal karena target GHS belum ada, pemeriksaan unit user belum tersedia, dan helper pemulihan unit GHS belum diimplementasikan.
- **RED pascarestart:** tes gagal karena agent belum menguji endpoint setelah `systemctl --user restart`; kegagalan endpoint tidak dihitung ke circuit breaker.
- **GREEN akhir:**  
  `.venv/bin/python -m pytest -q tests/test_health_monitor_triage.py`  
  Hasil: `34 passed`.
- **Coverage:**  
  `COVERAGE_FILE=/tmp/mcp-health-agent-audit.coverage .venv/bin/python -m pytest --cov=scripts.mcp_health_monitor --cov=scripts.ops.mcp_self_heal --cov-report=term -q tests/test_health_monitor_triage.py`  
  Hasil keseluruhan: **83%** (`mcp_health_monitor.py` 82%, `mcp_self_heal.py` 84%).
- **Lint dan sintaks:** Ruff lulus untuk berkas Python yang berubah; `bash -n scripts/ops/mcp_tier1_monitor.sh` lulus.
- **Validasi unit:** `systemd-analyze verify infrastructure/systemd/ghs-keuangan-frontend.service` berexit 0. Output hanya berisi peringatan lama pada `contacts-sync.timer`, bukan unit GHS.
- **Pemeriksaan langsung:** frontend dan backend GHS membalas HTTP 200; unit frontend enabled/active, `NRestarts=0`; tunnel GHS active.
- **Bukti cron:** siklus `11:35:02` melaporkan API, frontend, dan tunnel GHS healthy. State frontend berubah menjadi `consecutive_failures=0`, `last_result=healthy`.

## Jaminan tes

| Jaminan | Tes |
|---|---|
| Target web Korespondensi/GHS dan laporan status tunnel tercakup | `test_monitor_includes_korespondensi_and_ghs_web_targets`, `test_monitor_reports_ghs_tunnel_unit_status`, `test_monitor_writes_healthy_web_status_report` |
| Unit yang belum terpasang atau tidak dapat diverifikasi dilaporkan fail-closed dan tidak direstart | `test_monitor_reports_uninstalled_ghs_frontend_unit`, `test_user_unit_probe_failure_is_not_reported_as_missing`, `test_self_heal_skips_ghs_unit_that_has_not_been_installed` |
| Pemulihan hanya untuk allowlist GHS dan tetap mematuhi cooldown/circuit breaker | `test_self_heal_selects_only_allowlisted_ghs_user_units_with_guards`, `test_self_heal_rejects_non_allowlisted_user_unit`, `test_repeated_unhealthy_restarts_trip_the_circuit_breaker` |
| Perintah restart sukses tetapi endpoint tetap gagal dihitung sebagai kegagalan pemulihan | `test_self_heal_counts_restart_as_failed_when_http_never_recovers`, `test_self_heal_main_records_post_restart_result` |
| Unit tunnel harus aktif setelah restart; HTTP probe menerima 200 dan berhenti saat timeout | `test_self_heal_requires_user_unit_active_after_tunnel_restart`, `test_wait_for_http_health_accepts_http_200`, `test_wait_for_http_health_returns_false_when_timeout_expires` |
| Kegagalan sebelumnya direset sesudah layanan sehat, termasuk saat cron menjalankan rekonsiliasi siklus sehat | `test_healthy_user_unit_clears_previous_consecutive_failures`, `test_self_heal_main_resets_recovered_state_without_restarting_units` |
| Health monitor mempertahankan perilaku status/alert dan self-heal gagal-aman pada status hilang/rusak | `test_monitor_main_exits_zero_without_sending_alerts`, `test_monitor_main_flushes_and_reports_alerts`, `test_self_heal_main_fails_closed_for_missing_or_invalid_health_status` |

## Batas verifikasi

- `make gate` penuh tidak dijalankan; tes dan lint difokuskan pada health agent.
- Tes cakupan ini adalah unit/integration lokal, bukan uji akses dari perangkat lain di jaringan.
- Perubahan lokal lain yang sudah ada pada workspace tidak termasuk dalam perubahan atau commit tugas ini.
