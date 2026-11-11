# Rencana Sesi Baru — Panel Insight dengan Konteks Segar

> Tujuan: sesi baru bisa memahami status panel dalam **≤3 langkah** (2 berkas + 1 perintah),
> tanpa membaca riwayat panjang dan tanpa angka yang bisa basi.

## 1. Masalah yang diselesaikan

- `docs/sesi-lanjutan-insight.md` sudah 231 baris dan bertambah setiap putaran penilaian.
- Angka metrik (6/10, 3:1:1, `either`) ditulis manual di prosa → mudah basi.
- Riwayat putaran (1–4) bercampur dengan keputusan aktif dan langkah berikutnya.
- Akibatnya konteks sesi baru berat dan rawan salah kutip.

## 2. Prinsip

1. **Angka dari data, bukan prosa.** Metrik dihitung ulang dari `storage/insights/answers.jsonl`.
2. **Prosa hanya untuk keputusan dan alasan.** Yang tidak bisa dihitung, ditulis singkat.
3. **Riwayat adalah data** → arsip append-only, bukan dokumen kerja.
4. **Satu titik masuk**: `docs/insight-state.md` (maks 40 baris).
5. **Sesi baru = 2 berkas + 1 perintah.** Tidak lebih.
6. Tidak ada perubahan pada engine, ekstraksi, kartu L3, atau jawaban manusia.

## 3. Struktur target

| Berkas | Isi | Otoritas |
| :-- | :-- | :-- |
| `docs/insight-state.md` | Kartu status ≤40 baris: layanan, metrik, keputusan, terbuka, invarian, perintah | Manual; angkanya diverifikasi skrip |
| `scripts/insight_status.py` | Hitung metrik dari `answers.jsonl` + tugas panel; `--json`, `--check` | **Otomatis** (sumber kebenaran angka) |
| `storage/reports/insight-riwayat.md` | Arsip putaran 1–4 dst. (append-only) | Historis |
| `storage/reports/rubrik-urutan-arketipe.md` | Catatan keputusan rubrik: mode `relation`, `timeline`, aturan per arketipe | Keputusan |
| `docs/sesi-lanjutan-insight.md` | Dipangkas ≤60 baris: pointer ke tiga berkas di atas + prompt awal sesi | Navigasi |

## 4. Fase

### Fase 0 — Bekukan riwayat
- Pindahkan seluruh blok “putaran 1–4” dari `docs/sesi-lanjutan-insight.md`
  ke `storage/reports/insight-riwayat.md` (append-only, beri header tanggal).
- Pangkas `docs/sesi-lanjutan-insight.md` menjadi ≤60 baris: status ringkas + pointer.
- **Verifikasi:** `wc -l docs/sesi-lanjutan-insight.md` ≤ 60; arsip memuat semua putaran;
  tidak ada angka metrik di dokumen kerja selain di state card.

### Fase 1 — Skrip status (sumber angka)
- `scripts/insight_status.py`:
  - membaca `answers.jsonl` (jawaban terakhir per `(user, task_type, task_id)`),
  - memakai `serve/insight.py` untuk `reading_tasks()`, `card_tasks()`, `quote_example()`,
    `_expected_mode()`,
  - keluaran: `urutan.cocok/total` + rincian per arketipe, `kartu.votes`, `alasan`,
    `kutipan.choice`, `provenance.assisted/total`, `catatan_mentok_limit`,
  - `--json` (untuk mesin), `--check` (exit ≠0 bila state card menyimpang).
- **Verifikasi:** keluaran `--json` cocok dengan ekspor terakhir
  (6/10, 3 lama : 1 baru : 1 ragu, `either`, 16/16 provenance).

### Fase 2 — Kartu status + gerbang
- Tulis `docs/insight-state.md` (≤40 baris) dengan 6 bagian: Layanan · Metrik · Keputusan ·
  Terbuka · Invarian · Perintah.
- Kalimat metrik di kartu **wajib** disalin dari keluaran skrip, bukan diketik ulang.
- **Verifikasi:** `python scripts/insight_status.py --check` exit 0; baris ≤40.

### Fase 3 — Rubrik urutan per arketipe
- `storage/reports/rubrik-urutan-arketipe.md` berisi:
  - temuan: 4 ketidakcocokan = 3 `RELATION_CARDS` + 1 `TIMELINE`; `SIDEBAR_LIST` 4/4,
    `LIST_BULLETS` 1/1, `CHART_ANNOTATED` 1/1;
  - definisi mode: `row`, `column`, **`relation` (baru)**, `other`, `unsure`;
  - aturan per arketipe: `RELATION_CARDS` → `relation`; `TIMELINE` → kolom turun +
    anotasi samping; `SIDEBAR_LIST` → `column`; `list`/`chart` → `linear`;
  - prosedur skor ulang setelah rubrik berubah (jawaban lama **tidak** diubah;
    tandai `task_version` baru);
  - kriteria penerimaan sebelum menyentuh engine.
- **Verifikasi:** dokumen memuat tabel arketipe→mode dan prosedur skor ulang; tanpa
  perubahan kode engine.

### Fase 4 — Ritual sesi (mekanisme “selalu segar”)
- **Mulai sesi:** baca `docs/insight-state.md` → jalankan `insight_status.py --check`
  → bila gagal, jalankan `--json` dan perbarui kartu.
- **Akhiri sesi:** tambahkan putaran baru ke `storage/reports/insight-riwayat.md`,
  perbarui bagian Keputusan/Terbuka di kartu, jalankan `--check`.
- Opsional: satu entri LTM penunjuk (`agent_remember`, namespace `shared_legal`,
  importance 0.6) berisi “status Panel Insight → baca docs/insight-state.md”.
- **Verifikasi:** sesi baru dapat menyatakan status panel dalam ≤3 tool call.

### Fase 5 — Opsional, butuh izin terpisah
- Implementasi mode `relation` di engine layout. **Di luar cakupan rencana ini**;
  hanya diusulkan setelah rubrik disetujui.

## 5. Kriteria “context segar” tercapai

- `docs/insight-state.md` ≤40 baris dan tidak memuat angka yang tak dapat direproduksi skrip.
- `insight_status.py --check` exit 0 pada keadaan bersih.
- Riwayat tidak lagi berada di dokumen kerja.
- Sesi baru: 2 berkas + 1 perintah, tanpa perlu membaca 231 baris.

## 6. Batasan

- `workspace/` di-ignore git → tidak ada jaring VCS. Karena itu: state card diedit di
  tempat (kecil), riwayat append-only, dan angka selalu bisa direproduksi.
- Dilarang menyunting `storage/insights/answers.jsonl` secara manual.
- Panel tetap tanpa kontrol edit data; hanya penilaian manusia.
