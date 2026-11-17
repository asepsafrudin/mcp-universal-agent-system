# PROJECT: NSPK Living Registry & Harvester Engine (UU 23/2014)

**ID Proyek:** nspk-registry  
**Tipe:** Legal Regulatory Graph, Harvester Engine & Policy Enricher  
**Status:** PRODUKSI AKTIF (Pilot Tervalidasi)  
**Port Alokasi:** 
- Modul pustaka & CLI mandiri (melayani `evaluasi-uu23-2014` dan `korespondensi-server` via PostgreSQL `mcp_knowledge` port `5433`)

---

## 🏗️ Spesifikasi Arsitektur
- **Teknologi**: Python 3.11+, PostgreSQL (`mcp_knowledge` + FTS `tsvector` GIN), PyMuPDF (`fitz`), Lightpanda V8 Harvester, Pydantic v2
- **Arsitektur Data**: Kerangka 5 Lapisan (`L0` Jangkar UU 23/2014 ➔ `L1` Registri & Klausul ➔ `L2` Edge Relasi Ber-RBAC ➔ `L3` Derived Views AI/AES/UMR ➔ `L4` Enrichers & Evidence Packs)
- **Shared Storage**: `workspace/nspk-registry/storage/pdfs/`, `storage/reports/`, `storage/snapshots/`
- **MCP Scope yang Relevan**: `mcp-knowledge`, `mcp-core`, `mcp-office`

## 🛡️ Batasan & Invariant Proyek
1. Seluruh mutasi relasi L2 (`nspk_edge_relasi`) wajib melewati `NspkWriteGate` dengan penegakan RBAC State Machine dan verifikasi kutipan autentik (*exact citation matching*).
2. Re-ekstraksi dokumen PDF L1 wajib menggunakan mekanisme *idempotent upsert* agar tidak menghapus klausul yang sudah memiliki edge L2 tervalidasi (`DIVALIDASI_G2` / `DITETAPKAN`).
3. Seluruh berkas PDF hasil unduhan dan artefak laporan wajib disimpan di dalam `storage/` (*Storage Isolation*).

---
*Akta Kelahiran Terstandarisasi The Factory Architecture*
