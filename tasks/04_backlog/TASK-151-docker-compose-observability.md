# TASK-151: docker-compose Observability (Healthcheck, Metrics, Log Aggregation)

**Dibuat:** 2026-09-29  
**Status:** BACKLOG  
**Priority:** MEDIUM  
**Assignee:** TBD  
**Parent Epic:** [TASK-142](./TASK-142-audit-kimi-action-plan.md)

---

## Deskripsi

**Finding #9 (MEDIUM):** `docker-compose.yml` saat ini tidak memiliki:
1. **Healthcheck** untuk setiap service — orchestrator tidak tahu mana container yang healthy
2. **Metrics export** (Prometheus) — tidak ada observability untuk request rate, latency, errors
3. **Log aggregation** (Fluentd/Loki) — logs tersebar per container
4. **Restart policy** yang konsisten — beberapa pakai `unless-stopped`, sebagian tidak

## Dampak

- ⚠️ Container crash tidak auto-detected → silent downtime
- ⚠️ No performance bottleneck visibility
- ⚠️ Log debugging susah (harus `docker logs` per container)
- ⚠️ Production deployment tanpa monitoring = blind operation

## Acceptance Criteria

- [ ] **WAJIB** tambah `healthcheck:` untuk setiap service di `docker-compose.yml`
- [ ] **WAJIB** tambah `restart: unless-stopped` konsisten untuk semua services
- [ ] **WAJIB** tambah `prometheus` service + scrape config untuk metrics
- [ ] **WAJIB** tambah `loki` + `promtail` (atau alternatif) untuk log aggregation
- [ ] **WAJIB** tambah `grafana` dengan dashboard pre-configured
- [ ] Healthcheck endpoints: setiap server expose `/health` atau `/healthz`
- [ ] Update `README.md` dengan observability stack documentation
- [ ] Push commit: `ops: add docker-compose observability stack (TASK-151)`

## Subtasks

- [ ] **151-A:** Audit existing `docker-compose.yml` services
- [ ] **151-B:** Tambah `/health` endpoint di setiap server
- [ ] **151-C:** Update `docker-compose.yml` dengan healthcheck
- [ ] **151-D:** Add `prometheus` service + config
- [ ] **151-E:** Add `loki` + `promtail` services
- [ ] **151-F:** Add `grafana` service + dashboard provisioning
- [ ] **151-G:** Dokumentasi di `docs/03-ops/observability.md`
- [ ] **151-H:** Update `README.md` quickstart

## Template Healthcheck

```yaml
services:
  core:
    build: ./servers/core
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
    restart: unless-stopped
    
  observability:
    image: grafana/grafana:latest
    ports:
      - "3000:3000"
    volumes:
      - ./config/grafana/provisioning:/etc/grafana/provisioning
    depends_on:
      - prometheus
      - loki
```

## Dependensi

- **Depends on:** TASK-150 (rate limit metrics akan di-export)
- **Optional:** TASK-152 (production secrets untuk observability stack)
- **Bisa partial:** Healthcheck saja tanpa observability stack = quick win

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Observability stack berat (RAM usage naik) | Default disabled untuk dev, enabled untuk prod via profile |
| Healthcheck false positive (service slow start) | `start_period` 40s untuk give time |
| Prometheus storage habis | Retention config (15 hari default) |
| Complexity naik | Dokumentasi lengkap + quickstart script |

## Catatan untuk Agent

- File target: `docker-compose.yml`, `config/prometheus/`, `config/grafana/`, `config/loki/`
- Profile pattern: `docker-compose --profile observability up` untuk opt-in
- **HATI-HATI:** Jangan expose Prometheus/Grafana port ke public tanpa auth
- Untuk development: docker-compose minimal (no observability), untuk production: full stack

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-29 | BACKLOG | Cline IDE | Task dibuat dari audit Top 10 finding #9 |
