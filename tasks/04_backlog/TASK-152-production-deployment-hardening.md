# TASK-152: Production Deployment Hardening (Secrets Rotation Runbook + CI Secret Scanning)

**Dibuat:** 2026-09-29  
**Status:** BACKLOG  
**Priority:** LOW  
**Assignee:** TBD  
**Parent Epic:** [TASK-142](./TASK-142-audit-kimi-action-plan.md)

---

## Deskripsi

**Finding #10 (LOW):** Beberapa hardening items untuk production deployment masih missing:

1. **Secrets rotation runbook** — `.env.example` ada tapi tidak ada SOP rotasi berkala
2. **CI secret scanning** — `.gitleaks.toml` configured tapi tidak ada workflow aktif yang enforce
3. **Deployment automation** — tidak ada script/CI untuk deploy ke staging/prod
4. **Rollback procedure** — tidak ada dokumentasi rollback jika deployment gagal
5. **Disaster recovery** — backup strategy untuk data (memory DB, knowledge embeddings)

## Dampak

- ⚠️ Credentials compromise tanpa SOP rotasi → prolonged exposure
- ⚠️ Secret leak ke git history tanpa auto-detection
- ⚠️ Deployment failure tanpa rollback = extended downtime
- ⚠️ Data loss tanpa backup = unrecoverable

## Acceptance Criteria

- [ ] **WAJIB** tulis `docs/03-ops/secrets-rotation-runbook.md` (SOP rotasi credentials)
- [ ] **WAJIB** aktifkan gitleaks di CI (sudah ada `secret-scan.yml` tapi verify berjalan)
- [ ] **WAJIB** tambah `docs/03-ops/deployment-runbook.md` (deployment + rollback procedure)
- [ ] **WAJIB** tambah backup script: `scripts/backup_data.sh`
- [ ] Restore procedure: `docs/03-ops/disaster-recovery.md`
- [ ] Deployment verification checklist
- [ ] Update `README.md` link ke ops docs
- [ ] Push commit: `docs: add production deployment hardening docs (TASK-152)`

## Subtasks

- [ ] **152-A:** Write secrets rotation runbook
- [ ] **152-B:** Verify gitleaks CI workflow aktif
- [ ] **152-C:** Write deployment runbook (staging + prod)
- [ ] **152-D:** Write rollback procedure
- [ ] **152-E:** Write backup script (`scripts/backup_data.sh`)
- [ ] **152-F:** Write disaster recovery runbook
- [ ] **152-G:** Add deployment verification checklist
- [ ] **152-H:** Update README + cross-references

## Template Secrets Rotation Runbook

```markdown
# Secrets Rotation Runbook

## Cadence
- **API keys (LLM provider):** Setiap 90 hari
- **Database passwords:** Setiap 60 hari
- **Mikrotik router credentials:** Setiap 180 hari
- **Gmail/Telegram OAuth tokens:** Auto-refresh (verify mechanism)

## Prosedur Rotasi

### 1. Generate New Secret
```bash
# Contoh: Generate new Postgres password
NEW_PASS=$(openssl rand -base64 32)
echo "New password: <REDACTED>"
```

### 2. Update Secret Store
- Production: `config/env/.env.production`
- CI: GitHub Secrets (Settings → Secrets and variables → Actions)

### 3. Rolling Update
```bash
# Restart affected services
docker-compose restart postgres core bridge
```

### 4. Verify
- Health check: `curl http://localhost:8000/health`
- Connection test: `psql -h localhost -U mcp_user -d mcp_knowledge`
- Audit log: check `audit_log` table untuk unauthorized access

### 5. Revoke Old Secret
- Database: `ALTER USER mcp_user PASSWORD '<REDACTED>';`
- API provider: revoke old key di dashboard

## Rollback
If new secret fails, restore from backup:
```bash
cp config/env/.env.production.backup config/env/.env.production
docker-compose restart
```
```

## Dependensi

- **Depends on:** None
- **Blocks:** Production go-live
- **Quick wins:** Subtask 152-E (backup script) paling impactful

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Rotasi menyebabkan downtime jika salah eksekusi | Backup `.env.production` sebelum update |
| Backup script gagal diam-diam | Verify backup integrity (checksum + test restore di staging) |
| Disaster recovery tidak teruji | Schedule quarterly DR drill |
| CI secret scanning false positive | Whitelist legitimate test secrets di `.gitleaks.toml` |

## Catatan untuk Agent

- File target: `docs/03-ops/secrets-rotation-runbook.md`, `docs/03-ops/deployment-runbook.md`, `docs/03-ops/disaster-recovery.md`, `scripts/backup_data.sh`
- Backup include: SQLite databases (`storage/`), embeddings cache, knowledge indices
- **JANGAN** commit nilai kredensial aktual — selalu `<REDACTED>` placeholder
- Cross-reference: `docs/02-architecture/17-lineage-modular-mcp-vs-kimi.md` (jika ada)

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-29 | BACKLOG | Cline IDE | Task dibuat dari audit Top 10 finding #10 |
