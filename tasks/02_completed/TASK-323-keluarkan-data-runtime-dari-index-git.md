# TASK-323: Keluarkan Data Runtime dari Index Git (A3)

**Dibuat:** 2026-11-26
**Status:** COMPLETED 2026-11-26 — lima berkas keluar dari index, berkas kerja utuh, gate lulus
**Priority:** HIGH
**Assignee:** Cline
**Terkait:** TASK-317 (Fase 4), `docs/02-architecture/25-kepemilikan-dan-siklus-hidup-data.md` §8

---

## 1. Masalah

Lima berkas data runtime berada di index git, bertentangan dengan storage isolation
("Code is Code, Data is Storage") dan membuat setiap snapshot biner masuk riwayat:

`data/memory.sqlite`, `data/knowledge.sqlite`, `data/skills.sqlite`,
`data/decision/decision_router.joblib`, `data/decision/decision_router.meta.json`.

## 2. Tindakan

- [x] Titik balik tersedia: snapshot SQLite harian + dump PostgreSQL (lihat dokumen 25 §7).
- [x] `git rm --cached` kelima berkas (berkas kerja **tidak** dihapus).
- [x] Pola `.gitignore`: `/data/*.sqlite`, `/data/decision/` (plus `*.sqlite-wal`, `*.sqlite-shm`).
- [x] Bootstrap tes: `servers/decision/tests/test_decision_ml.py` memakai fixture `autouse`
      `trainer.ensure_model()` agar clone baru membangun artefak turunan secara otomatis.
- [x] Verifikasi simulasi clone baru: artefak dipindahkan keluar → **30 tes decision lulus**, artefak dibangun ulang (476 KB).
- [x] Commit atomik `75f03b5 chore(data): keluarkan data runtime dari index git dan bootstrap artefak decision`.

## 3. Bukti

| Perintah | Hasil |
|---|---|
| `git ls-files data/` | `0` |
| `git check-ignore -v data/memory.sqlite` | `.gitignore:194:/data/*.sqlite` |
| `git check-ignore -v data/decision/decision_router.joblib` | `.gitignore:195:/data/decision/` |
| `make gate` | exit 0 |
| `python scripts/ops/audit_data_ownership.py` | **4 ERROR** (turun dari 8); `TRACKED_IN_GIT` = 0 |

## 4. Rollback

```bash
git revert 75f03b5
git add -f data/memory.sqlite   # bila ingin mengembalikan berkas tertentu
```

## 5. Catatan

- `data/skills.sqlite` masih menjadi path default kode `servers/skills/tools/database.py`
  (error `DEFAULT_PATH_OUTSIDE_STORAGE` tetap terbuka, di luar cakupan A3).
- Artefak decision tetap di `data/decision/` sampai ada keputusan pemindahan ke `storage/models/`.
