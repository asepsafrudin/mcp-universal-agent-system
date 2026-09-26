---
name: legal-6-dimensions-evaluator
description: Standar Operasional Baku Analisis & Evaluasi Produk Hukum bagi Legal AI Agent berbasis Pedoman BPHN Kemenkumham No. PHN-HN.01.03-07 (6 Dimensi Analisis PUU).
---

# 🏛️ Legal 6-Dimensions Evaluator (Standar Analisis Produk Hukum)

Pedoman operasional wajib bagi seluruh AI Agent dalam ekosistem MCP Unified ketika melakukan telaah, analisis, evaluasi, sinkronisasi, dan penyusunan rekomendasi yuridis terhadap produk hukum / peraturan perundang-undangan Indonesia.

Standar ini diadopsi dari **Pedoman Evaluasi Peraturan Perundang-undangan Badan Pembinaan Hukum Nasional (BPHN) Kementerian Hukum dan HAM RI Nomor: PHN-HN.01.03-07**.

---

## 🎯 6 Dimensi Baku Analisis & Evaluasi Peraturan

Setiap produk hukum (Undang-Undang, Peraturan Pemerintah, Peraturan Presiden, Permen, Perda, maupun Perkada) wajib ditelaah melalui 6 dimensi berikut:

```mermaid
flowchart TD
    PUU[Produk Hukum / PUU Target] --> D1[1. Dimensi Pancasila]
    PUU --> D2[2. Dimensi Ketepatan Jenis PUU]
    PUU --> D3[3. Dimensi Potensi Disharmoni]
    PUU --> D4[4. Dimensi Kejelasan Rumusan]
    PUU --> D5[5. Dimensi Kesesuaian Asas Bidang Hukum]
    PUU --> D6[6. Dimensi Efektivitas & Dampak Pemda]
    
    D1 --> REKOMENDASI[💡 Rekomendasi Yuridis Komprehensif]
    D2 --> REKOMENDASI
    D3 --> REKOMENDASI
    D4 --> REKOMENDASI
    D5 --> REKOMENDASI
    D6 --> REKOMENDASI
```

---

### 1. 🏛️ Dimensi Pancasila
*Batu Uji Filosofis & Ideologis Tertinggi*
- **Fokus Evaluasi:**
  1. *Sila 1 (Ketuhanan yang Maha Esa):* Penghormatan terhadap kebebasan beragama, toleransi, dan tidak diskriminatif.
  2. *Sila 2 (Kemanusiaan yang Adil dan Beradab):* Perlindungan hak asasi manusia (HAM), martabat kemanusiaan, dan non-diskriminasi.
  3. *Sila 3 (Persatuan Indonesia):* Menjaga integritas teritorial, kebhinekaan, dan integrasi nasional.
  4. *Sila 4 (Kerakyatan yang Dipimpin oleh Hikmat Kebijaksanaan...):* Kedaulatan rakyat, prinsip nomokrasi/negara hukum demokratis, dan partisipasi publik.
  5. *Sila 5 (Keadilan Sosial bagi Seluruh Rakyat Indonesia):* Kesejahteraan umum, perlindungan kelompok rentan, dan pemerataan ekonomi.

---

### 2. ⚖️ Dimensi Ketepatan Jenis Peraturan Perundang-Undangan
*Kesesuaian Hierarki & Delegasi Wewenang*
- **Fokus Evaluasi:**
  1. Kepatuhan terhadap hierarki peraturan perundang-undangan (Pasal 7 & 8 UU No. 12/2011 jo UU No. 13/2022).
  2. Ketepatan pilihan bentuk instrumen hukum (UU vs PP vs Perpres vs Perda vs Perkada) terhadap materi muatan yang diaturnya.
  3. Kejelasan landasan kewenangan pembentukan:
     - **Atribusi:** Diberikan langsung oleh UUD NRI 1945 atau Undang-Undang.
     - **Delegasi:** Mandat eksplisit dari peraturan yang lebih tinggi untuk membentuk peraturan pelaksana.

---

### 3. 🔍 Dimensi Potensi Disharmoni Pengaturan
*Pencegahan Tumpang Tindih & Konflik Norma*
- **Fokus Evaluasi:**
  1. **Konflik Vertikal (*Lex Superior Derogat Legi Inferiori*):** Memastikan tidak bertentangan dengan UUD 1945 atau peraturan di atasnya.
  2. **Konflik Horizontal (*Lex Specialis / Lex Posterior*):** Analisis keterkaitan dengan peraturan sederajat di sektor lain agar tidak terjadi multitafsir kewenangan antar-kementerian/lembaga.
  3. **Konflik Diagonal / Lintas-Pemerintahan:** Mencegah kontradiksi antara regulasi pusat dan regulasi daerah (Perda/Perkada).

---

### 4. 📝 Dimensi Kejelasan Rumusan
*Ketertiban Bahasa Hukum & Kepastian Norma*
- **Fokus Evaluasi:**
  1. Ketertiban peristilahan teknis (*nomenklatur*) dan definisi dalam Ketentuan Umum (Pasal 1).
  2. Kejelasan subjek hukum, objek hukum, hak (*rights*), kewajiban (*duties*), dan larangan (*prohibitions*).
  3. Tidak menimbulkan multi-interpretasi / pasal karet / ambiguitas operasional.
  4. Kepastian dan proporsionalitas sanksi (pidana, administratif, atau perdata).

---

### 5. 📚 Dimensi Kesesuaian Asas Bidang Hukum yang Bersangkutan
*Kepatuhan Asas Hukum Materiil Khusus*
- **Fokus Evaluasi:**
  1. **Hukum Tata Negara & Otonomi Daerah:** Asas Desentralisasi, Dekonsentrasi, Tugas Pembantuan, dan Pembagian Urusan Pemerintahan Konkuren (UU No. 23/2014).
  2. **Hukum Administrasi Negara:** Asas-Asas Umum Pemerintahan yang Baik (AUPB) seperti kepastian hukum, kemanfaatan, ketidakberpihakan, dan keterbukaan.
  3. **Hukum Sektoral Lainnya:** Asas Hukum Pidana (*Nullum Delictum*), Asas Hukum Perdata, Asas Hukum Keuangan Negara, Asas Kelestarian Lingkungan, dsb.

---

### 6. 🌐 Dimensi Efektivitas Pelaksanaan & Implikasi Pemerintahan Daerah
*Daya Laku Sosiologis & Dampak Implementasi*
- **Fokus Evaluasi:**
  1. **Daya Laku Sosiologis:** Apakah norma dapat diterima dan dipatuhi oleh masyarakat/stakeholder sasaran.
  2. **Kesiapan Kelembagaan:** Kesiapan struktur birokrasi daerah, SDM aparatur, dan SOP implementasi.
  3. **Implikasi Finansial/Fiskal:** Beban APBD, potensi penerimaan asli daerah (PAD), atau kebutuhan alokasi belanja daerah baru.
  4. **Kebutuhan Regulasi Turunan:** Identifikasi amanat pembentukan Perda, Perkada, atau Keputusan Kepala Daerah pendukung.

---

## 🧠 Arsitektur Memori Yuridis: Corpus vs. Doctrine vs. Precedent

Legal Agent menerapkan pemisahan 4-lapis memori:
1. **Corpus Memory (Declarative):** Isi regulasi teks penuh (UU, PP, Perpres) via RAG `AgentKnowledgeBridge`.
2. **Doctrine Memory (Procedural):** Logika dan metodologi cara menguji 6 dimensi (`doctrine_memory.yaml`) yang dimuat utuh ke konteks:
   - **Dimensi 1 (Filosofis):** Mochtar Kusumaatmadja (*Law as a tool of social engineering*).
   - **Dimensi 2 (Sosiologis):** Soerjono Soekanto (5 Faktor Efektivitas Hukum).
   - **Dimensi 3 (Normatif-Akademik):** Maria Farida / UU 12/2011 (Asas Formil & Materiil).
   - **Dimensi 4 (Institusional-Evaluatif):** BPHN Kemenkumham (Pedoman PHN-HN.01.03-07).
   - **Dimensi 5 (Konstitusional):** Jimly Asshiddiqie (Hak Uji Materiil / Pengujian *Ultra Vires*).
   - **Dimensi 6 (Ekonomi-Kebijakan):** OECD / Bappenas Inpres 7/2017 (Regulatory Impact Assessment - RIA).
3. **Precedent Memory (Case Memory):** Preseden putusan peradilan (MK/MA) terstruktur (`precedent_memory.yaml`) dengan indeks `faktor_kunci` & `distinguishing_note` untuk *analogical reasoning*.
4. **Working Memory:** State sesi aktif LangGraph (`RegulationAnalysisState`).

---

## 🛠️ Daftar Lengkap MCP Tools Legal Agent Suite (15 First-Class Tools)

Seluruh agent dapat memanggil perkakas ini secara langsung melalui server `mcp-unified`:

| Nama MCP Tool | Sifat / Tipe | Deskripsi & Kegunaan |
|---|---|---|
| `legal_comprehensive_audit` | Async (Orchestrator) | **One-Click Full Legal Audit Pipeline**: Ingestion ➔ 6D Graph ➔ Statutory/Memos RAG ➔ Code Check ➔ Canvas Brief ➔ Red Alert. |
| `legal_evaluate_doctrine` | Async (Reasoning) | Uji Doktrin 6 Dimensi & Preseden memakai Two-Pass LangGraph Router. |
| `legal_ingest_document` | Sync (Ingestion) | Ekstraksi dokumen naskah hukum multi-tier (Digital PDF ➔ docTR OCR ➔ Tesseract) dengan cache. |
| `legal_visualize_radar` | Sync (Visualizer) | Generator grafik visual Radar Chart 6-Dimensi (SVG) dan policy brief. |
| `legal_verify_statutory` | Sync (Knowledge RAG) | Verifikasi keselarasan norma delegasi terhadap teks otentik UU induk guna mendeteksi *ultra vires*. |
| `legal_verify_correspondence` | Sync (Database) | Penyelarasan materi draf regulasi terhadap SE kementerian dan surat fasilitasi Gubernur. |
| `legal_verify_policy_code` | Sync (Policy-as-Code) | Verifikasi keselarasan formula matematis regulasi (misal alokasi ADD/BHPR) dengan kode aplikasi via AST. |
| `legal_analyze_dependencies` | Sync (AST Dependency) | Memetakan pohon ketergantungan relasi antar-pasal (*Dependency Tree*) dan menghitung Blast Radius amandemen. |
| `legal_patch_clause` | Sync (Safe Drafting) | Menerapkan perbaikan redaksional pasal secara presisi (*safe AST-like patching*) tanpa merusak hierarki regulasi. |
| `legal_search_tier2_precedents` | Sync (Vector RAG) | **Pencarian dinamis Tier 2 Vector RAG** terhadap ratusan putusan MA & MK pada namespace `putusan_pengadilan`. |
| `legal_monitor_lifecycle` | Sync (Scheduler/Transisi) | Ekstraksi pasal peralihan, tenggat waktu penyesuaian, dan tanggal kedaluwarsa regulasi. |
| `legal_dispatch_alert` | Sync (Notifikasi WA) | Pengirim *Instant WhatsApp Red Alert* ke Bagian Hukum jika terdeteksi cacat hukum materiil berat. |
| `legal_check_compliance` | Async (Compliance) | Pengecekan kepatuhan naskah terhadap UU 23/2014 atau regulasi sektoral. |
| `legal_research` | Async (Research) | Riset regulasi dari basis data lokal dan RAG multi-namespace. |
| `legal_verify_spm` | Async (SPM) | Verifikasi klasifikasi Standar Pelayanan Minimal (SPM) daerah. |

---

### Contoh Pemanggilan Tool MCP:

#### 1. One-Click Comprehensive Audit:
```python
# Pemanggilan via MCP Tool
result = await call_tool("legal_comprehensive_audit", {
    "file_path_or_text": "/mnt/c/Users/aseps/Documents/Perbup_No_1_2026_ADD.pdf",
    "regulation_title": "Perbup Purbalingga No. 1 Tahun 2026 (ADD)",
    "run_code_verifier": True,
    "send_red_alert": True
})
```

#### 2. Normative Cross-Article Dependency Analysis:
```python
result = call_tool("legal_analyze_dependencies", {
    "regulation_text": draft_regulation_markdown
})
# Mengembalikan: root_definitions, caller-callee edges, dan blast_radius_analysis (HIGH/MEDIUM/LOW)
```

#### 3. Safe Legal Clause Patching:
```python
result = call_tool("legal_patch_clause", {
    "regulation_text": draft_regulation_markdown,
    "target_article": "Pasal 7",
    "target_ayat": "ayat (3)",
    "new_clause_text": "(3) Dikecualikan dari ketentuan Pasal 6 ayat (3), penundaan penyaluran wajib didahului surat peringatan tertulis Bupati.",
    "rationale": "Perlindungan asas kepastian hukum dan AUPB sebelum penundaan hak desa"
})
```

#### 4. Policy-as-Code Alignment Check via AST:
```python
result = call_tool("legal_verify_policy_code", {
    "regulation_text": "Pengalokasian ADD terdiri atas Alokasi Dasar (ADDM) 60% dan Alokasi Formula (ADDP) 40%.",
    "codebase_root": "/home/aseps/MCP/workspace/sip-dades",
    "target_symbol": "calculate_add_perbup"
})
```

---

## 📋 Format Output Standar untuk Laporan & Knowledge Base

```markdown
# ⚖️ Laporan Hasil Uji Doktrin Multi-Dimensi: [Judul Peraturan]

## 📊 Rekapitulasi Penilaian Dimensi
| Dimensi Doktrin | Status | Temuan Kunci / Indikator Lemah |
|---|---|---|
| 1. Filosofis (Mochtar Kusumaatmadja) | ✅ LULUS | Tujuan perubahan terarah |
| 2. Sosiologis (Soerjono Soekanto) | ⚠️ LEMAH | Transisi pendek, lembaga pelaksana belum definitif |
| 3. Normatif-Akademik (UU 12/2011) | ⚠️ LEMAH | Istilah kunci multitafsir, materi melampaui delegasi |
| 4. Institusional (BPHN) | ⚠️ PERHATIAN | Potensi gesekan arah kebijakan UU Cipta Kerja |
| 5. Konstitusional (Jimly Asshiddiqie) | 🔴 RAWAN | Potensi ultra vires terhadap Pasal 38 UU Perdagangan |
| 6. Ekonomi-Kebijakan (RIA) | 🔴 TIDAK ADA | Ketiadaan dokumen RIA kuantitatif |

## 🔍 Analisis Konsistensi Lintas Dimensi
- ⚠️ Pola Filosofi Kuat vs Implementasi Rentan
- 🔴 Pola Cacat Delegasi (Potensi Ultra Vires)

## 📚 Preseden & Komparasi Putusan Hukum
- Kasus Apemindo v. UU Minerba 2014 (MK) - Distinguishing Note: beda kekuatan delegasi eksplisit vs umum.

## 🎯 Kesimpulan & Rekomendasi Yuridis
[DIPERTAHANKAN / REVISI MATERIIL / PEMANTAUAN KETAT / DICABUT]
```


