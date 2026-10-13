---
name: runpod-manager
description: "Arsitektur, panduan operasional, dan referensi tools MCP untuk mengelola dan memicu komputasi GPU / Serverless di RunPod (OCR Worker, vLLM / LLM inferensi, dan batch AI job)."
---

# RunPod Manager & Serverless GPU Compute Protocol

Skill ini memberikan panduan komprehensif bagi seluruh AI Agent untuk mengelola, mengeksekusi job, memeriksa status kesehatan endpoint, dan memanfaatkan worker GPU di **RunPod Serverless** secara deterministik dan terstandarisasi melalui perkakas MCP Unified.

---

## 🏗️ 1. Arsitektur Komputasi RunPod di MCP Unified

RunPod digunakan sebagai akselerator GPU eksternal untuk pekerjaan *heavy compute* yang tidak efisien atau terlalu berat jika dijalankan pada CPU lokal.

```
                    ┌───────────────────────────────┐
                    │   AI Agent / MCP Client       │
                    │ (Antigravity / Cline / Script)│
                    └───────────────┬───────────────┘
                                    │ Tool Call
                                    ▼
                    ┌───────────────────────────────┐
                    │  MCP Unified: runpod_tools    │
                    │  (client.py & tools.py)       │
                    └───────────────┬───────────────┘
                                    │ HTTPS REST v2
                                    ▼
                    ┌───────────────────────────────┐
                    │   RunPod Serverless Gateway   │
                    │   (https://api.runpod.ai/v2)  │
                    └───────┬───────────────┬───────┘
                            │               │
            ┌───────────────▼──┐         ┌──▼──────────────┐
            │  OCR Worker GPU  │         │ Custom GPU Pod  │
            │ (s1dfdtqol2p7ix) │         │ (vLLM / PyTorch)│
            │ EasyOCR + Parser │         │                 │
            └──────────────────┘         └─────────────────┘
```

---

## 🛠️ 2. Daftar Tools MCP RunPod (Siap Dipanggil)

Semua tools berikut terdaftar secara otomatis di `mcp-unified` dan dapat dipanggil langsung oleh agen manapun:

### 1. `runpod_check_health`
Memeriksa status kesehatan endpoint RunPod, jumlah worker aktif (`ready`, `idle`, `running`), serta antrian job.
* **Parameter:**
  * `endpoint_id` *(string, opsional)*: ID endpoint (default: `RUNPOD_ENDPOINT_ID`).
  * `api_key` *(string, opsional)*: Kunci API RunPod (default: dari env).
* **Contoh Output:**
  ```json
  {
    "success": true,
    "endpoint_id": "s1dfdtqol2p7ix",
    "workers_ready": 3,
    "workers_idle": 3,
    "workers_running": 0,
    "health": {
      "jobs": { "completed": 20, "failed": 0, "inProgress": 0, "inQueue": 0 }
    }
  }
  ```

---

### 2. `runpod_run_job`
Mengirimkan beban kerja (payload) ke worker GPU Serverless.
* **Parameter:**
  * `input_payload` *(string / object, WAJIB)*: Data JSON atau payload masukan yang dibutuhkan oleh handler worker.
  * `endpoint_id` *(string, opsional)*: ID endpoint target.
  * `sync` *(boolean, default: false)*: Jika `true`, fungsi akan menunggu hingga eksekusi selesai dan langsung mengembalikan output. Jika `false`, mengembalikan `job_id` untuk dipantau secara asinkron.
  * `timeout_seconds` *(integer, default: 120)*: Waktu maksimal menunggu respon jika `sync=true`.
* **Contoh Pemanggilan:**
  ```python
  # Async submission
  result = await runpod_run_job(
      input_payload={"prompt": "Analisis dokumen X"},
      endpoint_id="s1dfdtqol2p7ix",
      sync=False
  )
  ```

---

### 3. `runpod_get_job_status`
Memeriksa perkembangan status job dan mengambil output hasil komputasi.
* **Parameter:**
  * `job_id` *(string, WAJIB)*: ID job yang diperoleh dari `runpod_run_job`.
  * `endpoint_id` *(string, opsional)*: ID endpoint target.
* **Status yang Didukung:** `IN_QUEUE`, `IN_PROGRESS`, `COMPLETED`, `FAILED`, `CANCELLED`.

---

### 4. `runpod_cancel_job`
Membatalkan job yang sedang antri atau berjalan di RunPod untuk menghemat biaya komputasi.
* **Parameter:**
  * `job_id` *(string, WAJIB)*: ID job yang ingin dihentikan.
  * `endpoint_id` *(string, opsional)*: ID endpoint target.

---

### 5. `runpod_ocr_process`
Tool tingkat tinggi (*high-level convenience*) khusus ekstraksi OCR dokumen (BKK / ADD / Dokumen Desa / Surat Masuk).
* **Parameter:**
  * `image_base64` *(string, opsional)*: String base64 gambar target.
  * `file_path` *(string, opsional)*: Path lokal ke file gambar (PNG/JPG/PDF). File akan dibaca dan dienkode ke base64 secara otomatis.
  * `endpoint_id` *(string, opsional)*: Default ke worker OCR (`s1dfdtqol2p7ix`).
  * `namespace` *(string, default: "default")*: Namespace penyimpanan memory LTM.
  * `save_to_memory` *(boolean, default: true)*: Menyimpan otomatis ringkasan hasil ke LTM PostgreSQL/pgvector.
* **Contoh Pemanggilan:**
  ```python
  result = await runpod_ocr_process(
      file_path="/home/aseps/MCP/storage/sample_surat.png",
      namespace="korespondensi"
  )
  ```

### 6. `runpod_process_heavy_document` (Heavy-Duty Multi-Page PDF Engine)
Tool khusus untuk memproses dokumen PDF berukuran besar / ratusan halaman (100–500+ halaman) dengan arsitektur **Fast Triage & Parallel RunPod GPU Batching**.
* **Parameter:**
  * `file_path` *(string, WAJIB)*: Path absolut ke file PDF lokal (e.g. `/home/aseps/MCP/storage/uu_23_2014.pdf`).
  * `chunk_size` *(integer, default: 15)*: Jumlah halaman per batch/chunk.
  * `max_concurrent` *(integer, default: 4)*: Jumlah worker GPU yang dipanggil paralel.
  * `timeout_per_chunk` *(integer, default: 180)*: Waktu batas per chunk (detik).
  * `namespace` *(string, default: "default")*: Namespace penyimpanan LTM.
  * `save_to_memory` *(boolean, default: true)*: Menyimpan otomatis dokumen Markdown lengkap ke LTM.
* **Cara Kerja:**
  1. *Fast Triage:* Memeriksa seluruh halaman via PyMuPDF dalam 0.02 detik/halaman. Halaman bertipe teks digital diekstrak langsung secara instan tanpa beban GPU.
  2. *Chunking & Parallel GPU:* Halaman scan/gambar diiris per 15 halaman dan dikirim secara paralel ke cluster worker RunPod GPU.
  3. *Sequential Stitching:* Menyatukan teks digital + hasil OCR GPU ke dalam satu berkas Markdown yang rapi dengan nomor halaman terurut.
* **Contoh Pemanggilan:**
  ```python
  result = await runpod_process_heavy_document(
      file_path="/home/aseps/MCP/storage/dokumen_naskah_akademik_200_hal.pdf",
      chunk_size=15,
      max_concurrent=4,
      namespace="legal_regulations"
  )
  ```

---

## 🔑 3. Konfigurasi Environment Variable

Semua kredensial dan konfigurasi tersimpan secara tersentralisasi di `config/env/.env.cloud` (tanpa hardcode di kode):

| Variabel | Deskripsi | Nilai (di `config/env/.env.cloud`) |
|---|---|---|
| `RUNPOD_API_KEY` | API Key **REST, endpoint-scoped** ke OCR (`s1dfdtqol2p7ix`) — TIDAK bisa akses/manage endpoint lain | `rpa_****` (REST OCR saja) |
| `RUNPOD_VLLM_API_KEY` | API Key **account-level** — akses REST + **GraphQL manage SEMUA endpoint** (OCR + vLLM). Wajib untuk provisioning (§6) | `rpa_****` (account-level) |
| `RUNPOD_ENDPOINT_ID` | Default Endpoint Serverless ID | `s1dfdtqol2p7ix` |
| `RUNPOD_OCR_ENDPOINT_ID` | Worker OCR (EasyOCR GPU) — healthy | `s1dfdtqol2p7ix` |
| `RUNPOD_HEAVY_OCR_ENDPOINT_ID` | Heavy-Duty Multi-Page Surya OCR | *(disabled 2026-10-13 — `lhpduw3m4ro1w1` 404 stale, dikomentari)* |
| `RUNPOD_VLLM_VISION_ENDPOINT_ID` | vLLM Vision (Qwen2.5-VL, kritik visual) — on-demand scale-to-zero | `qi2tml56v6cf1p` |
| `RUNPOD_VLLM_MODEL` | Model vLLM vision | `qwen/qwen2.5-vl-7b-instruct` |
| `RUNPOD_VLLM_TEXT_ENDPOINT_ID` | vLLM teks (strong model, reasoning) — OpenAI-compat path | `m1arai9rnwwau7` |
| `RUNPOD_VLLM_TEXT_MODEL` | Model vLLM teks | `huihui-ai/deepseek-r1-distill-qwen-14b-abliterated` |


---

## 🚦 4. SOP & Guardrails Operasional Agen

Sebelum mengeksekusi job ke RunPod, patuhi SOP berikut:

1. **Health Check Pra-Eksekusi:**
   * Panggil `runpod_check_health` terlebih dahulu untuk memastikan endpoint tidak mengalami *cold-start outage* atau kehabisan worker.
2. **Sync vs Async Strategy:**
   * Untuk request interaktif cepat (<30 detik / single image): Gunakan `sync=True`.
   * Untuk batch banyak dokumen (>5 halaman atau PDF tebal): Gunakan `sync=False`, kumpulkan semua `job_id`, lalu lakukan polling periodik dengan `runpod_get_job_status`.
3. **Storage & Memory Isolation:**
   * Pastikan output hasil ekstraksi disimpan dengan menyetel `namespace` yang sesuai (misal: `korespondensi` atau `dashtu_supd_ii`). Dilarang membiarkan namespace `default` pada operasi produksi.
4. **Pencegahan Beban Biaya (*Cost Protection*):**
   * Jika job mengalami status `IN_QUEUE` lebih dari 120 detik tanpa ada worker yang mengambil, lakukan pembatalan dengan `runpod_cancel_job` dan alihkan fallback ke engine lokal (DocTR HTTP service port 8090 atau OpenDataLoader).

---

## 🧪 5. Skrip Pengujian Cepat (CLI Test)

Untuk memverifikasi integrasi RunPod dari command line:

```bash
# Jalankan test runner RunPod
PYTHONPATH=core/mcp-unified:.:workspace/korespondensi-server \
  .venv/bin/python -c "
import asyncio
from scripts.load_env import load_env
load_env()
from integrations.runpod import runpod_check_health

asyncio.run(runpod_check_health())
"
```

---

## 🛠️ 6. Provisioning & Manajemen Endpoint (GraphQL)

Endpoint serverless di-manage via **GraphQL** (bukan REST). WAJIB pakai **API key account-level** (`RUNPOD_VLLM_API_KEY`); key endpoint-scoped (`RUNPOD_API_KEY`) hanya REST OCR dan tidak bisa GraphQL.

### Endpoint & Auth (sering salah)
- **URL:** `https://api.runpod.io/graphql?api_key=<KEY>` — host `.io` (BUKAN `api.runpod.ai`), auth via **query param `?api_key=`** (BUKAN `Authorization: Bearer`). `api.runpod.ai/graphql` → 404; key endpoint-scoped → 401/403.

### Worker states (`workersMin` / `workersMax`)
| Config | Arti | Biaya |
|---|---|---|
| `workersMin:0, workersMax:0` | **Paused** — job ditolak `409 ENDPOINT_PAUSED` | 0 (idle) |
| `workersMin:0, workersMax:N` | **Scale-to-zero on-demand** — provision saat ada job (cold start ~15s), turun ke 0 saat idle | per-job |
| `workersMin:1, workersMax:N` | **Warm** — ≥1 worker selalu on, respon instan | idle GPU berjalan |

### Cek status worker (REST)
```bash
curl -s -H "Authorization: Bearer $RUNPOD_VLLM_API_KEY" \
  "https://api.runpod.ai/v2/<ENDPOINT_ID>/health"
# workers: {idle, ready, running} — ready:0 = paused/tak ada worker
```

### Provision / resume worker (GraphQL `saveEndpoint`)
```bash
# 1 worker on-demand (scale-to-zero saat idle) — aman & hemat
curl -s -X POST "https://api.runpod.io/graphql?api_key=$RUNPOD_VLLM_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"query":"mutation { saveEndpoint(input: { id: \"<ENDPOINT_ID>\", gpuIds: \"<GPU>\", name: \"<NAME>\", templateId: \"<TMPL>\", workersMin: 0, workersMax: 1 }) { id workersMin workersMax } }"}'
```
Ambil `gpuIds`/`name`/`templateId` dari query read-only:
```bash
curl -s -X POST "https://api.runpod.io/graphql?api_key=$RUNPOD_VLLM_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"query":"{ myself { endpoints { id name gpuIds templateId workersMin workersMax } } }"}'
```
`saveEndpoint` modify = **patch** (field yang tak disebut tetap). **Pause penuh (stop biaya):** `workersMin:0, workersMax:0`.

### Catatan operasional
- Setelah `saveEndpoint`, worker cold-start (~15s bila image/model ter-cache; bisa menit untuk model besar). Poll `/health` sampai `ready≥1`.
- Endpoint vision `qi2tml56v6cf1p` (Qwen2.5-VL) diset **scale-to-zero on-demand** (`workersMin:0, workersMax:1`) — provision saat ada job vision, tanpa biaya idle.
- Ref: https://docs.runpod.io/sdks/graphql/manage-endpoints
