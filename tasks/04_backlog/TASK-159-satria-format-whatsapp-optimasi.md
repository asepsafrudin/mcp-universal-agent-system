# TASK-159: Optimasi Format Pesan WhatsApp (Chunking, Plain-Text, Tone-Switching, Executive Brief)

**Dibuat:** 2026-10-05  
**Status:** BACKLOG  
**Priority:** MEDIUM (P2 — Roadmap Laporan SATRIA `a4e06315-798b-49`)  
**Assignee:** TBD  
**Sumber Insight:** `storage/reports/wa_reports/Laporan_SATRIA_1790860711224_a4e06315-798b-49.html` — Area 4 (Adaptasi Gaya Komunikasi) + tabel batasan kanal WhatsApp

---

## Deskripsi

Batasan kanal WhatsApp menurut laporan: pesan ±4.096 karakter, tanpa tabel kompleks, interaksi asinkron/pesan pendek, audiens mobile-first (pejabat & staf). Task ini membangun lapisan formatting terpusat: chunking cerdas, renderer plain-text (tabel ASCII/daftar), *progressive disclosure*, *tone-switching* (formal untuk pimpinan / teknis untuk staf), dan format **Executive Brief** mobile.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` / `symbol_search` sebelum membaca atau memodifikasi file >100 baris (termasuk `legal_madya_handler.py`, modul adaptive formatting eksisting).
- [ ] (Wajib) Menggunakan `MAFCodeAgent` / runner (Microsoft Agent Framework) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [ ] Satu modul formatting (mis. `integrations/whatsapp/message_formatter.py`) menjadi satu-satunya tempat pemotongan pesan: maksimal 4096 karakter/pesan, potongan pada batas paragraf/bukan di tengah kata, nomor bagian ("2/5").
- [ ] Renderer plain-text: tabel markdown → daftar berpoin rapi; aman dari karakter yang tidak didukung WA.
- [ ] Tone-switching berbasis peran penerima (pimpinan → formal ringkas; staf → teknis detail) — minimal berbasis role dari data staff/whitelist, dapat dikonfigurasi.
- [ ] Mode Executive Brief: ringkasan ≤10 bullet, tiap bullet ≤1 karakter baris, kesimpulan di baris pertama.
- [ ] Tidak ada footer ganda / filler (pertahankan test eksisting `test_satria_adaptive_formatting.py` tetap hijau).
- [ ] Tests: chunking boundary (tepat 4096, karakter multi-byte/emoji), tabel kompleks, tone mapping.

## Subtasks

- [ ] 159-A: Audit formatter eksisting (adaptive formatting + testnya) — identifikasi titik pemotongan pesan yang tersebar.
- [ ] 159-B: Konsolidasi ke modul `message_formatter.py` (chunker + plain-text renderer).
- [ ] 159-C: Tone-switching & role detection (integrasi data staff `legal_madya_handler._lookup_bangda_staff_data`).
- [ ] 159-D: Executive Brief template + instruksi prompt terkait.
- [ ] 159-E: Tests + verifikasi kirim pesan panjang nyata via WA.

## Dependensi

- Depends on: TASK-156 (preferensi format user dipakai formatter)
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Regresi pada perilaku formatting yang sudah diuji | Refactor bertahap, jalankan `tests/test_satria_adaptive_formatting.py` di tiap langkah |
| Pemotongan memutus konteks jawaban | Chunk pada struktur (paragraf/bagian) + selalu sertakan kalimat pembuka tiap chunk |

## Catatan

Pastikan emoji & karakter Indonesia (é, —) tidak terpotong di tengah byte UTF-8.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-05 | BACKLOG | cline-agent | Task dibuat dari analisis laporan SATRIA a4e06315-798b-49 |
