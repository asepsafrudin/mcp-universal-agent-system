# TASK-131: Implementasi Legal-Agent Taksonomi 7 Pilar DIM v2.0 & AST Structural Transformation

**Dibuat:** 2026-09-16  
**Status:** COMPLETED (100%)  
**Priority:** HIGH  
**Assignee:** Antigravity / AI Agent  

---

## Deskripsi

Mengembangkan dan mengintegrasikan arsitektur **Taksonomi 7 Pilar DIM (Daftar Inventarisasi Masalah) v2.0** ke dalam `LegalAgent` di ekosistem `core/mcp-unified` dan `.agents/skills/`.

Implementasi ini memperluas kapabilitas audit substantif 6-Dimensi BPHN yang sudah ada dengan kemampuan:
1. **Pilar 1 (Aksi Norma Primer):** Manipulasi struktural naskah (*As-Is, Amendment, Repeal, Drafting, Norm Conflict, Split, Merger, Renumbering & Blast Radius*).
2. **Pilar 2 (Aksi Redaksional):** Linter bahasa hukum, kepatuhan PUEBI, deteksi frasa redundan/ambigu, harmonisasi glosarium Pasal 1, dan penataan rujukan silang dinamis (*Cross-Reference DAG*).
3. **Pilar 3 (Level Hirarki):** Pengujian delegasi wewenang & hirarki peraturan UU 12/2011 serta klasifikasi otomatis instrumen kebijakan non-peraturan (*Beleidsregels*: SE/Juknis/Juklak/Pedoman).
4. **Pilar 4 (Hubungan & Jurisdiksi):** Deteksi batas portofolio wewenang K/L (*Portfolio Boundary*), generator draf Peraturan Bersama (*SKB*), dan penyelarasan SOP pusat-daerah.
5. **Pilar 5 (Mandat Instrumen):** Validasi mandat digital (SPBE), keterkaitan pembiayaan daerah (APBD/RKP/SIPD), dan pemetaan standar fasilitas/kapasitas.
6. **Pilar 6 (Disposisi Kebijakan):** Manajemen matriks disposisi DIM (*Approved, Parking Lot/Enclave, Alternative Vehicle, Out of Scope, Future Agenda, & Justification Writer*).
7. **Pilar 7 (Monitoring & Evaluasi):** Pemantauan siklus regulasi, kepatuhan implementasi, evaluasi dampak paska-berlaku (*Ex-Post RIA+*), pemicu klausul kedaluwarsa (*Sunset Clause*), dan *Closed-Loop Feedback Loop* otomatis ke perancangan draf (Pilar 1).

---

## Acceptance Criteria

- [x] **F-02 & F-03 (Schema & AST Parser):** Skema JSON baku (`schema/legal_doc.json`) dan Python Legal AST Parser (`core/mcp-unified/agents/profiles/legal/parsers/legal_ast_parser.py`) mampu mem-parsing dokumen hukum kompleks (UU/PP/Perda) menjadi pohon hirarki terstruktur (Bab $\rightarrow$ Bagian $\rightarrow$ Paragraf $\rightarrow$ Pasal $\rightarrow$ Ayat $\rightarrow$ Huruf $\rightarrow$ Angka) beserta rujukan silangnya.
- [x] **Pilar 1 & 2 (Norm & Editorial Engine):** Modul manipulasi klausul mendukung operasi `split_clause`, `merge_clause`, `renumber_with_crossref_update`, serta linter PUEBI & konsistensi glosarium.
- [x] **Pilar 3 & 4 (Hierarchy & Jurisdiction):** Validasi kesesuaian hierarki UU 12/2011, klasifikasi instrumen non-statutory, dan generator matriks kewenangan SKB antar-K/L.
- [x] **Pilar 5 & 6 (Instruments & Disposition):** Ekstraksi mandat digital/fiskal dan pembentukan format tabel DIM terstandarisasi dengan justifikasi yuridis per disposisi.
- [x] **Pilar 7 (Closed-Loop Governance):** Pipeline evaluasi ex-post mampu menghasilkan *auto-patch* rekomendasi draf revisi ke Pilar 1 dengan batasan *convergence threshold* (maksimal 2 iterasi).
- [x] **MCP Tools Integration:** Tool baru terdaftar secara resmi di `LegalTools` (`core/mcp-unified/tools/legal_tools.py` & registry).
- [x] **Skill Playbook:** Dokumentasi SOP operasional agent tersedia di `.agents/skills/legal-7-pillars/SKILL.md`.
- [x] **Unit & Integration Tests:** Test suite otomatis di `scripts/test_task131_legal_7_pillars.py` mencapai coverage $\ge 80\%$ dan 100% PASS.

---

## Subtasks Breakdown

### 🔹 Fase 1: Fondasi & AST Engine (Level 0)
- [x] **131-A: Schema Dokumen Hukum Terstruktur** (`schema/legal_doc.json`) — 6 definitions, 19 top-level properties
- [x] **131-B: Hierarchical Legal AST Parser & Serializer** (`core/mcp-unified/agents/profiles/legal/parsers/legal_ast_parser.py`) — SYNTAX OK, parse 5 pasal/3 bab
- [x] **131-C: Cross-Reference DAG & Blast Radius Graph** (`norm_transformation_engine.py::build_cross_reference_graph()`) — 2 cross-refs terdeteksi

### 🔹 Fase 2: Pilar Inti — Norma Primer & Redaksional (Level 1)
- [x] **131-D: Pilar 1 — Norm Transformation Engine (Split/Merge/Renumber/Amend)** (`norm_transformation_engine.py`) — All 6 ops PASS
- [x] **131-E: Pilar 2 — Editorial & PUEBI Linter, Glosarium Harmonizer, Style Guide** (`editorial_linter.py`) — 8 isu terdeteksi, 0 dangling refs
- [x] **131-F: Pilar 3 — Hierarchy Validator & Non-Statutory Classifier (SE/Juknis)** (`hierarchy_validator.py`) — UU 12/2011 level validation + classify_instrument_type()

### 🔹 Fase 3: Pilar Konteks — Jurisdiksi, Instrumen & Disposisi (Level 2)
- [x] **131-G: Pilar 4 — Portfolio Boundary Analyzer & Joint Regulation (SKB) Drafter** (`jurisdiction_analyzer.py`) — detect_portfolio_overlap() + generate_skb_framework()
- [x] **131-H: Pilar 5 — SPBE Digital Mandate & Fiscal-Statutory Linkage Mapper** (`instrument_mandate_mapper.py`) — check_spbe_alignment() + analyze_fiscal_statutory_linkage()
- [x] **131-I: Pilar 6 — DIM Policy Disposition Matrix & Justifier Engine** (`dim_disposition_engine.py`) — 5/5 disposisi PASS, 100% completion rate

### 🔹 Fase 4: Pilar Evaluasi & Closed-Loop (Level 3)
- [x] **131-J: Pilar 7 — Regulatory Lifecycle, Ex-Post RIA+ & Auto-Patch** (`instrument_mandate_mapper.py::detect_sunset_trigger + generate_closed_loop_revision`) — Guardrail max 2 iterasi HITL

### 🔹 Fase 5: Integrasi MCP & Playbook Skill (Level 4)
- [x] **131-K: Registrasi MCP Tools Suite ke LegalAgent Profile** (`legal_tools.py`) — 4 tools baru terdaftar: `legal_ast_parse`, `legal_lint_editorial`, `legal_transform_clause`, `legal_disposition_matrix`
- [x] **131-L: Penyusunan Skill Playbook** (`.agents/skills/legal-7-pillars/SKILL.md`) — Workflow standar 5 fase + guardrails + contoh penggunaan cepat
- [x] **131-M: Automated Test Suite & LTM Snapshot Experience** — Syntax PASS (7 modul) + Integration test 7 Pilar PASS + LTM saved (shared_legal)

---

## Dependensi

- **Depends on:** `TASK-127` (Doctrine Reasoning Graph), `TASK-128` (Ecosystem Synergy), `TASK-130` (Tier 2 Vector RAG)
- **Blocks:** Pembangunan UI Web Dashboard DIM Interaktif & Integrasi Sistem Legislasi Eksternal

---

## Risiko & Mitigasi

| Risiko | Mitigasi |
|---|---|
| Ambiguitas penomoran pasal/ayat pada draf naskah lama/OCR mentah | Parser bertingkat: Regex deterministik dengan fallback ke *heuristic text block normalizer* |
| Renumbering pasal merusak referensi silang di pasal lain (*dangling reference*) | *Atomic graph update*: Bangun DAG relasi seluruh pasal sebelum memodifikasi nomor pasal |
| Rekomendasi revisi otomatis memicu loop tanpa henti pada Pilar 7 | *Convergence guardrail*: Maksimal 2 siklus evaluasi otomatis + wajib *Human Review* untuk finalisasi |

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-09-16 | ACTIVE | Antigravity | Inisialisasi spesifikasi task lengkap (7 Pilar Taksonomi DIM v2.0) |
