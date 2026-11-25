# TASK-319: Guard Namespace `default` pada Skills Server

**Dibuat:** 2026-11-26
**Status:** WAITING_APPROVAL — menyentuh `servers/skills/**` (perubahan lokal tak terkait sesi Fase 4)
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
