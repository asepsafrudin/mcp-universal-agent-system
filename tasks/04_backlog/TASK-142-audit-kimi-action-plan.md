# TASK-142: Audit Action Plan — `multiple-mcp-server-by-kimi` (Top 10 Critical Findings)

**Dibuat:** 2026-09-29  
**Status:** BACKLOG  
**Priority:** CRITICAL  
**Assignee:** Cline IDE Agent (claimed)  
**Related Epic:** TASK-135 (Lineage Hardening — COMPLETED 2026-09-28)

---

## Deskripsi

Epic action plan untuk memperbaiki **10 temuan kritis** dari audit repositori `https://github.com/asepsafrudin/multiple-mcp-server-by-kimi` per 2026-09-29. Audit menunjukkan skor komposit **63/100 (C+)** dengan beberapa **silent failure patterns** dan **missing CI/CD** yang menghambat adopsi production.

Tujuan epic: naik ke **Level 3-4 (Defined)** dalam **~6 minggu kerja** melalui 3 sprint terstruktur.

**Parent report:** [`tasks/05_status_reports/AUDIT-REPORT-multiple-mcp-server-by-kimi-2026-09-29.md`](../../05_status_reports/AUDIT-REPORT-multiple-mcp-server-by-kimi-2026-09-29.md)

---

## Acceptance Criteria (Epic-Level)

- [ ] Semua Sprint 1 task (TASK-143, TASK-144, TASK-145) COMPLETED dan di-verify
- [ ] CI/CD pipeline berjalan minimal: pytest + ruff + mypy --strict
- [ ] LICENSE file (MIT) ada di root repo publik
- [ ] Orchestrator tidak lagi silent-fallback ke dummy mock
- [ ] Type-hint coverage >85% di shared/ dan servers/core/
- [ ] docker-compose memiliki healthcheck untuk setiap service
- [ ] secrets rotation runbook ada di `docs/03-ops/`

---

## Subtasks (10 Task Files)

### Sprint 1 — Critical Fixes (Target: 1-2 minggu)

- [ ] **TASK-143** — [Fix silent dummy mock fallback di orchestrator](./TASK-143-fix-silent-dummy-mock-orchestrator.md) 🔴 CRITICAL
- [ ] **TASK-144** — [Add LICENSE MIT file di root repo](./TASK-144-add-license-mit-file.md) 🔴 CRITICAL
- [ ] **TASK-145** — [Setup CI/CD pipeline (pytest + ruff + mypy)](./TASK-145-setup-ci-cd-pipeline.md) 🔴 CRITICAL

### Sprint 2 — Quality (Target: 2-3 minggu)

- [ ] **TASK-146** — [Decision server: implement real ML atau rename jadi decision-stub](./TASK-146-decision-server-real-or-stub.md) 🟠 HIGH
- [ ] **TASK-147** — [Complete orchestrator workflow TODOs (Architect/Backend/Frontend/QA)](./TASK-147-complete-orchestrator-workflow-todos.md) 🟠 HIGH
- [ ] **TASK-148** — [Improve type-hint coverage + enable ruff strict mode](./TASK-148-improve-type-hints-ruff-strict.md) 🟡 MEDIUM

### Sprint 3 — Hardening (Target: 1-2 minggu)

- [ ] **TASK-149** — [Sandbox path validation hardening lanjutan (post TASK-138)](./TASK-149-sandbox-path-hardening.md) 🟡 MEDIUM
- [ ] **TASK-150** — [Implement error rate limit / circuit breaker untuk downstream calls](./TASK-150-error-rate-limit-circuit-breaker.md) 🟡 MEDIUM
- [ ] **TASK-151** — [docker-compose observability (healthcheck, metrics, log aggregation)](./TASK-151-docker-compose-observability.md) 🟡 MEDIUM
- [ ] **TASK-152** — [Production deployment hardening (secrets rotation runbook, secret scanning CI)](./TASK-152-production-deployment-hardening.md) 🟢 LOW

---

## Dependensi

- **Depends on:** TASK-135 (COMPLETED — Lineage Hardening Epic), rotasi kredensial oleh user (TASK-136 masih deferred)
- **Blocks:** Adopsi production di environment enterprise
- **Related:** TASK-138, TASK-140 (sudah selesai sebagai bagian TASK-135)

---

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Orchestrator refactor breaking existing workflows | Tambah integration test suite sebelum refactor (TASK-145 akan setup CI) |
| CI/CD terlalu lambat karena dependency berat (torch, transformers) | Split CI: fast lane (lint+unit) vs slow lane (integration dengan torch) |
| Type-hint strict mode breaking runtime imports | Gunakan `--check-untyped-defs` gradual, tidak langsung `--strict` |
| Sandbox hardening conflict dengan legitimate use cases | Blacklist approach (deny-by-default), audit per use case |

---

## Strategi Eksekusi

1. **Mulai dari TASK-143** (silent mock fallback) — paling critical karena bisa cause data corruption silent
2. **TASK-144 (LICENSE)** bisa parallel dengan TASK-145 (CI/CD) — tidak ada dependensi runtime
3. **TASK-146 (decision server)** butuh diskusi user sebelum implementasi real ML (lihat subtask file)
4. **TASK-147 (workflow TODOs)** adalah task terbesar, mungkin butuh breakdown lebih lanjut
5. **Sprint 3 tasks** bisa di-defer sebagian sampai Sprint 1-2 selesai dan stabil

---

## Catatan

- **Bukan fork dari hub `/home/aseps/MCP`** — repo publik `multiple-mcp-server-by-kimi` adalah turunan historis, audit dilakukan read-only via `git clone --depth 1`
- **Sinkronisasi ke hub?** TIDAK dalam scope epic ini — epic ini fokus perbaiki repo publik. Sinkronisasi balik (lineage update) akan jadi epic terpisah jika user request
- **Update `tasks_manifest.json`** — TIDAK dilakukan oleh Cline (ranah Supervisor Agent). Akan dicatat di handover note
- **Workspace:** `tasks/workspace/TASK-142/CLAIMED_BY_AGENT.md`

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-29 | BACKLOG | Cline IDE | Epic dibuat, 10 sub-tasks di-breakdown |
