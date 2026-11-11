# Serah Terima — Panel Insight & Konteks Paparan

Dokumen ini hanya **navigasi**: status ada di kartu, riwayat di arsip. Jangan menambah prosa metrik di sini.

**Prompt awal sesi baru (salin apa adanya):**

> Lanjutkan pekerjaan Panel Insight di `workspace/evaluasi-uu23-2014`.
> Baca `docs/insight-state.md`, lalu jalankan
> `/home/aseps/MCP/.venv/bin/python scripts/insight_status.py --check`.
> Jika check gagal, perbarui kartu dari `--emit-block` dan ulangi. Lanjutkan butir
> "Terbuka" di kartu. Jangan mengulang eksplorasi panjang; jangan mengubah data
> ekstraksi/kartu L3/engine.

## 1. Berkas kanonik

| Berkas | Isi |
| :-- | :-- |
| `docs/insight-state.md` | Kartu status ≤40 baris: layanan · metrik · keputusan · terbuka · invarian · perintah |
| `scripts/insight_status.py` | Sumber angka: `--json`, `--emit-block`, `--check` |
| `storage/reports/insight-riwayat.md` | Arsip putaran 1–4 dst. (append-only) |
| `storage/reports/rubrik-urutan-arketipe.md` | Usulan rubrik urutan per arketipe (menunggu persetujuan) |
| `docs/rencana-sesi-insight.md` | Rencana fase 0–5 |

## 2. Ritual sesi

- **Mulai:** baca `docs/insight-state.md` → jalankan `insight_status.py --check`.
  Gagal = data berubah; jalankan `--json`/`--emit-block`, perbarui kartu, ulangi check.
- **Akhir:** tambahkan putaran ke `storage/reports/insight-riwayat.md`,
  perbarui Keputusan/Terbuka di kartu, jalankan `--check` sampai exit 0.

## 3. Infrastruktur (ringkas)

| Komponen | Nilai |
| :-- | :-- |
| App internal | `evaluasi-uu23-internal.service`, `127.0.0.1:8085` |
| App publik | `evaluasi-uu23-public.service`, `127.0.0.1:8086`, `UU23_SERVE_MODE=public` |
| Access API | `evaluasi-uu23-access.service`, `127.0.0.1:8106` (OTP/handoff/sesi) |
| Tunnel | `evaluasi-uu23-tunnel.service` → `https://uu23.supd2.net` → `127.0.0.1:8086` |
| Whitelist | `config/legal_bot_whitelist.json` memuat `+6285717223889` |
| Interpreter | `/home/aseps/MCP/.venv/bin/python`; dilarang `sudo` di workspace |

Prosedur deploy/verifikasi lengkap (restart, curl, ekspektasi status) ada di
`storage/reports/insight-riwayat.md` bagian "Verifikasi layanan".

## 4. Batas yang dijaga

- `/insight` **wajib** di balik `_akses_gate`; jangan menambah rute di luar `/insight`/`/api/insight`.
- POST memakai CSRF HMAC dari `ACCESS_SHARED_SECRET`; jangan matikan secret di publik.
- Aset hanya melayani slug tugas dan nama `pNNN.png`; jangan buka path arbitrer.
- Jawaban manusia append-only di `storage/insights/answers.jsonl`; jangan diedit manual.
- Panel tidak mengubah data ekstraksi/kartu L3/engine.
- `workspace/` di luar git: andalkan skrip + `--check`, bukan riwayat VCS.

## 5. Konteks paparan (jangan disalin ulang)

- Sumber tugas: `workspace/paparan-uu23-2026/storage/` (`geometry/`, `layout/`, `semantic/`,
  `semantic-layout-sample/`, `diff/<slug>/pNNN.png`).
- Keputusan L3 (`normalized` default, `structured` opt-in, seed memakai arketipe layout) ada di
  `workspace/paparan-uu23-2026/AGENTS.md` item 12–20.
