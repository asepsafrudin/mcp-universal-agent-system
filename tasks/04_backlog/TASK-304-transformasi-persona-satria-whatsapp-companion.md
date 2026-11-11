# TASK-304: Transformasi Komprehensif SATRIA WhatsApp — Personal AI Companion Humanis, Multi-Skill & Precision Retrieval

**Dibuat:** 2026-10-29  
**Status:** BACKLOG  
**Priority:** HIGH  
**Assignee:** Agent / AI Orchestrator  
**Siklus:** Q4 2026  

---

## 1. Deskripsi & Latar Belakang

Bot WhatsApp SATRIA (Sistem Analisis Tata Kelola, Regulasi, & Insan Aparatur) di lingkungan Ditjen Bina Pembangunan Daerah Kemendagri berkembang dari sekadar bot fungsional legal menjadi asisten serbaguna yang diakses pimpinan dan staf lintas unit kerja. Namun, evaluasi operasional menunjukkan 4 kelemahan fundamental:

1. **Persona Kaku & Berjarak**: Terkunci pada persona birokratis akademis (`legal_madya`), memuntahkan doktrin berat (6 dimensi BPHN, RIA OECD) untuk pertanyaan sederhana, serta pemangkasan sapaan ramah oleh regex formatter.
2. **Keterbatasan Format Respon Panjang**: Respon panjang dipecah secara barbar (*chunking* [1/3], [2/3]) yang membuat chatbox penuh sesak dan tabel hancur di layar ponsel. Belum ada dokumen viewer responsif yang elegan dan anti-"AI slop".
3. **Pencarian Data (pgvector & SQL) Sering Meleset**: Query chat santai langsung di-embed mentah tanpa normalisasi (HyDE/Query Rewriting), namespace RAG terfragmentasi, dan pencarian database korespondensi terjebak pada regex statis kaku tanpa NL2SQL / trigram matching yang fleksibel.
4. **Kurang Terampil Menggunakan Tools & Skills MCP**: Katalog tool di WhatsApp terkunci pada ~15 perkakas statis akibat intent classifier rule-based yang sempit. Model tidak memiliki ReAct multi-hop loop otonom untuk merangkai beberapa tool sekaligus (mis. cari surat -> baca isi -> rangkum jawaban).

Task ini adalah perombakan arsitektur holistik untuk menjadikan SATRIA sebagai **Asisten Pribadi Pintar (Personal AI Companion)** yang bersahabat, taktis, to-the-point, sangat mahir memanfaatkan ratusan skills MCP, serta memiliki presisi data tinggi.

---

## 2. Pilar Desain & Standar Teknis

### A. Persona Human-First (Personal AI Companion)
- **Bottom-Line-Up-Front (BLUF)**: Menjawab pokok solusi pada 1–2 kalimat pertama.
- **Tone Adaptif & Hangat**: Bersikap seperti asisten pribadi terpercaya; sopan, luwes, tidak menggurui, dan tidak memuntahkan teori hukum jika tidak diminta.
- **Progressive Depth**: Percakapan santai dijawab santai; inquiry data dijawab taktis; telaah hukum mendalam hanya diaktifkan jika diminta secara eksplisit.

### B. Output Panjang Elegan & Anti-"AI Slop" (HTML Briefing Note)
- Bila teks respon `> 2.500 karakter` atau memuat matriks/tabel kompleks, kirim ringkasan padat di chat WhatsApp + lampiran berkas dokumen `.html` interaktif / tautan preview canvas sovereign.
- **Desain Anti-AI Slop (Sesuai SKILL frontend-design)**:
  - Tipografi editorial bersih: Serif berwibawa (*Newsreader/Merriweather*) dipadu sans-serif modern (*Plus Jakarta Sans*).
  - Palet tinted bersahaja (*warm ivory/off-white* `#fbfbfa`, teks *deep slate* `#1f2430`, aksen Kemendagri *deep navy* `#1b4965`). Dilarang gradien neon/ungu-indigo dan kartu bersarang.
  - Tabel responsif mobile dengan header *sticky* dan baris zebra tipis.
  - Lolos uji validator objektif `frontend_detect` (0 slop findings).

### C. Precision Retrieval (Vektor & SQL)
- **HyDE / Query Rewriter**: Membersihkan obrolan WhatsApp menjadi formulasi kata kunci normatif sebelum pemanggilan embedding `nomic-embed-text`.
- **Hybrid Search**: Kombinasi `pgvector <=> cosine` + PostgreSQL `tsvector` full-text search.
- **Smart NL2SQL & Fuzzy Trigram**: Menggantikan regex kaku pencarian surat/disposisi dengan ekstraksi entitas dinamis (pengirim, rentang waktu, perihal, status) dan `pg_trgm` pada database `korespondensi_raw_pool`.

### D. Multi-Skill & Autonomous ReAct Calling Loop
- **Progressive Tool Disclosure**: Menghubungkan bot WhatsApp dengan domain skills MCP yang lebih kaya (Office DOCX/XLSX, Vane deep research, Srikandi, legal tools).
- **Multi-Hop Execution**: Mengizinkan penalaran hingga 2–3 langkah pemanggilan tool berantai di balik layar sebelum menyajikan jawaban akhir ke WhatsApp.

---

## 3. Rencana Komponen & File Terdampak

1. **`core/mcp-unified/integrations/whatsapp/legal_madya_handler.py`**:
   - Injeksi System Prompt baru: `SATRIA_PERSONAL_ASSISTANT_PROMPT`.
   - Implementasi ReAct Autonomous Calling Loop (multi-hop max 3 turn).
   - Pengalihan default persona ke `personal_assistant`.
2. **`core/mcp-unified/integrations/whatsapp/message_formatter.py`**:
   - Pelonggaran filter regex sapaan manusiawi (`salutation_pattern`, `filler_pattern`).
   - Penambahan logic deteksi overflow panjang teks -> generator template HTML anti-slop.
   - Penghapusan footer template robotik dan prompt rating berulang.
3. **`core/mcp-unified/integrations/whatsapp/tool_selector.py`**:
   - Restrukturisasi tool catalog & pemetaan intent berbasis semantic matching / LLM router.
   - Penambahan parameter terstruktur untuk penelusuran surat dan regulasi.
4. **`core/mcp-unified/integrations/whatsapp/html_templates/`**:
   - Pembuatan template HTML viewer mandiri yang ringan, responsif mobile, dan lolos gate `frontend_detect`.
5. **Modul Retrieval Vektor & SQL**:
   - Integrasi normalisasi query sebelum embedding dan kueri SQL cerdas berbasis entitas.

---

## 4. Acceptance Criteria

- [x] (Wajib) Menjalankan `semantic_analyze_file` pada file handler sebelum dan sesudah refactoring.
- [x] Tersedia `SATRIA_PERSONAL_ASSISTANT_PROMPT` yang humanis, responsif, dan adaptif.
- [x] Pesan sapaan dan obrolan santai dibalas natural tanpa pemotongan regex dan tanpa kutipan pasal/doktrin yang tidak relevan.
- [x] Respon teks panjang (> 2.500 char atau tabel kompleks) otomatis menghasilkan file/link HTML bersih anti-slop yang lolos `frontend_detect`.
- [x] Pencarian regulasi dan surat dinas mampu menangani bahasa percakapan bebas melalui query rewriter dan pencarian fleksibel (akurasi temu-balik meningkat signifikan).
- [x] Model mampu melakukan multi-hop reasoning (memanggil >1 tool berurutan bila diperlukan) untuk menyelesaikan permintaan kompleks.
- [x] Seluruh unit test ekosistem WhatsApp dan MCP tetap hijau (`PASS`).

---

## 5. Rincian Subtasks

- [x] **304-A: Perancangan Prompt Persona Personal AI Companion (`SATRIA_PERSONAL_ASSISTANT_PROMPT`)**
  Menyusun persona baru dengan prinsip empati, taktis, to-the-point (BLUF), dan tone-matching.
- [x] **304-B: Pembersihan Message Formatter & Pelonggaran Sapaan Manusiawi**
  Memperbaiki `message_formatter.py` agar tidak memotong sapaan akrab dan membuang footer kaku berulang.
- [x] **304-C: Engine Template HTML Anti-AI Slop untuk Respon Panjang (Overflow Handler)**
  Membangun generator dokumen HTML editorial mobile-friendly, menguji dengan `frontend_detect` (Exit 0), dan mengintegrasikannya dengan pengiriman berkas dokumen WhatsApp.
- [x] **304-D: Normalisasi Query & Peningkatan Presisi pgvector (HyDE / Semantic RAG)**
  Mengimplementasikan pra-pemrosesan query chat menjadi representasi hukum sebelum di-embed ke pgvector.
- [x] **304-E: Smart NL2SQL & Fuzzy Matching untuk Pencarian Persuratan**
  Memperbaiki `_query_korespondensi_data` dengan ekstraksi parameter dinamis dan toleransi pencarian berbasis trigram.
- [x] **304-F: Re-Architecture Tool Calling (Multi-Hop ReAct Loop & Skills Expansion)**
  Membuka akses tools MCP yang lebih kaya dan menerapkan loop pemanggilan berantai cerdas (hingga 3 langkah otonom).
- [x] **304-G: Validasi Komprehensif, Benchmark Skenario & Regression Test**
  Menguji seluruh alur (chat kasual, surat dinas, regulasi, dokumen panjang) dengan 6 skenario benchmark passing 100%.

---

## 6. Dependensi

- **Depends on:** None
- **Tools/Skills Wajib Rujuk:**
  - `frontend-design` (Aturan anti-slop, token warna tinted, tipografi editorial)
  - `mcp-unified-operations` (Arsitektur service & registrasi tools MCP)
  - `legal_madya_handler.py` & `tool_selector.py`

---

## 7. Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Peningkatan latensi akibat query rewriting atau multi-hop tools | Gunakan fast path untuk chat kasual sederhana; LLM query rewriting hanya dipicu saat query terdeteksi membutuhkan temu-balik data. |
| Model menjadi halusinasi jika persona terlalu santai | Tetap tanamkan guardrail integritas data: jika fakta tidak ditemukan di tools/database, bot harus mengaku tidak tahu/belum ada data secara jujur. |
| Template HTML pecah di berbagai jenis perangkat seluler | Desain mobile-first dengan CSS murni tanpa dependensi eksternal yang berat, teruji di layar HP dan desktop. |

---

## 8. Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-29 | BACKLOG | Antigravity | Pembaruan dokumen TASK-304: Mencakup perombakan persona, template HTML anti-slop, akurasi retrieval pgvector/SQL, dan multi-hop tool calling. |
