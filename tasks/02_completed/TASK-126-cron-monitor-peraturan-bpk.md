# TASK-126: Cron Job Pemantau Update Peraturan Baru (2025–2026) di Peraturan BPK

**Dibuat:** 2026-09-01  
**Status:** COMPLETED ✅  
**Priority:** HIGH  
**Assignee:** Legal Agent + Research Agent (Antigravity)  
**Labels:** `cron`, `legal`, `bpk`, `vane`, `scraping`, `pgvector`, `automation`

---

## 📋 Deskripsi

Mengembangkan dan mengaktifkan agen pemantau berkala (*autonomous monitoring cron job*) yang secara terjadwal memeriksa pembaruan (*updates*) seluruh peraturan perundang-undangan (UU, PP, Perpres, Permen, Perda, dll.) yang diterbitkan pada rentang tahun **2025 s.d. 2026** di portal resmi **Badan Pemeriksa Keuangan** ([`https://peraturan.bpk.go.id/`](https://peraturan.bpk.go.id/)).

Sistem bekerja secara bertahap (*incremental*), merangkum substansi hukum dan klasifikasi urusan pemda menggunakan **Vane AI / Groq Synthesis**, menyimpan ke **Knowledge Base Vector Store PostgreSQL (pgvector)**, dan mengirimkan notifikasi *alert* ringkas ke bot Telegram.

---

## 🎯 Target & Manfaat

1. **Autonomous Freshness:** Menjamin database regulasi hukum selalu mutakhir (*up-to-date*) terhadap produk hukum terbaru tahun 2025–2026 tanpa intervensi manual.
2. **Incremental State Tracking:** Hanya mengunduh dan memproses peraturan baru yang belum tercatat pada *state tracker*.
3. **Structured Knowledge Base Ingestion:** Regulasi baru otomatis diindeks dengan embedding vektor ke PostgreSQL (`mcp_knowledge`, namespace: `legal_regulations_2025_2026`).
4. **Instant Telegram Alerts:** Notifikasi instan kepada tim hukum mengenai terbitnya peraturan baru yang berdampak pada urusan pemerintahan daerah.

---

## 🏗️ Arsitektur & Alur Kerja (Workflow)

```mermaid
flowchart TD
    A[Cron Schedule: 0 4 * * *] -->|Trigger| B(cron_monitor_peraturan_bpk.py)
    B -->|Fetch Filter 2025-2026| C[peraturan.bpk.go.id]
    C -->|Extract Metadata| D[PeraturanBPKExtractor]
    D -->|Compare State| E{Peraturan Baru?}
    E -->|Tidak| F[Log: Up to date & Exit]
    E -->|Ya| G[Vane AI / Groq Synthesis]
    G -->|Substance Summary| H[Save to PostgreSQL pgvector]
    H -->|Update State| I[storage/admin_data/peraturan_bpk_state.json]
    I -->|Send Alert| J[Telegram Bot @Asep_mcp_bot]
```

---

## 📋 Subtasks

- [x] **126-A: Core Scraper & State Management**
  - Implementasi skrip `scripts/cron_monitor_peraturan_bpk.py` berbasis `PeraturanBPKExtractor`.
  - Filter URL: `https://peraturan.bpk.go.id/Search?tahun=2025` dan `https://peraturan.bpk.go.id/Search?tahun=2026`.
  - State persisten: `storage/admin_data/peraturan_bpk_state.json`.

- [x] **126-B: Vane AI Synthesis & Metadata Enrichment**
  - Integrasi dengan `VaneConnector` / `vane_search` untuk menghasilkan ringkasan substansi pokok, konsiderans, dan keterkaitan urusan daerah.

- [x] **126-C: Ingestion ke PostgreSQL pgvector**
  - Penyimpanan dokumen markdown + metadata ke database `mcp_knowledge` (namespace: `legal_regulations_2025_2026`).

- [x] **126-D: Telegram Notification Dispatcher**
  - Pengiriman notifikasi ke admin chat via bot Telegram saat terdeteksi peraturan baru.

- [x] **126-E: Cron Registry & Schedule Activation**
  - Pendaftaran entri resmi ke `config/cron-registry.json` dan crontab sistem (`0 21 */5 * *` - Tiap 5 hari pukul 21:00 WIB).

---

## 🛡️ Guardrails & Kepatuhan Protokol

1. **Storage Isolation (Protokol #4):** File state dan dataset wajib disimpan di `storage/admin_data/peraturan_bpk_state.json`, log di `logs/cron_monitor_peraturan_bpk.log`.
2. **Namespace Isolation (Protokol #5):** Wajib menyetel namespace eksplisit `legal_regulations_2025_2026`.
3. **Cron Registry Governance (Protokol #9):** Wajib tercatat di `config/cron-registry.json` sebelum diaktifkan di crontab sistem.
4. **No Sudo (Protokol #7):** Skrip dieksekusi dengan interpreter `.venv/bin/python` di bawah user `aseps`.

---

## 📅 Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-09-01 | ACTIVE | Antigravity | Pembuatan task inisialisasi pemantauan otomatis peraturan BPK 2025–2026 |
| 2026-09-01 | COMPLETED | Antigravity | Eksekusi perdana sukses, 5 regulasi diindeks, cron job 5-harian pukul 21:00 aktif |
