# 03-openhands-work-standard.md — Standar Kerja OpenHands (IDE Agent)

> Protokol delegasi dan eksekusi tugas coding menggunakan OpenHands di ekosistem MCP Unified.

---

## 📌 Overview
OpenHands ditetapkan sebagai **Standard Operating Procedure (SOP)** utama bagi seluruh AI Agent (IDE-based) untuk menjalankan tugas coding yang bersifat non-trivial (pembuatan fitur, refaktorisasi besar, scaffolding project).

Tujuan penggunaan OpenHands:
1. **Isolasi (Sandbox)**: Menjalankan kode di lingkungan terisolasi untuk keamanan.
2. **Otonomi**: Agen dapat melakukan trial-and-error secara mandiri.
3. **Observability**: Log dan status tugas dapat dipantau secara real-time via MCP.
4. **Audit Trail**: Setiap perubahan terekam dalam task history OpenHands.

---

## 🛠️ Protokol Delegasi

### 1. Kriteria Delegasi (Kapan menggunakan OpenHands?)
Gunakan OpenHands jika tugas memenuhi salah satu kriteria berikut:
- Memerlukan perubahan pada >3 file secara bersamaan.
- Memerlukan instalasi dependency baru atau konfigurasi environment.
- Memerlukan penulisan dan pengujian (test-driven development).
- Tugas bersifat otonom (misal: "Buat fitur CRUD untuk modul X").

### 2. Alur Kerja (The 4-Step Workflow)

#### A. Planning (Intelligence Layer)
Agent IDE **wajib** membuat rencana awal menggunakan tool `create_plan` sebelum delegasi.
> Output: ID Rencana atau daftar langkah teknis.

#### B. Submission (Execution Layer)
Gunakan tool `run_coding_task` dengan menyertakan context yang cukup:
```json
{
  "instruction": "Implementasi fitur X sesuai plan...",
  "workspace_path": "/home/aseps/MCP/target-project",
  "task_id": "TASK-NNN (3 digit zero-padded, mis. TASK-001, TASK-042)"

}
```

#### C. Monitoring (Observability Layer)
Selama OpenHands bekerja, Agent IDE memantau melalui resource MCP:
- `mcp://openhands/task/{id}/logs` — Untuk melihat output terminal.
- `mcp://openhands/task/{id}/status` — Untuk melihat file yang diubah dan status penyelesaian.

#### D. Verification & Merge
Setelah OpenHands selesai:
1. Lakukan audit pada file yang diubah.
2. Jalankan pengujian lokal jika perlu.
3. Simpan pengalaman sukses ke LTM via `save_plan_experience`.

---

## 🛡️ Kebijakan Keamanan & Integritas

1. **No Root Residue**: OpenHands harus memastikan tidak ada file `.log` atau `.tmp` tertinggal di root project setelah selesai.
2. **Linting First**: Kode yang dihasilkan harus lolos pemeriksaan linting (jika dikonfigurasi).
3. **Documentation Sync**: Jika merubah logika, dokumentasi terkait (README/docs) wajib diupdate.

---

## 📊 Matrix Akses Resource

| Resource URI | Kegunaan | Frekuensi Cek |
|--------------|----------|---------------|
| `mcp://openhands/task/active` | List task yang sedang berjalan | Start/Poll |
| `mcp://openhands/task/{id}/logs` | Debugging real-time | Saat error/stuck |
| `mcp://openhands/task/{id}/status` | Validasi output final | Saat finish |

---

*Versi: 1.0 | Terakhir Diperbarui: 2026-04-28*
