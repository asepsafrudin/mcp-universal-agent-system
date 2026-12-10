# 04-operations — Panduan Operasional

> Pusat instruksi untuk menjalankan, mengamankan, dan memelihara sistem MCP Unified di lingkungan produksi.

---

## 📋 Konten Utama (Operational Core)

| File | Deskripsi |
|------|-----------|
| [`01-production-runbook.md`](./01-production-runbook.md) | Panduan harian cara menjalankan, memantau, dan restart layanan. |
| [`02-security-hardening.md`](./02-security-hardening.md) | Standar pengamanan secret, manajemen API keys, dan perlindungan sistem. |
| [`03-disaster-recovery.md`](./03-disaster-recovery.md) | Prosedur backup data dan pemulihan sistem saat terjadi kegagalan fatal. |
| [`04-wsl-server-hosting.md`](./04-wsl-server-hosting.md) | Konfigurasi khusus untuk menjalankan server pada lingkungan WSL (Always-on). |
| [`05-persistent-service.md`](./05-persistent-service.md) | Konfigurasi systemd dan persistensi layanan latar belakang. |
| [`06-audit-reconcile-and-registry-resolution.md`](./06-audit-reconcile-and-registry-resolution.md) | Sesi 2026-07-07: cleanup 25 audit issue + multi-registry Docker fallback pattern. |
| [`11-aktivasi-gateway-whatsapp-post-blokir.md`](./11-aktivasi-gateway-whatsapp-post-blokir.md) | Prosedur aktivasi gateway WhatsApp bertahap (T0–T3) pasca-blokir 30 Nov 2026: prasyarat, kewenangan HOLD, stop condition, rollback. |
| [`12-namespace-korpus-knowledge.md`](./12-namespace-korpus-knowledge.md) | Kontrak namespace korpus knowledge index (`puu:*`, `ghs:*`, `shared_*`, `test_*`), SSOT manifest `config/knowledge-namespaces.json`, batas root, dan alur menambah korpus. |
| [`13-health-agent-dan-triage-insiden.md`](./13-health-agent-dan-triage-insiden.md) | Runbook Hybrid Health Agent (Tier 1 deterministik 11 server modular + `:8001` MAF, self-heal runner non-sudo, Tier 2 triase AI MAF OpenRouter, dan digest alert WhatsApp patuh `K1–K7`). |
| [`llm-stack-httpx2-postmortem.md`](./llm-stack-httpx2-postmortem.md) | Postmortem 2026-10-13: fix stack LLM (`httpx2`/`openai` fork transport mismatch) — semua LLM HTTPS call broken; fix via injeksi real `httpx` client. |

---

## 🗂️ Sub-Direktori Tematik

### 🛡️ [Security](./security/)
Dokumentasi audit keamanan tingkat dalam:
- Security Audit Reports
- Dependency Vulnerability Reports

### ⚡ [Performance](./performance/)
Analisis kecepatan dan skalabilitas sistem:
- Load Testing Plans & Reports
- Benchmarks & Profiling Results
- Optimization Strategies

### 🚀 [Deployment](./deployment/)
Panduan untuk rilis dan migrasi:
- Production Readiness Checklist
- Migration Guides
- Launch Execution Plans
- API Documentation

### 📊 [Reports](./reports/)
Arsip laporan historis dan audit aktivasi:
- Storage Cleanup Reports
- Activation Audits
- Session Workflows

---

## 🛠️ On-Call Workflow

1.  **Sistem Down?** ➔ Cek [`01-production-runbook.md`](./01-production-runbook.md) untuk langkah restart.
2.  **Kecurigaan Keamanan?** ➔ Tinjau [`02-security-hardening.md`](./02-security-hardening.md).
3.  **Data Hilang?** ➔ Segera buka [`03-disaster-recovery.md`](./03-disaster-recovery.md).

---

*Terakhir Diperbarui: 2026-10-13*
