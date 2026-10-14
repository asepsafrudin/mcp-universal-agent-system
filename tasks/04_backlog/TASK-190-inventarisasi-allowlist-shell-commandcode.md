# TASK-190: Inventarisasi allow-list `Shell(...)` `.commandcode/settings.json` (read-only, tanpa ubah izin)

**Dibuat:** 2026-10-14
**Status:** BACKLOG
**Priority:** LOW
**Assignee:** TBD

---

## Deskripsi

`.commandcode/settings.json → permissions.allow` berisi **218** entri `Shell(` (222 bila dihitung se-berkas: +1 di `ask`, +3 di `deny`) dengan ukuran file ±139 KB, mencakup skrip inline besar (heredoc `git commit -F`, probe `python - <<PY`, sourcing `config/env/*`). Entri-entri ini adalah jejak audit persetujuan ad-hoc yang dulu disetujui user — berfungsi, tetapi sulit direview manusia, dan `settings.json` saat ini modified/uncommitted (tumbuh lagi di sesi terakhir). Terverifikasi 2026-10-14 via `grep -c 'Shell('` se-berkas (=222; `permissions.allow` sendiri = 218) dan `git status --porcelain` (`M .commandcode/settings.json`).

**Scope C (diputuskan 2026-10-14): inventarisasi read-only saja.** Task ini TIDAK mengubah `settings.json`, `deny`, hooks, atau semantik izin apa pun. Outputnya adalah peta kandidat konsolidasi sebagai bahan keputusan masa depan (Opsi A: biarkan / Opsi B: ekstrak ke `scripts/` + pola generik). Keputusan B adalah keputusan keamanan sadar (pola generik = cakupan lebih luas dari skrip literal, prinsip least-privilege) dan TIDAK termasuk scope ini.

Konteks trade-off: klaim "bottleneck matching 221 pola per tool-call" sudah dikoreksi (mikrodetik, bukan bottleneck); kos sebenarnya adalah auditability manusia. Preferensi repo (taste) melarang menyentuh allow-list tak terkait dan menolak bypass guardrail demi workaround — scope C mematuhi keduanya.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris (mis. `settings.json` ±139 KB).
- [ ] Skrip analisis read-only (di `scripts/`, penamaan versi bila memodifikasi script existing per Rule #4) menghasilkan inventaris: total entri, distribusi panjang, duplikat/near-duplikat, entri yang merujuk file `scripts/` yang sudah ada, entri yang memuat pola sensitif (`$TOK`, `config/env`, heredoc).
- [ ] Laporan markdown di `tasks/05_status_reports/TASK-190-status.md` berisi tabel kandidat konsolidasi + rekomendasi per kandidat (gabung / ekstrak / biarkan), **tanpa satu pun perubahan pada `settings.json`**.
- [ ] Keputusan tindak lanjut (Opsi A / B / C-lanjutan) tercatat eksplisit oleh pemilik repo di laporan.
- [ ] `git status --porcelain -- .commandcode/` menunjukkan TIDAK ada modifikasi baru akibat task ini (baseline `M settings.json` + `M taste/taste/taste.md` yang pra-eksisting boleh tetap, tetapi tidak bertambah).
- [ ] `__pycache__/` dan `taste/` TIDAK disentuh (sudah terverifikasi: pyc untracked+ignored, taste/ mekanisme resmi).

## Subtasks

- [ ] 190-A: Baseline — simpan `git diff -- .commandcode/settings.json` pra-analisis (file sedang modified) agar hasil analisis terpetakan ke baseline yang jelas.
- [ ] 190-B: Tulis skrip inventarisasi read-only (parse JSON, statistik entri `Shell(`, deteksi duplikat/near-duplikat via normalisasi whitespace, flag pola sensitif). Skrip hanya membaca; dilarang menulis ke `.commandcode/`.
- [ ] 190-C: Jalankan skrip, susun tabel kandidat + rekomendasi per kandidat di status report.
- [ ] 190-D: Minta keputusan eksplisit pemilik repo (Opsi A/B/C) dan catat di laporan. STOP — jangan lanjut ke restrukturisasi izin tanpa task lanjutan + go-ahead terpisah.

## Dependensi

- Depends on: None (read-only; dapat paralel dengan TASK-189)
- Blocks: Task lanjutan restrukturisasi izin (Opsi B, bila diputuskan — di luar scope ini)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Analisis berjalan di atas file yang sedang modified sehingga hasil tidak reproducible | Subtask 190-A: simpan baseline diff dulu; catat hash/commit baseline di laporan |
| Godaan "sekalian rapikan" (scope creep ke Opsi B) | Acceptance criteria eksplisit melarang perubahan `settings.json`; guardrail taste dikutip di deskripsi; restrukturisasi butuh task + go-ahead terpisah |
| Skrip analisis menyentuh pola sensitif (token, env) dan membocorkannya ke laporan | Laporan hanya mencatat **nama pola/kunci**, bukan nilainya (aturan kredensial §6 `.clinerules`); flag sensitif tanpa mengutip isi |
| Menimpa script existing di `scripts/` | Rule #4: gunakan penamaan versi (`_v2`, `_v3`), jangan timpa; arsip via `consolidate_scripts.py` bila perlu |

## Catatan

- Estimasi: 2–4 jam bertahap (analisis + laporan). Read-only = risiko near-zero.
- Referensi trade-off: diskusi audit agentic `.commandcode` 2026-10-14 (Opsi A/B/C). Rekomendasi default: Opsi C (inventaris saja).
- `tasks/tasks_manifest.json` bersifat read-only bagi agent ini (ranah Supervisor Agent) — pendaftaran manifest diserahkan ke supervisor.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-14 | BACKLOG | cline-ide | Task dibuat dari audit agentic `.commandcode` (temuan valid #1: allow-list bloat), scope C read-only |
