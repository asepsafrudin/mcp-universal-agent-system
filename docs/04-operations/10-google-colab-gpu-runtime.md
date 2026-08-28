# Panduan Operasional: Google Colab Remote GPU Runtime (Hybrid Inference)

Dokumen ini menjelaskan prosedur menjalankan dan menghubungkan **Google Colab GPU (Nvidia T4/A100)** sebagai *remote inference engine* untuk **MCP Unified** dan **Serena** di lingkungan lokal WSL2.

---

## 1. Konsep Arsitektur Hybrid

| Lapisan | Lingkungan | Komponen / Tugas |
| :--- | :--- | :--- |
| **Control Plane** | **Local WSL2** | MCP Unified core, Serena (LSP & AST code indexing), PostgreSQL/SQLite database, integrasi WhatsApp & IDE. |
| **Inference Plane** | **Google Colab** | Ollama daemon, CUDA GPU acceleration, Model LLM (Qwen 2.5 Coder 7B), Embeddings (`nomic-embed-text`, `all-minilm`). |
| **Bridge Layer** | **Internet** | Cloudflare Quick Tunnel (`*.trycloudflare.com`) dengan enkripsi HTTPS/TLS. |

---

## 2. Cara Menjalankan Sesi Colab (Langkah demi Langkah)

### Langkah 1: Buka & Upload Notebook
1. Buka browser dan akses [Google Colab](https://colab.research.google.com).
2. Pilih **Upload Notebook** dan unggah file:
   `deployments/colab/mcp_gpu_runtime.ipynb` (atau simpan di Google Drive Anda).
3. Pastikan Hardware Accelerator aktif:
   **Runtime** ➔ **Change runtime type** ➔ Pilih **T4 GPU** ➔ Klik **Save**.

### Langkah 2: Jalankan Semua Cell (Run All)
1. Klik **Runtime** ➔ **Run all** (atau tekan `Ctrl + F9`).
2. Izinkan koneksi Google Drive saat diminta (*Mount Google Drive*).  
   *(Catatan: Model weights akan otomatis tersimpan di folder Drive `mcp_colab_models` sehingga proses load berikutnya hanya butuh 1-2 detik tanpa download ulang).*
3. Tunggu hingga Cell #6 mencetak URL tunnel Cloudflare, contoh:
   ```
   ======================================================================
   🎉 TUNNEL AKTIF: https://bright-galaxy-abc.trycloudflare.com
   ======================================================================
   ```

---

## 3. Menghubungkan ke WSL2 (Quick Switch)

Di terminal WSL2 lokal, jalankan skrip switcher dengan menyertakan URL tunnel tersebut:

```bash
# Mengaktifkan mode Colab
python3 scripts/switch_runtime_mode.py --mode colab --url https://bright-galaxy-abc.trycloudflare.com
```

Skrip ini akan:
1. Memverifikasi konektivitas dan latensi ke endpoint Colab.
2. Memeriksa ketersediaan model (`nomic-embed-text`, `qwen2.5-coder:7b`).
3. Mengupdate variabel `OLLAMA_URL` pada file `config/env/.env.ai`.

---

## 4. Memeriksa Status & Monitoring

### A. Cek Status Runtime
```bash
python3 scripts/switch_runtime_mode.py --status
```

### B. Menjalankan Heartbeat Checker
```bash
# Sekali cek
python3 services/colab-bridge/heartbeat.py --check-once

# Monitoring terus menerus di background
python3 services/colab-bridge/heartbeat.py --interval 60 &
```

---

## 5. Kembali ke Mode Lokal (Local WSL2)

Jika sesi Colab telah selesai atau Anda ingin kembali menggunakan Ollama CPU lokal:

```bash
python3 scripts/switch_runtime_mode.py --mode local
```

---

## 6. Troubleshooting & Best Practices

1. **Idle Timeout Colab (15–30 menit tanpa aktivitas):**
   - Notebook telah dilengkapi dengan cell Keep-Alive JavaScript (Cell #7) yang melakukan auto-ping.
   - Pastikan tab browser Google Colab tetap terbuka (tidak diminimalkan/di-close).
2. **Koneksi Terputus (Colab Disconnected):**
   - Jalankan kembali Notebook di Colab.
   - Karena model telah tersimpan di Google Drive, booting ulang hanya memakan waktu ~20–30 detik.
   - Copy URL baru dan jalankan kembali `switch_runtime_mode.py --mode colab --url <URL_BARU>`.
3. **Penyelarasan Model Embedding (PENTING):**
   - SQLite-vec menggunakan `nomic-embed-text` (**768 dimensi**).
   - PostgreSQL LTM menggunakan `all-minilm` (**384 dimensi**).
   - Pastikan kedua model ini sudah di-pull di Colab jika menggunakan mode hybrid database.

---

## 7. Panduan Konfigurasi Cloudflare Named Tunnel (Fixed Domain 100% Permanen)

Untuk membuat URL Colab **100% statis/permanen** sehingga tidak perlu mengganti URL di WSL2 setiap kali sesi Colab di-restart:

### A. Buat Cloudflare Tunnel di Cloudflare Dashboard
1. Buka [Cloudflare Zero Trust Dashboard](https://one.dash.cloudflare.com/) ➔ **Networks** ➔ **Tunnels**.
2. Klik **Add a tunnel** ➔ Pilih **Cloudflared** ➔ Beri nama (misal: `mcp-colab-gpu`).
3. Dapatkan **Tunnel Token** (berupa string base64 panjang).
4. Buat 2 Public Hostname di tunnel tersebut:
   * `ollama.domainanda.com` ➔ Service: `HTTP` `localhost:11434`
   * `serena.domainanda.com` ➔ Service: `HTTP` `localhost:8009`

### B. Masukkan Token ke Google Colab
Pilih salah satu cara penyimpanan token:
* **Cara 1 (Colab Secrets - Rekomendasi):** Buka icon 🔑 *Secrets* di bilah samping Colab ➔ Tambah secret `CLOUDFLARE_TUNNEL_TOKEN` dengan value token Anda ➔ Beri akses ke notebook.
* **Cara 2 (Google Drive Cache):** Buat file teks di:  
  `/content/drive/MyDrive/mcp_colab_models/cloudflare_tunnel_token.txt` dan paste token ke dalamnya.

### C. Jalankan Notebook di Colab
Saat cell tunnel dijalankan, notebook akan otomatis mendeteksi token dan mengaktifkan **Named Tunnel Mode**. Domain Anda (`https://ollama.domainanda.com`) langsung aktif dan terhubung permanen ke WSL2!

