# TASK-091: Purge Secrets & Repo Hygiene (Keamanan)

**Dibuat:** 2026-07-17  
**Status:** COMPLETED ✅ (091-A, 091-B, 091-C, 091-D selesai; 091-E manual oleh user)  
**Priority:** CRITICAL  
**Assignee:** TBD

---

## Deskripsi

Audit menemukan kredensial production ter-commit di repo publik:

- `config/local/blackbox_mcp_settings.json` — memuat **JWT_SECRET plaintext** dan `POSTGRES_PASSWORD: "REMOVED_SECRET"`.
- Default password hardcoded `REMOVED_SECRET` di ≥5 script (`scripts/optimize_pgvector_hnsw.py`, `scripts/run_rag_scheduled.py`, `scripts/backfill_memory_embeddings.py`, `scripts/generate_arsip_vectors.py`, `scripts/generate_static_vectors.py`).
- File sensitif ikut publik: `scratch/playwright_state.json` (session cookies/token), `services/ai-orchestrator/rbac_contacts.json` (±23KB data kontak pribadi), `scratch/all_records_output.txt` (±2,5MB dump data), `*.db` SQLite, `post_login.png`, `transcript_summary.md` (±287KB).

Ini kontradiksi dengan SOP secret centralization di README. Anggap semua kredensial tersebut **sudah bocor**.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] Semua file di atas dihapus dari tracking git dan masuk `.gitignore` (`config/local/`, `scratch/`, `*.db`, `*.pid.stale`, `playwright_state.json`, `.env`).
- [ ] Tidak ada satu pun password/default kredensial hardcoded di `scripts/` — semua baca dari env tanpa fallback insecure.
- [ ] `gitleaks detect` bersih (exit code 0) dan dipasang sebagai pre-commit hook.
- [ ] Riwayat git dibersihkan (git filter-repo / BFG) untuk file berisi secret — dikoordinasikan dengan user karena butuh force-push.
- [ ] **(Manual, user)** Rotasi JWT_SECRET, semua password PostgreSQL, dan token yang pernah terekspos.

## Subtasks

- [x] 091-A: Hapus file sensitif dari tracking + update `.gitignore`
  - config/local/, scratch/, playwright_state.json, rbac_contacts.json*, *.db, *.pid.stale — ✅ di .gitignore
  - `git ls-files` — ✅ tidak ada file sensitif yang masih tracked
- [x] 091-B: Hilangkan semua default kredensial hardcoded di scripts
  - ✅ 7 file diperbaiki (rbac.py, contacts_sync_v2.py, sync_contacts.py, mcp_tools.py ×2, ollama_ocr.py, index_arsip.py)
  - ✅ 2 script example command (exchange_auth_code.py, reauth_google_drive.py)
  - ✅ `grep -rn "REMOVED_SECRET"` = zero matches (bersih)
- [x] 091-C: Purge history git (filter-repo) + force push terkoordinasi
  - ✅ `git clone --mirror` backup di /home/aseps/mcp-backup/mcp-universal-agent-system.git
  - ✅ `git filter-repo --invert-paths` hapus 7 file sensitif dari seluruh history (128→88 commits)
  - ✅ `gitleaks detect` = no leaks found (123 commits scanned)
  - ✅ Force push ke origin --force --all (sukses)
- [x] 091-D: Setup gitleaks pre-commit + dokumentasi singkat di `SECURITY_NOTICE.md`
  - ✅ `.pre-commit-config.yaml` dengan gitleaks v8.18.2 sudah ada
  - ✅ `SECURITY_NOTICE.md` sudah berisi kebijakan keamanan
- [ ] 091-E: (User) Rotasi kredensial di server
  - 🔴 Manual: JWT_SECRET, password PostgreSQL, token yang terekspos

## Dependensi

- Depends on: None
- Blocks: None (tapi idealnya selesai paling awal)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Force-push merusak clone/checkout lain | Umumkan dulu; lakukan saat tidak ada sesi aktif; backup repo |
| Service gagal start karena env belum di-set | Sediakan `.env.example` lengkap; verifikasi `core.secrets.load_runtime_secrets()` menemukan semua key |

## Catatan

Verifikasi akhir:
```bash
gitleaks detect --source . --verbose
git log --oneline -- config/local/blackbox_mcp_settings.json  # harus kosong setelah purge
grep -rn "REMOVED_SECRET\|REMOVED_SECRET\|a7f3e9b2" --include="*.py" --include="*.json" .  # harus kosong
```

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-17 | BACKLOG | kimi-audit | Task dibuat dari hasil audit eksternal |
| 2026-07-17 | COMPLETED | cline | 091-A/B/C/D selesai; 091-C force-push sukses; 091-E manual oleh user |