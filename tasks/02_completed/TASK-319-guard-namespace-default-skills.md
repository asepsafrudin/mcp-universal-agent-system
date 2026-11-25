# TASK-319: Guard Namespace `default` pada Skills Server

**Dibuat:** 2026-11-26
**Status:** COMPLETED 2026-11-26 — guard `default`/kosong di 6 operasi; audit mengenali namespace skill sebagai free-form
**Priority:** MEDIUM
**Assignee:** TBD
**Terkait:** TASK-317, `docs/02-architecture/25-kepemilikan-dan-siklus-hidup-data.md` §5

---

## 1. Masalah (bukti)

Memory SQLite menolak namespace terlarang lewat `_validate_namespace()`:

```python
if namespace.strip().lower() == "default":
    raise ValueError("namespace 'default' dilarang; gunakan namespace resmi")
```

Skills **tidak** memiliki guard setara: `register_skill(..., namespace="default")` diterima dan
tersimpan (`UNIQUE(namespace, name)` hanya mencegah duplikat, bukan nama terlarang).

Bukti tes: `servers/tests/test_namespace_isolation.py::test_skills_belum_menolak_namespace_default`
ditandai `xfail(strict=True)` — tes ini akan **gagal** ketika guard ditambahkan, sehingga wajib
diperbarui bersamaan dengan implementasi.

## 2. Hasil (26 November 2026)

- `_validate_namespace()` baru di `servers/skills/tools/database.py`, dipakai oleh
  `register_skill`, `recall_skills`, `list_skills`, `load_skill`, `update_skill`, `delete_skill`.
  `None` hanya diizinkan untuk baca "semua namespace"; `""`, spasi, dan `default` ditolak.
- `servers/tests/test_namespace_isolation.py`: tes `xfail` menjadi tes positif + 5 kasus baru
  (kosong; list/load/update/delete/recall dengan `default`). **14 passed.**
- Audit: field `namespace_free_form` pada registri storage; namespace skill (`development`,
  `network`, `workspace_agent_skills`) tidak lagi dilaporkan legacy, tetapi `default` tetap ERROR.
  **29 tes audit GREEN.**
- Efek samping positif: peringatan audit 16 → 8.

## 2. Langkah

1. Tulis tes RED: `register_skill(namespace="default")` harus `ValueError`, plus
   `list_skills(namespace="")`/`load_skill` menolak namespace kosong.
2. Tambahkan validator di `servers/skills/tools/database.py` (pola sama dengan memory).
3. Ubah tes xfail menjadi tes positif (hapus `xfail`).
4. Pastikan tidak ada pemanggil internal yang masih memakai `default`:
   `grep -rn 'namespace="default"\\|namespace=.\"default\"' servers/ scripts/ tests/`.

## 3. Kriteria Selesai

- [ ] `register_skill`/`update_skill`/`load_skill` menolak `default` dan string kosong.
- [ ] `servers/tests/test_namespace_isolation.py` lulus tanpa `xfail`.
- [ ] `make lint` dan `make test` lulus.
- [ ] Audit ulang tidak menambah temuan baru.

## 4. Catatan

Perubahan ini **tidak** boleh digabung dengan migrasi data; data lama pada namespace `default`
(7 baris, TASK-320) ditangani terpisah.
