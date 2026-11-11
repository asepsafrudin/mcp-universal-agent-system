# CLAIMED BY AGENT

**Task:** TASK-158 — Ekspansi Namespace RAG SATRIA + Citation Enforcement (Anti-Halusinasi)
**Epic file:** `tasks/04_backlog/TASK-158-satria-rag-namespace-citation.md`
**Claimed By:** Cline IDE Agent
**Claimed At:** 2026-10-05
**Status:** IN_PROGRESS

---

## Scope Sesi Ini (158-A s/d 158-E)

- 158-A: ✅ Audit selesai (DB `mcp_knowledge.knowledge_documents`, live query 2026-10-05).

  Namespace aktual (count, with-embedding):
  - `archive_2025` (2382/2382) — arsip korespondensi 2025 (nomor surat, pengirim) → **AKTIFKAN (korespondensi)**
  - `docs_rag` (1102/1101) — sudah di `active_namespaces`
  - `arsip_knowledge` (643/643) — sudah di `active_namespaces`
  - `legal_regulations` (575/575) — sudah di `active_namespaces`
  - `organisasi_bangda` (368/368) — personel Tim Kerja 2026 + NIP/pangkat → **AKTIFKAN (kepegawaian)**
  - `evaluasi_regulasi` (318/318), `shared_legal` (46/46), `setditjen_bangda` (18/18), `supd_iv` (1/1) — sudah di `active_namespaces`
  - `arsip_regulasi` (100/100) — arsip digital regulasi (Permendagri 17/2021, rancangan Permendagri, RKPD) → **AKTIFKAN (regulasi)**
  - DITOLAK: `purbalingga_legal` (daerah-spesifik), `abstraction/*` (internal agent, 0 embedding), `chat_*` (riwayat chat), `ghs_rbac`, `dashtu_internal`, `bakeuda_internal`, `surat_masuk` (2 docs), `mcp-format-standard`, `shared_tech`.

  Keputusan: `active_namespaces` 7 → 10 (+`archive_2025`, `organisasi_bangda`, `arsip_regulasi`).
  SRIKANDI (`srikandi_korespondensi`, SQLite terpisah) tidak diubah — jalur `search_srikandi_rag` tetap.

- 158-B: Tambah 3 namespace ke `active_namespaces` di `_retrieve_rag_legal_knowledge`.
- 158-C: Citation enforcement — blokir jawaban regulasi tanpa sumber: (a) instruksi prompt di `SATRIA_LEGAL_MADYA_PROMPT`
  butir 8 (anti-halusinasi tautan) diperluas ke sitasi RAG; (b) validator pasca-generasi `_validate_rag_citation()`
  menandai jawaban faktual-regulasi tanpa penanda sumber (📜/UU/PP/Permen/Pasal/nomor surat).
- 158-D: Golden-set eval 20 query (recall + citation rate sebelum/sesudah).
- 158-E: Tests unit + smoke test.

## Guardrails yang Dipegang

- Tanpa `sudo`; tanpa `.venv` baru (memakai `/home/aseps/MCP/.venv/`).
- `tasks/tasks_manifest.json` **read-only** (ranah Supervisor Agent).
- Namespace dibaca dari kode yang sudah ada (tidak hardcode baru di luar `active_namespaces`); `supd_iv` 1-doc tetap dipertahankan (existing behavior).
- Kredensial tidak ditulis ke dokumen/LTM — selalu `<REDACTED>`.
- Namespace LTM: `mcp-universal-agent-system`.
