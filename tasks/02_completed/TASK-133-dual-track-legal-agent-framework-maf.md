# TASK-133: Implementasi Dual-Track Legal Agent Framework (Perancang PUU & Analis Hukum) di atas Microsoft Agent Framework (MAF)

**Dibuat:** 2026-09-24  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** Antigravity / AI Agent  

---

## 🎯 Ringkasan Eksekutif

Mengimplementasikan arsitektur **Dual-Track Legal Multi-Agent System (Model Dua Sayap Hukum Pemerintahan)** ke dalam ekosistem **Microsoft Agent Framework (MAF)** di `core/agent-framework/` dan `core/mcp-unified/`:

1. **Track A (JF Perancang PUU — Ditjen PP Kementerian Hukum):**
   * Berfokus pada siklus hulu pembentukan regulasi (Perencanaan, Naskah Akademik 6 Bab, Perancangan 236 Kaidah Lampiran II UU 12/2011, 4 Modalitas Norma Deontik, Metode Omnibus Pasal 64 UU 13/2022, dan Kliring Wajib E-Harmonisasi Pasal 58).
2. **Track B (JF Analis Hukum — BPHN Kemenkumham):**
   * Berfokus pada siklus hilir evaluasi dan advokasi (Evaluasi 6 Dimensi BPHN, Legal Opinion IRAC dengan Dual-Output ringkasan pimpinan, Vetting risiko klausul kontrak PBJ/PKS Daerah, Litigasi PTUN, dan Keterangan Uji Materiil MKRI/MA).
3. **MAF Orchestration Hub (`core/agent-framework/`):**
   * Memanfaatkan `channel_router.py` untuk klasifikasi intent cerdas, pemetaan persona berjenjang (Ahli Pertama s.d. Ahli Utama) di `prompt_builder.py`, pembungkusan agen sebagai MCP Server dua arah via `bidirectional_server.py`, dan audit trail OpenTelemetry.

---

## 📋 Acceptance Criteria

- [x] **Dual-Persona & Hierarchical Prompting (`prompt_builder.py`):** Tersedia persona resmi `PerancangPuuPersona` dan `AnalisHukumPersona` dengan parameter inferensi berjenjang (Ahli Pertama `temp=0.2`, Ahli Muda `temp=0.3`, Ahli Madya `temp=0.1`, Ahli Utama `temp=0.0` + Mandatory HITL).
- [x] **Intent Classifier & Channel Router (`channel_router.py`):** Mampu memilah permintaan secara otomatis ke Track A (*Drafting/NA/Harmonisasi*) atau Track B (*Opinion/Vetting/Litigasi*), serta mendukung *Dual-Output* (naskah formal yuridis + Executive Summary 1-halaman untuk pimpinan via WhatsApp/Web).
- [x] **Track A — Legislative Drafting Suite:**
  - [x] `legislative_drafter.py`: Generator draf batang tubuh pasal yang patuh pada 236 kaidah Lampiran II UU 12/2011.
  - [x] `deontic_logic_verifier.py`: Validator 4 modalitas norma (*wajib, dilarang, dapat, berwenang*) serta penolakan diksi ambigu (*"diupayakan", "seyogianya"*).
  - [x] `naskah_akademik_generator.py`: Generator kerangka dan naskah 6 Bab Naskah Akademik baku Lampiran I UU 12/2011.
  - [x] `harmonization_gatekeeper.py`: Generator Matriks Hasil Pengharmonisasian (Format 5 Kolom SE Menkumham No. M.HH-01.PP.04.02/2022) dan skor kelayakan *Surat Selesai Harmonisasi*.
- [x] **Track B — Legal Counsel & Advocacy Suite:**
  - [x] `opinion_agent.py`: Generator Pendapat Hukum berstruktur deduktif IRAC (*Issue, Rule, Analysis, Conclusion*) dengan uji kepatuhan AUPB (UU 30/2014) dan deteksi risiko Tipikor.
  - [x] `contract_agent.py`: Scanner risiko klausul kontrak PBJ (Perpres PBJ) dan Perjanjian Kerja Sama (PKS Daerah), meliputi klausul wanprestasi, denda keterlambatan 1/1000, pengesampingan 1266 KUHPerdata, arbitrase, dan mitigasi temuan APIP/BPK.
  - [x] `litigation_agent.py`: Generator matriks kronologi fakta materiil, matriks 5 alat bukti sengketa PTUN Pasal 100, dan eksepsi 90 hari daluwarsa.
  - [x] `judicial_review_agent.py`: Generator dalil pembelaan konstitusionalitas norma (Keterangan Pemerintah/Kepala Daerah) di MKRI dan MA.
- [x] **Bidirectional MCP Tools Integration:** Seluruh kapabilitas Track A dan Track B terdaftar di `core/mcp-unified/tools/legal_tools.py` dan dapat diekspos sebagai server MCP mandiri via MAF (`legal_drafting` dan `legal_counsel`).
- [x] **Automated Testing Suite:** Script pengujian terpadu `scripts/test_task133_dual_track_legal_maf.py` mencapai kelulusan 100% PASS pada seluruh 6 skenario lintas track, dan seluruh 7 suite runner `run_all_tests.py` lulus 100%.

---

## 🧩 Subtasks Breakdown

### 🔹 Fase 1: MAF Core Personas & Intent Classification
- [x] **133-A**: Tambahkan definisi `PerancangPuuPersona` dan `AnalisHukumPersona` lengkap dengan parameter jenjang (Pertama, Muda, Madya, Utama) di `core/agent-framework/prompt_builder.py`. (Selesai: 2026-09-24, teruji via test_prompt_builder.py)
- [x] **133-B**: Implementasikan intent classification dan sub-track dispatcher di `core/agent-framework/channel_router.py` untuk memilah instruksi drafting vs review/advokasi. (Selesai: 2026-09-24, teruji via test_prompt_builder.py)
- [x] **133-C**: Implementasikan fitur *Dual-Output Generator* (Dokumen Lengkap + 1-Page Actionable Executive Summary) untuk pimpinan di `channel_router.py`. (Selesai: 2026-09-24, teruji via test_prompt_builder.py)

### 🔹 Fase 2: Track A Engine — JF Perancang PUU (Ditjen PP)
- [x] **133-D**: Buat modul `core/mcp-unified/agents/profiles/legal/drafting/legislative_drafter.py` (Anatomi 236 Kaidah Lampiran II UU 12/2011).
- [x] **133-E**: Buat modul `core/mcp-unified/agents/profiles/legal/drafting/deontic_logic_verifier.py` (Kepatuhan 4 Modalitas Norma).
- [x] **133-F**: Buat modul `core/mcp-unified/agents/profiles/legal/drafting/naskah_akademik_generator.py` (Sistematika 6 Bab NA Lampiran I).
- [x] **133-G**: Buat modul `core/mcp-unified/agents/profiles/legal/drafting/harmonization_gatekeeper.py` (Matriks 5 Kolom SE Menkumham 2022 & Validasi Pasal 58 UU 13/2022).

### 🔹 Fase 3: Track B Engine — JF Analis Hukum (BPHN)
- [x] **133-H**: Buat modul `core/mcp-unified/agents/profiles/legal/counsel/opinion_agent.py` (IRAC Legal Opinion + AUPB Shield).
- [x] **133-I**: Buat modul `core/mcp-unified/agents/profiles/legal/counsel/contract_agent.py` (Vetting Klausul Kontrak PBJ & PKS Daerah).
- [x] **133-J**: Buat modul `core/mcp-unified/agents/profiles/legal/counsel/litigation_agent.py` & `judicial_review_agent.py` (Kronologi Fakta, Matriks Alat Bukti, & Dalil JR MKRI).

### 🔹 Fase 4: Integrasi MCP, Skill Playbook & Verifikasi Faktual
- [x] **133-K**: Daftarkan tools baru ke `core/mcp-unified/tools/legal_tools.py` dan integrasikan ke `core/agent-framework/bidirectional_server.py`.
- [x] **133-L**: Susun dokumen skill operasional terpadu di `.agents/skills/dual-track-legal-governance/SKILL.md`.
- [x] **133-M**: Tulis dan jalankan test suite komprehensif `scripts/test_task133_dual_track_legal_maf.py` (Wajib verifikasi faktual 100% PASS).
- [x] **133-N**: Simpan LTM memory experience di `storage/admin_data/ltm_snapshots/` dan perbarui `TODO.md` / status task.

---

## 🔗 Dependensi & Prasyarat
- **Prerequisite:** `TASK-131` (Legal-Agent 7 Pilar DIM v2.0), `TASK-132` (MAF Migration).
- **Environment:** Python `.venv` lokal tanpa sudo (`aseps:aseps`).
- **Database:** PostgreSQL (pgvector) + SQLite-vec (`memory_v2.db`).

---

## 📝 Log Aktivitas

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-09-24 | ACTIVE | Antigravity AI Agent | Inisialisasi rencana implementasi TASK-133 berdasarkan cetak biru v7.0 Dual-Track Legal Agent di atas MAF. |
| 2026-09-24 | IN_PROGRESS | Antigravity AI Agent | Fase 1 (133-A, 133-B, 133-C) Selesai: Personas berjenjang, intent classification dual-track, dan generator ringkasan eksekutif 1-halaman terverifikasi 100% lulus tes. |
| 2026-09-24 | IN_PROGRESS | Antigravity AI Agent | Fase 2 (133-D, 133-E, 133-F, 133-G) Selesai: Track A Engine (236 Kaidah Anatomi UU 12/2011, 4 Deontic Logic Modalitas, Generator 6 Bab NA, Matriks Harmonisasi 5 Kolom SE Menkumham 2022) 100% lulus tes. |
| 2026-09-24 | IN_PROGRESS | Antigravity AI Agent | Fase 3 (133-H, 133-I, 133-J) Selesai: Track B Engine (Legal Opinion IRAC + 8 AUPB Shield UU 30/2014 & Tipikor, Vetting Kontrak PBJ/PKS + 1266 KUHPerdata, Advokasi Litigasi PTUN Psl 100 & Judicial Review MKRI) 100% lulus tes. |
| 2026-09-24 | COMPLETED | Antigravity AI Agent | Fase 4 (133-K, 133-L, 133-M, 133-N) Selesai: Registrasi 7 MCP tools baru di legal_tools.py, skill playbook di .agents/skills/dual-track-legal-governance/SKILL.md, verifikasi 100% lulus pada seluruh 7 MAF test suites di run_all_tests.py, dan snapshot LTM tersimpan. |




