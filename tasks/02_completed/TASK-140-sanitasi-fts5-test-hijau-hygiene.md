# TASK-140: Sanitasi FTS5, Pemulihan `make test`, dan Hygiene Repo Publik

**Dibuat:** 2026-09-28
**Status:** COMPLETED ✅
**Priority:** HIGH
**Assignee:** Cline IDE Agent

---

## Deskripsi

Empat kelompok masalah pada repo publik lineage yang menghambat verifikasi mandiri dan menimbulkan risiko operasional:

**A. Pencarian dapat crash.** Ketiga engine mengirim query pengguna mentah ke `MATCH` FTS5 bertokenizer `trigram` tanpa sanitasi. PoC:

| Query | Hasil |
|---|---|
| `search OR` | `sqlite3.OperationalError: fts5: syntax error` |
| `unbalanced "quote` | `OperationalError: unterminated string` |
| `C++` | `OperationalError: fts5: syntax error near "+"` |
| `(test` | `OperationalError: fts5: syntax error` |

Karena leg FTS5 selalu dijalankan ketika hasil vektor kurang dari `limit`, query wajar seperti `C++` atau `what is (x)` dapat menggagalkan `memory_recall`, `knowledge_search`, dan `skill_recall`. Lokasi: `servers/memory/engine.py:296`, `servers/knowledge/engine.py:283`, `servers/skills/engine.py:307`.

**B. `make test` gagal.** `tests/vision_token_test.py` adalah skrip probe kredensial yang dieksekusi saat collection → `FileNotFoundError` dan `Interrupted: 1 error during collection`. Akibatnya klaim "59 passed" pada `TASKS.md`/`ROADMAP.md` tidak dapat diverifikasi; dengan dua berkas nyasar di-`--ignore`, hasil sebenarnya 67 passed + 3 error (karena `asyncssh` tidak terpasang).

**C. Lint tidak bersih.** `ruff check` melaporkan 92 error (59 `E402`, 14 `F401`, 10 `invalid-syntax`, `F841`, `E722`, `F541`, `E741`) dan `ruff format --check` menyatakan 39 berkas perlu diformat.

**D. Hygiene.** `scripts/trace_problem_clients.py` ter-commit dengan `SyntaxError` (unterminated triple quote). CI `record_mikrotik_traffic.yml` tidak akan pernah mem-push hasil karena `logs/` masuk `.gitignore` dan tidak ada `permissions: contents: write`. Repo publik juga memuat peta infrastruktur internal (`idn23.tunnel.id`, port 3227/3228, IP Tailscale `100.78.237.113`).

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi berkas kode >100 baris.
- [ ] Query pencarian dengan operator FTS5 (`OR`, tanda kutip, `+`, tanda kurung) tidak lagi menimbulkan exception; hasil jatuh ke fallback `LIKE`.
- [ ] `pytest tests -q` hijau **tanpa flag `--ignore`** (skrip probe dipindahkan ke luar direktori `tests/`).
- [ ] `ruff check` dan `ruff format --check` bersih untuk `shared/ servers/ tests/ scripts/`.
- [ ] `scripts/trace_problem_clients.py` diperbaiki atau diarsipkan.
- [ ] Klaim di `TASKS.md`/`ROADMAP.md` disinkronkan dengan keadaan nyata (tidak ada centang `[x]` untuk hal yang masih stub).
- [ ] Tidak ada hostname/IP infrastruktur internal di repo publik.
- [ ] Workflow rekaman traffic menyimpan artefak ke direktori yang tidak di-ignore **atau** memakai `git add -f` dengan `permissions: contents: write`.
- [ ] Hasil verifikasi dilaporkan di `tasks/05_status_reports/TASK-140-status.md`.

## Subtasks

- [ ] 140-A: Buat helper sanitasi FTS (`_fts_safe_query`) dan pakai di ketiga engine; tambahkan test untuk 4 query pemicu.
- [ ] 140-B: Pindahkan `tests/vision_token_test.py` dan `tests/vision_test_run.py` ke `scripts/` (atau ubah nama sehingga tidak dikoleksi pytest); tambahkan `asyncssh` ke environment uji.
- [ ] 140-C: Jalankan `ruff check --fix` + `ruff format`, lalu tangani sisa error manual (terutama `E402` dan `invalid-syntax`).
- [ ] 140-D: Perbaiki/arsipkan `scripts/trace_problem_clients.py` dan bersihkan `scripts/get_live_job_logs_*.py` dari placeholder token yang mendorong hardcode.
- [ ] 140-E: Hapus hostname/IP internal dari skrip dan workflow (ambil dari `secrets`/`vars`), perbaiki `permissions` dan target artefak CI.
- [ ] 140-F: Sinkronkan `TASKS.md`/`ROADMAP.md` dengan realita (tandai Task 08/09/10 sebagai sebagian/stub).

## Dependensi

- Depends on: None (dapat dikerjakan paralel dengan TASK-136..139)
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| `ruff format` mengubah 39 berkas sekaligus dan menyulitkan review | Pisahkan commit format dari commit logika; jalankan test setelah setiap tahap |
| Sanitasi FTS menurunkan recall | Pertahankan query asli untuk leg vektor; sanitasi hanya untuk leg FTS5 |
| Perbaikan workflow CI mengubah perilaku otomasi yang sedang dipakai | Uji dengan `workflow_dispatch` sebelum mengandalkan jadwal |

## Catatan

Untuk sanitasi FTS5, pola aman minimum adalah membungkus setiap token dalam tanda kutip ganda dan meng-escape kutip ganda internal, lalu membungkus bagian `MATCH` dengan `try/except sqlite3.OperationalError` sebagai jaring pengaman kedua.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-28 | BACKLOG | Cline IDE Agent | Task dibuat dari review lineage (TASK-135) |
