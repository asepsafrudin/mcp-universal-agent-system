# 🏛️ SATRIA MCP Client Adapter & Resilience Architecture

> **Dokumentasi Arsitektur Resmi:** Modul Adapter, Seleksi Perkakas Cerdas (Anti-Tool-Bloat), Validasi JSON-RPC Pydantic, Circuit Breaker, Visual Keep-Alive, dan Telemetri Prometheus untuk SATRIA WhatsApp Co-Pilot Ditjen Bangda.

---

## 📌 1. Latar Belakang & Ruang Lingkup

Pada ekosistem AI Asisten Ahli Madya Bangda (**SATRIA**), tantangan utama integrasi model LLM (terutama model ukuran 7B/8B serta model dengan batasan *knowledge cutoff*) adalah:
1. **Dalih *Knowledge Cutoff* (Oktober 2023):** Model menolak menjawab isu terkini (2024–2026) karena menganggap pengetahuannya terpotong di masa lalu.
2. **Sindrom *Tool Bloat*:** Memasukkan puluhan schema perkakas ke dalam context prompt model 7B/8B menyebabkan degradasi penalaran, halusinasi JSON, dan kehabisan token context.
3. **Latensi Jaringan & *Webhook Watchdog Timeout*:** Kueri komputasi berat (RAG pgvector, audit naskah PDF/DOCX, dan live web search) yang lambat dapat menyebabkan timeout pada soket Baileys WhatsApp bot (port 3001).

Arsitektur **SATRIA MCP Client Adapter** menjembatani hal tersebut sebagai *Semantic Shim* yang cerdas, aman, dan berdaya tahan tinggi (*high resilience*).

---

## 🏗️ 2. Diagram Arsitektur & Alur Data

```text
               [ 👤 Pengguna WhatsApp Terdaftar ]
                               │
                               ▼
        ┌──────────────────────────────────────────────┐
        │ 🛡️ WhitelistGuard & Ingestion Gate            │
        │    (Normalisasi Nomor, Profil Pejabat)       │
        └──────────────────────┬───────────────────────┘
                               │
                               ▼
        ┌──────────────────────────────────────────────┐
        │ 🔍 NonServiceDetector                        │
        │    • Technical Feedback (Bug/Lag/Timeout)    │
        │    • Feature Requests (Ide Fitur Baru)       │
        │    • Data Corrections (Koreksi SK Pejabat)   │
        │    • System Questions (Identitas MCP & Bot)  │
        │    • Complaints (Evaluasi Kepuasan Layanan)  │
        │    • Out-of-Scope (Redirection Santun)       │
        └──────────────────────┬───────────────────────┘
                               │
         ┌─────────────────────┴─────────────────────┐
         │ (A) Terdeteksi Non-Service                │ (B) Kueri Pelayanan Regulasi
         ▼                                           ▼
┌─────────────────────────────┐             ┌─────────────────────────────┐
│ 🛠️ NonServiceHandlers       │             │ ⏳ TypingIndicator Hook     │
│    • Generate Tiket/ID      │             │    (sendPresence:composing) │
│    • Simpan ke Backlog JSON │             └──────────────┬──────────────┘
│    • Format Respons Sopan   │                            │
└──────────────┬──────────────┘                            ▼
               │                            ┌─────────────────────────────┐
               │                            │ 🎯 SatriaToolSelector       │
               │                            │    • TextNormalizer (ID)    │
               │                            │    • DomainIntentClassifier │
               │                            │    • Model-Size Pruning     │
               │                            └──────────────┬──────────────┘
               │                                           │
               │                            ┌──────────────┴──────────────┐
               │                            │ ⚡ Fast-Path Evaluator      │
               │                            └──────┬───────────────┬──────┘
               │                                   │ (True)        │ (False)
               │                                   ▼               ▼
               │                            [Direct Exec]   [ToolTimeoutGuard]
               │                                   │        • Circuit Breaker
               │                                   │        • Static Fallback
               │                                   │               │
               │                                   └───────┬───────┘
               │                                           │
               │                                           ▼
               │                                    ┌──────────────┐
               │                                    │ 🤖 Model AI  │
               │                                    │ + Grounding  │
               │                                    └──────┬───────┘
               │                                           │
               └─────────────────────┬─────────────────────┘
                                     │
                                     ▼
        ┌──────────────────────────────────────────────┐
        │ 📝 InteractionLogger (Async JSONL)           │
        │    (storage/admin_data/satria_interactions/) │
        └──────────────────────┬───────────────────────┘
                               │
                               ▼
        ┌──────────────────────────────────────────────┐
        │ 🧠 Self-Learning Engine                      │
        │    • Auto-Tune Timeouts (P95 Analysis)       │
        │    • Tool Weight Optimization                │
        │    • Master Data Correction Pipeline         │
        └──────────────────────────────────────────────┘
```

---

## 📦 3. Komponen Utama

### A. Smart Tool Selector (`tool_selector.py`)
* **TextNormalizer:** Menghilangkan kata henti (*stopwords*) bahasa Indonesia, membersihkan tanda baca berulang, dan mengekstrak entitas nomor telepon (`+62...`) serta rujukan peraturan (`PP 1/2026`, `UU 23/2014`).
* **DomainIntentClassifier:** Menghitung skor pembobotan multi-dimensi (aturan kata kunci + pola regex regulasi Bangda) ke dalam intent:
  - `lookup_bangda_staff` (Kepegawaian, profil pejabat, SK 2026)
  - `search_regulation_knowledge` (RAG pgvector norma perundang-undangan 2024–2026)
  - `search_web_realtime` (Pencarian berita internet live DuckDuckGo)
  - `evaluate_bphn_doctrine` (Uji 6 dimensi BPHN Kemenkumham)
* **Model-Size Aware Pruning:** Membatasi katalog tools maksimal **2–3 perkakas** untuk model kelas 7B/8B agar terhindar dari *context pollution*.

### B. Pydantic JSON-RPC 2.0 Adapter (`pydantic_adapter.py`)
* Menggunakan skema Pydantic v2 (`LookupStaffArgs`, `SearchRegulationArgs`, dll.) untuk memvalidasi argumen yang diproduksi oleh model.
* Melakukan pemulihan otomatis jika model mengembalikan string mentah (*raw string recovery*).
* Membungkus panggilan ke dalam spesifikasi standar JSON-RPC 2.0:
  ```json
  {
    "jsonrpc": "2.0",
    "method": "tools/call",
    "params": {
      "name": "lookup_bangda_staff",
      "arguments": {"query": "Lady Diana"}
    },
    "id": "call_a1b2c3d4"
  }
  ```

### C. Tool Timeout Guard & Circuit Breaker (`timeout_guard.py`)
* **Batas Waktu Ketat:**
  - `lookup_bangda_staff`: 4.0 detik
  - `search_regulation_knowledge`: 6.0 detik
  - `search_web_realtime`: 5.0 detik
  - `evaluate_bphn_doctrine`: 6.0 detik
* **Status Transisi Sirkuit:**
  - `CLOSED`: Normal, seluruh panggilan dieksekusi.
  - `OPEN`: Terpicu setelah 2 kegagalan berturut-turut. Permintaan langsung dialihkan ke cache data statis terverifikasi (tanpa membebani downstream).
  - `HALF_OPEN`: Uji coba pemulihan otomatis setelah *recovery timeout* (30 detik).
* **Static Fallback Snapshot:** Menyimpan data terverifikasi (SK Pejabat Bangda 2026, ringkasan PP 1/2026, PP 2/2026, doktrin BPHN).

### D. Visual Keep-Alive (`typing_indicator.py`)
* Mengirimkan sinyal pembaruan status kehadiran (*presence update*) `composing` secara asinkron setiap 4 detik ke bot WhatsApp Baileys.
* Menjamin pengguna melihat status *"Sedang mengetik..."* selama kueri berat dieksekusi, sehingga terhindar dari kesan bot macet.

---

## 📊 4. Telemetri & Prometheus Metrics

AI Orchestrator mengekspos endpoint telemetri Prometheus di `GET /metrics` (Port 8001):

```text
# HELP satria_circuit_breaker_state Current state of the circuit breaker (0=CLOSED, 1=HALF_OPEN, 2=OPEN)
# TYPE satria_circuit_breaker_state gauge
satria_circuit_breaker_state{tool="evaluate_bphn_doctrine"} 0
satria_circuit_breaker_state{tool="lookup_bangda_staff"} 0
satria_circuit_breaker_state{tool="search_regulation_knowledge"} 0
satria_circuit_breaker_state{tool="search_web_realtime"} 0
satria_circuit_breaker_state{tool="send_whatsapp_message"} 0

# HELP satria_circuit_breaker_failure_count Consecutive failure count per tool
# TYPE satria_circuit_breaker_failure_count gauge
satria_circuit_breaker_failure_count{tool="lookup_bangda_staff"} 0

# HELP satria_circuit_breaker_open_duration_seconds Number of seconds the circuit has been continuously OPEN
# TYPE satria_circuit_breaker_open_duration_seconds gauge
satria_circuit_breaker_open_duration_seconds{tool="lookup_bangda_staff"} 0.0

# HELP satria_tool_execution_total Total invocations of SATRIA tools partitioned by status
# TYPE satria_tool_execution_total counter
satria_tool_execution_total{tool="lookup_bangda_staff",status="success"} 136
satria_tool_execution_total{tool="search_regulation_knowledge",status="success"} 93

# HELP satria_tool_execution_duration_seconds Last observed execution latency in seconds
# TYPE satria_tool_execution_duration_seconds gauge
satria_tool_execution_duration_seconds{tool="lookup_bangda_staff"} 0.016
```

### Konfigurasi Prometheus Scrape (`prometheus.yml`)
```yaml
scrape_configs:
  - job_name: 'satria_ai_orchestrator'
    scrape_interval: 15s
    static_configs:
      - targets: ['127.0.0.1:8001']
```

---

## 🚨 5. Alerting Engine (Circuit OPEN > 5 Menit)

Berkas konfigurasi alerting terdaftar di [`config/prometheus/satria_circuit_breaker.rules.yml`](file:///home/aseps/MCP/config/prometheus/satria_circuit_breaker.rules.yml):

```yaml
groups:
  - name: satria_circuit_breaker_alerts
    rules:
      - alert: SatriaCircuitBreakerOpenLong
        expr: satria_circuit_breaker_open_duration_seconds > 300
        for: 1m
        labels:
          severity: critical
          tier: satria_whatsapp
        annotations:
          summary: "Circuit breaker for tool '{{ $labels.tool }}' has been OPEN > 5 minutes"
          description: "Layanan downstream perkakas {{ $labels.tool }} mengalami gangguan persisten."
```

---

## 🧪 6. Hasil Pengujian Beban (Load Test Benchmark)

Pengujian beban konkurensi tinggi dijalankan via [`tests/load_test_satria_adapter.py`](file:///home/aseps/MCP/tests/load_test_satria_adapter.py):

| Metrik | Hasil Pengujian | Keterangan |
| :--- | :---: | :--- |
| **Total Permintaan** | **120 requests** | Simulasi ragam kueri (Staff, Regulasi, Doktrin) |
| **Konkurensi Serentak** | **100 workers** | Diuji secara simultan via `asyncio.gather` |
| **Tingkat Keberhasilan** | **100.0% (120/120)** | Zero unhandled exceptions / zero zombie tasks |
| **Total Waktu Pengujian** | **11.34 detik** | Kecepatan penuntasan seluruh antrean |
| **Throughput (RPS)** | **10.59 req/detik** | Throughput efektif pipeline adapter |
| **Latensi P50 (Median)** | **7.94 detik** | Termasuk waktu inferensi penalaran OpenAI |
| **Latensi P95** | **9.96 detik** | Di bawah batas toleransi timeout WhatsApp |
| **Status Circuit Breaker** | **0 (CLOSED)** | Sirkuit stabil, tidak ada eskalasi kegagalan |

---

## 🧠 7. Mekanisme Self-Learning Berkelanjutan (`self_learning_engine.py`)

Interaksi harian pengguna WhatsApp dijadikan umpan balik (*real-world feedback loop*) untuk evolusi mandiri sistem tanpa perlu pelatihan ulang (*retraining*) model fondasi yang mahal.

### A. Alur Pencatatan Asinkron (`interaction_logger.py`)
Setiap interaksi dicatat ke direktori `storage/admin_data/satria_interactions/interactions_YYYYMMDD.jsonl` mencakup:
* Identitas pemohon terverifikasi & waktu kejadian
* Teks masukan & hasil klasifikasi intent (termasuk nilai *confidence*)
* Flag *Fast-Path* & perkakas yang dipanggil
* Latensi pemrosesan (`response_time_ms` dan `tool_latency_sec`)
* Status eksekusi (*success*, *fallback*, atau *timeout*)
* Status sirkuit *circuit breaker* saat pemrosesan

### B. Auto-Tuning Timeout Berbasis P95 Empiris
* `SelfLearningEngine` mengagregasi latensi riil per perkakas selama 7 hari.
* Jika latensi persentil ke-95 (P95) melampaui **80%** dari batas timeout saat ini, batas timeout otomatis disesuaikan (*buffer* 25% tambahan, dibatasi maksimal 10.0 detik) agar tidak memicu fallback palsu saat beban jaringan tinggi.

### C. Optimasi Bobot Tool Selector
* Perkakas yang memiliki rasio keberhasilan $\ge 90\%$ secara otomatis dinaikkan prioritasnya di katalog `SatriaToolSelector`.
* Perkakas yang sering mengalami kegagalan atau tidak terpakai diturunkan bobotnya guna mencegah *tool-bloat*.

---

## 🛠️ 8. Penanganan Permintaan Non-Pelayanan (`non_service_handler.py`)

Permintaan yang berada di luar substansi perancangan PUU dan kepegawaian Bangda dipilah secara otomatis menjadi 6 kategori strategis:

| Kategori | Pola Masukan Pengguna | Tindakan Sistem & Registrasi Tiket |
| :--- | :--- | :--- |
| **`TECHNICAL_FEEDBACK`** | Laporan bug, bot lambat, loading terus, crash | Menerbitkan tiket `ISSUE-2026-XXXX`, mencatat tingkat *severity*, menyimpan ke `storage/admin_data/satria_backlog/technical_issues.json`. |
| **`FEATURE_REQUEST`** | Usulan modul baru, saran ekspor Excel, ide integrasi TTE | Menerbitkan tiket `FEAT-2026-XXXX`, auto-upvote jika usulan serupa telah ada, menyimpan ke `product_backlog.json`. |
| **`DATA_CORRECTION`** | Koreksi pejabat mutasi, salah nama/jabatan, SK baru | Menerbitkan tiket `CORR-2026-XXXX`, mengarsipkan ke `pending_data_corrections.json` untuk verifikasi administrator. |
| **`SYSTEM_QUESTION`** | *"Apa itu SATRIA?"*, *"Teknologi apa yang dipakai?"* | Menjelaskan peran Fungsional Ahli Madya, protokol MCP Anthropic, dan contoh kueri siap pakai. |
| **`COMPLAINT`** | Keluhan rasa tidak puas, jawaban kurang pas | Menjawab dengan permohonan maaf diplomatis berempati, mencatat `COMP-2026-XXXX` ke log feedback untuk audit kualitas. |
| **`OUT_OF_SCOPE`** | Permintaan resep masakan, zodiak, curhat pribadi | Penolakan santun (*soft redirection*) menegaskan fokus tugas kedinasan Ditjen Bangda. |

---

## 🔒 9. Kepatuhan Privasi Data & PII Masking (`pii_sanitizer.py`)

Sebagai asisten kementerian yang berinteraksi langsung dengan ASN dan pejabat daerah, SATRIA mengimplementasikan kepatuhan **UU Perlindungan Data Pribadi (UU PDP No. 27/2022)**:
* **Nomor WhatsApp:** Disensor otomatis (`+6285717223889` $\rightarrow$ `+62857****3889`) sebelum dicatat ke berkas log JSONL.
* **Nama Pejabat:** Disensor dengan mempertahankan inisial nama depan dan gelar (`Asep Safrudin, S.Kom` $\rightarrow$ `A*** S*******, S.Kom`).
* **Deteksi Otomatis dalam Teks Bebas:** Regex pattern mendeteksi kemunculan NIK 16 digit, alamat email, atau nomor HP di dalam pesan kueri dan menyensornya sebelum log disimpan.

---

## 🎯 10. Eval-Driven Development & Golden Dataset Benchmark (`run_golden_evaluation.py`)

Untuk mencegah regresi mutu pada setiap pembaruan sistem (*regression prevention*), dibangun suite benchmark baku berbasis **Golden Dataset (50 Skenario Kanonikal)**:

| Metrik Evaluasi | Hasil Benchmark Riil | Keterangan & Standar Mutu |
| :--- | :---: | :--- |
| **Total Skenario Uji** | **50 Test Cases** | Kepegawaian SK 2026, PP 1/2026, BPHN, dan 6 Kategori Non-Service |
| **Tingkat Kelulusan Keseluruhan** | **92.0% (46/50)** | Target minimum $\ge 80.0\%$ |
| **Akurasi Deteksi Non-Service** | **100.0% (24/24)** | Memilah bug report, feature request, complaint, dsb. tanpa cela |
| **Akurasi Service Domain Gate** | **100.0% (26/26)** | Zero false rejection pada pertanyaan regulasi Ditjen Bangda |
| **Akurasi Klasifikasi Intent** | **92.31% (24/26)** | Ketepatan mapping ke perkakas MCP spesifik |
| **Akurasi Trigger Fast-Path** | **92.31% (24/26)** | Membedakan kueri spesifik cepat vs kueri penalaran mendalam |
| **Tool Selection Avg Recall** | **100.0%** | Seluruh perkakas yang wajib dipanggil terangkum dalam prompt |
| **Rata-rata Latensi Adapter** | **0.49 ms** | Eksekusi normalisasi, klasifikasi, dan routing < 1 milidetik |
| **Latensi P95 Adapter** | **0.65 ms** | Sangat ringan, tidak membebani performa inferensi AI |

Laporan evaluasi resmi otomatis diarsipkan ke: `storage/reports/golden_evaluation_report_YYYYMMDD_HHMMSS.json`.

---

## 🗄️ 11. Manajemen Sesi Multi-Turn & State Tracking (`session_manager.py`)

Untuk mengatasi keterbatasan percakapan tunggal (*stateless*), SATRIA mengimplementasikan penyimpanan sesi dan giliran dialog interaktif:
* **Penyimpanan Terisolasi (Rule #4):** Basis data SQLite persisten di `storage/admin_data/sessions.db` menggunakan mode WAL (*Write-Ahead Logging*) untuk konkurensi tinggi.
* **Sliding Window Context:** Menginjeksi hingga 6 giliran percakapan terakhir (`user` dan `assistant`) secara dinamis ke dalam messages OpenAI sehingga bot memahami kata ganti (*anaphora/pronoun resolution*) seperti *"Berapa nomor kontaknya?"* atau *"Bagaimana pasal selanjutnya?"*.
* **State Machine & TTL:** Melacak status dialog (`IDLE`, `IN_CONVERSATION`, `AWAITING_CONFIRMATION`) dan otomatis membersihkan sesi kadaluarsa lebih dari 1 jam (TTL 3600 detik).

---

## 📊 12. Observabilitas Mendalam: Token, Biaya, & Latensi (`deep_tracer.py`)

Setiap interaksi dicatat rincian metriknya secara mendalam ke dalam file log JSONL persisten:
* **Token Tracking & Cost Estimation:**
  * Menghitung `prompt_tokens`, `completion_tokens`, dan `total_tokens` dari respon OpenAI.
  * Menghitung estimasi biaya riil (USD dan IDR berbasis tarif resmi `gpt-4o-mini`: \$0.150/1M input, \$0.600/1M output, kurs Rp 16.000).
* **Latency Breakdown per Komponen:**
  * `classification_ms`: durasi normalisasi teks & klasifikasi intent.
  * `retrieval_ms`: durasi eksekusi perkakas MCP / database kepegawaian.
  * `llm_inference_ms`: durasi penalaran model generatif OpenAI.
  * `total_response_ms`: total waktu dari pesan masuk hingga balasan siap dikirim.

---

## 📋 13. Daftar Berkas Terkait

- [`core/mcp-unified/integrations/whatsapp/session_manager.py`](file:///home/aseps/MCP/core/mcp-unified/integrations/whatsapp/session_manager.py)
- [`core/mcp-unified/integrations/whatsapp/deep_tracer.py`](file:///home/aseps/MCP/core/mcp-unified/integrations/whatsapp/deep_tracer.py)
- [`core/mcp-unified/integrations/whatsapp/timeout_guard.py`](file:///home/aseps/MCP/core/mcp-unified/integrations/whatsapp/timeout_guard.py)
- [`core/mcp-unified/integrations/whatsapp/typing_indicator.py`](file:///home/aseps/MCP/core/mcp-unified/integrations/whatsapp/typing_indicator.py)
- [`core/mcp-unified/integrations/whatsapp/tool_selector.py`](file:///home/aseps/MCP/core/mcp-unified/integrations/whatsapp/tool_selector.py)
- [`core/mcp-unified/integrations/whatsapp/pydantic_adapter.py`](file:///home/aseps/MCP/core/mcp-unified/integrations/whatsapp/pydantic_adapter.py)
- [`core/mcp-unified/integrations/whatsapp/non_service_handler.py`](file:///home/aseps/MCP/core/mcp-unified/integrations/whatsapp/non_service_handler.py)
- [`core/mcp-unified/integrations/whatsapp/interaction_logger.py`](file:///home/aseps/MCP/core/mcp-unified/integrations/whatsapp/interaction_logger.py)
- [`core/mcp-unified/integrations/whatsapp/self_learning_engine.py`](file:///home/aseps/MCP/core/mcp-unified/integrations/whatsapp/self_learning_engine.py)
- [`core/mcp-unified/integrations/whatsapp/pii_sanitizer.py`](file:///home/aseps/MCP/core/mcp-unified/integrations/whatsapp/pii_sanitizer.py)
- [`core/mcp-unified/integrations/whatsapp/legal_madya_handler.py`](file:///home/aseps/MCP/core/mcp-unified/integrations/whatsapp/legal_madya_handler.py)
- [`services/ai-orchestrator/main.py`](file:///home/aseps/MCP/services/ai-orchestrator/main.py)
- [`config/prometheus/satria_circuit_breaker.rules.yml`](file:///home/aseps/MCP/config/prometheus/satria_circuit_breaker.rules.yml)
- [`tests/data/golden_eval_dataset.json`](file:///home/aseps/MCP/tests/data/golden_eval_dataset.json)
- [`tests/run_golden_evaluation.py`](file:///home/aseps/MCP/tests/run_golden_evaluation.py)
- [`tests/test_multi_turn_and_observability.py`](file:///home/aseps/MCP/tests/test_multi_turn_and_observability.py)
- [`tests/test_satria_adapter_pipeline.py`](file:///home/aseps/MCP/tests/test_satria_adapter_pipeline.py)
- [`tests/load_test_satria_adapter.py`](file:///home/aseps/MCP/tests/load_test_satria_adapter.py)
- [`tests/test_self_learning_and_non_service.py`](file:///home/aseps/MCP/tests/test_self_learning_and_non_service.py)
