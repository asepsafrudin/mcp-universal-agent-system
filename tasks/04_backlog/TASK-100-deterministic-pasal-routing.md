# TASK-100: Routing Deterministik untuk Query Pasal/Struktural

**Dibuat:** 2026-07-17  
**Status:** BACKLOG  
**Priority:** HIGH  
**Assignee:** TBD

---

## Deskripsi

Query legal berbentuk eksak ("Pasal 12 ART GHS", "isi UU 23/2014 pasal 65 ayat 2") **tidak butuh vector search** — lookup deterministik jauh lebih cepat, akurat, dan murah. Sistem sudah membuktikan pola ini: UU 23/2014 punya `StaticDataCache` Redis + tabel relasional. Tetapi:

- Migrasi `002_ghs_ad_art_schema.sql` membuat tabel `ghs_ad_art` (category, bab_num, bab_title, pasal_num, pasal_title, content) yang **belum pernah dipakai** oleh `search_ghs_rules` — semua query GHS dipaksa lewat vector.
- Tidak ada router yang membedakan query eksak vs semantik.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] Router pola (regex) untuk ekstraksi referensi: `pasal\s+(\d+)`, `ayat\s*\((\d+)\)`, `bab\s+([IVX]+)`, `uu\s*(no\.?\s*)?(\d+)\s*(tahun)?\s*(\d{4})` — di tahap paling awal pipeline retrieval (stage-0 di modul TASK-099).
- [ ] Query eksak GHS dijawab dari tabel `ghs_ad_art` (SQL), bukan vector; hasil memuat sitasi AD/ART + bab + pasal.
- [ ] Query eksak UU dijawab dari static cache/SQL UU23 (pola yang sudah ada), vector hanya sebagai fallback saat lookup eksak miss.
- [ ] Pipeline ingestion untuk mengisi `ghs_ad_art` dari dokumen AD/ART (ekstensi `sync_ghs_doc.py` — parser LLM sudah ada untuk struktur GHS lain).
- [ ] Test: "Pasal 5 AD GHS tentang apa?" → jawaban dari SQL (bukan vector); "apa sanksi kalau tidak ronda?" → jatuh ke jalur semantik.

## Subtasks

- [ ] 100-A: Regex reference extractor + router stage-0
- [ ] 100-B: Ingestion AD/ART → `ghs_ad_art`
- [ ] 100-C: Integrasi UU23 static lookup ke router
- [ ] 100-D: Test routing eksak vs semantik

## Dependensi

- Depends on: TASK-099 (router menjadi stage-0 modul terpadu)
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Parser AD/ART salah memetakan bab/pasal | Verifikasi sampling manual minimal 10 pasal; simpan raw text per pasal untuk audit |
| Regex terlalu agresif menangkap query semantik | Router hanya aktif jika pola pasal/ayat/bab eksplisit; default ke jalur semantik |

## Catatan

Ini replikasi pola dual-track yang sudah terbukti di UU 23/2014: struktural → SQL/Redis, semantik → vector. Untuk korpus perundang-undangan yang lebih luas (monitoring NSPK), pola ini akan jadi tulang punggung presisi sitasi.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-17 | BACKLOG | kimi-audit | Task dibuat dari hasil audit eksternal |