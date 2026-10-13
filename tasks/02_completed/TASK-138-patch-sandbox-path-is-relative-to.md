# TASK-138: Patch Sandbox Path (`is_relative_to`) di Hub & Repo Publik Lineage

**Dibuat:** 2026-09-28
**Status:** COMPLETED ✅
**Priority:** HIGH
**Assignee:** Cline IDE Agent

---

## Deskripsi

Validasi sandbox path memakai pembandingan string `str(resolved).startswith(str(allowed))`, sehingga direktori bersebelahan yang berbagi awalan nama ikut dianggap berada di dalam area yang diizinkan. PoC: dengan `ALLOWED_DIRECTORIES=["/tmp/rev_sandbox/allowed"]`, path `/tmp/rev_sandbox/allowed-evil/secret.txt` **diterima** dan isinya terbaca.

Cacat ini ada di dua tempat dan berlaku untuk **dua repo** karena berkasnya masih byte-identical:

| Berkas | Baris | Pengaruh |
|---|---|---|
| `services/modular-mcp/shared/security.py` | 30 | `SafePath` dipakai seluruh operasi filesystem core |
| `services/modular-mcp/servers/core/shell.py` | 80 | Validasi `cwd` eksekusi shell |
| `shared/security.py` dan `servers/core/shell.py` di repo publik | sama | idem |

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi berkas kode >100 baris.
- [ ] `SafePath` menolak path yang hanya mirip awalan (mis. `allowed-evil`) pada kedua repo.
- [ ] `SafePath` tetap menerima direktori itu sendiri dan seluruh turunannya (`is_relative_to` termasuk kasus `==`).
- [ ] Validasi `cwd` pada `shell.py` memakai aturan yang sama.
- [ ] Test regresi ditambahkan dan **gagal sebelum patch, lulus sesudah patch** (`tests/shared/test_security.py` di kedua repo).
- [ ] Perilaku symlink/traversal tetap ditolak (tidak ada regresi keamanan).
- [ ] Hasil verifikasi dilaporkan di `tasks/05_status_reports/TASK-138-status.md`.

## Subtasks

- [ ] 138-A: Tambahkan test regresi `allowed` vs `allowed-evil` (dan varian `allowed-backup`) pada `tests/shared/test_security.py` — konfirmasi **gagal** pada kode saat ini.
- [ ] 138-B: Patch `shared/security.py`: ganti `startswith` menjadi `resolved == a or resolved.is_relative_to(a)`.
- [ ] 138-C: Patch `servers/core/shell.py` untuk validasi `cwd` dengan helper yang sama (`resolve_allowed_directories()`).
- [ ] 138-D: Jalankan test suite kedua repo (`pytest tests -q`) dan pastikan tidak ada regresi.
- [ ] 138-E: Sinkronkan patch ke repo publik (push) dan catat `Refs: TASK-138` pada pesan commit.

## Dependensi

- Depends on: None
- Blocks: TASK-139 (tool yang belum tersandbox sebaiknya memakai helper yang sudah benar)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| `is_relative_to` memerlukan Python 3.9+ | Proyek sudah mensyaratkan Python ≥3.12 (`pyproject.toml`), aman |
| Perubahan menyentuh berkas bersama dua repo sehingga bisa drift | Sinkronkan dalam satu sesi dan verifikasi dengan `md5sum` antar repo |
| Ada pemanggil yang mengandalkan perilaku lama | Perilaku lama adalah bug; cek pemanggil `SafePath` sebelum merge |

## Catatan

Helper yang disarankan agar konsisten di semua pemanggil:

```python
def _is_within(candidate: Path, allowed: list[Path]) -> bool:
    return any(candidate == root or candidate.is_relative_to(root) for root in allowed)
```

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-28 | BACKLOG | Cline IDE Agent | Task dibuat dari review lineage (TASK-135) |
