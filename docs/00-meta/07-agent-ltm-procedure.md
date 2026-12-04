# Agent Long Term Memory (LTM) Procedure

> Prosedur standar bagi Cline Agent dan seluruh AI Agent di ekosistem MCP Unified untuk menyimpan, menyelaraskan, dan mengambil memori jangka panjang (LTM).

---

## 1. Tujuan

Dokumen ini menjelaskan langkah-langkah wajib agar pengalaman dan pengetahuan yang dihasilkan oleh Agent disimpan secara konsisten di:

- **PostgreSQL** (`mcp_knowledge.memories`) — canonical storage LTM
- **SQLite** (`memory_v2.db`) — active IDE native storage
- **Filesystem Snapshot** (`storage/admin_data/ltm_snapshots/`) — fallback dan bridge

## 2. Kapan Harus Membuat LTM

Buat LTM setelah salah satu kondisi berikut:

1. Tugas kompleks atau multi-step selesai.
2. Setup/konfigurasi penting yang akan dibutuhkan di session berikutnya.
3. Troubleshooting menghasilkan insight yang bisa digunakan kembali.
4. Selesai membuat, memperbaiki, atau mengintegrasikan tool/skill.

## 3. Alur Pembuatan LTM

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│ Distilasi       │ -> │ Simpan Snapshot    │ -> │ Sync ke DB      │
│ Pengalaman      │    │ JSON             │    │ (PostgreSQL/    │
│                 │    │                  │    │  SQLite)        │
└─────────────────┘    └──────────────────┘    └─────────────────┘
```

### 3.1 Distilasi Pengalaman

Jangan menyimpan chat mentah. Gunakan format JSON padat berikut:

```json
{
  "dense_content": "Ringkasan padat apa yang terjadi, mengapa, dan apa yang dipelajari.",
  "entities": ["tool", "file", "service", "namespace"],
  "facts": [
    "Fakta konkret 1 yang bisa diambil tindakan.",
    "Fakta konkret 2 yang bisa diambil tindakan."
  ],
  "outcome": "success|fail|in_progress"
}
```

### 3.2 Pilih Namespace

| Namespace | Kapan Digunakan |
|-----------|-------------------|
| `mcp_unified` | Untuk tugas infrastruktur/core MCP Unified. |
| `<nama-folder-proyek>` | Untuk tugas spesifik proyek, misal `korespondensi`, `dashtu_supd_ii`. |
| `shared_legal` | Regulasi/hukum lintas-agent. |
| `shared_admin` | Administrasi umum lintas-agent. |
| `shared_tech` | Teknis/infrastruktur lintas-agent. |
| `shared_general` | Informasi umum lintas-agent. |

**Larangan**: jangan gunakan `default` kecuali untuk testing sementara.

### 3.3 Simpan Snapshot File JSON

Snapshot WAJIB disimpan di:

```
storage/admin_data/ltm_snapshots/{namespace}_{timestamp}.json
```

Contoh:

```bash
storage/admin_data/ltm_snapshots/mcp_unified_2026_08_20_151012.json
```

Gunakan helper script:

```bash
/home/aseps/MCP/.venv/bin/python3 /home/aseps/MCP/scripts/create_ltm.py \
  --namespace mcp_unified \
  --key filesystem_index_setup_2026_08_20 \
  --title "Filesystem Index Setup" \
  --summary "Mengaktifkan filesystem index manager dan menjadwalkan indexing penuh."
```

## 4. Helper Script

Gunakan `scripts/create_ltm.py` untuk:

- Memastikan format JSON sesuai skema.
- Menghasilkan nama file sesuai konvensi.
- Menulis ke `storage/admin_data/ltm_snapshots/`.
- (Opsional) Mengirim ke `memory_save` jika database tersedia.

Contoh template JSON ada di `scripts/templates/ltm_template.json`.

## 5. Sinkronisasi ke Database

### 5.1 Manual

```bash
cd /home/aseps/MCP
/home/aseps/MCP/.venv/bin/python3 scripts/sync_ltm_to_postgres.py
```

### 5.2 Otomatis

Cron job `auto_sync_ltm.sh` berjalan setiap 5 menit:

```cron
*/5 * * * * /home/aseps/MCP/scripts/auto_sync_ltm.sh
```

## 6. Cegah Duplikasi

Sebelum menyimpan, jalankan pencarian:

```bash
/home/aseps/MCP/.venv/bin/python3 scripts/search_ltm.py --query "filesystem index"
```

Atau gunakan tool `memory_search`:

```python
memory_search(query="filesystem index setup", namespace="mcp_unified", limit=5)
```

### Akses Copilot melalui MCP modular

Konfigurasi Copilot di `.mcp.json` menjalankan `mcp-memory-server`. Server ini menyediakan dua backend berbeda:

- SQLite `memory_v2.db` untuk tool `memory_*`.
- PostgreSQL `mcp_knowledge` / pgvector untuk `ltm_search`, `ltm_stats`, dan `ltm_save`.

Tool LTM Copilot dibatasi ke namespace `shared_tech`. `ltm_save` hanya menambahkan memori baru; tool tidak menyediakan update atau delete PostgreSQL. Untuk tabel publik, gunakan urutan `db_list_tables` → `db_describe_table` → `db_select`. Pembacaan tabel menggunakan transaksi PostgreSQL read-only, filter kesetaraan, kolom eksplisit, batas 50 baris, serta batas respons 100 KB. Kolom/tabel yang tampak membawa kredensial dan kolom embedding tidak diekspos oleh `db_select`.

Kredensial PostgreSQL dimuat oleh `scripts.load_env` dari `config/env/`, bukan disimpan di `.mcp.json`. Embedding LTM menggunakan Ollama `all-minilm` 384-dimensi. Setelah tool ditambahkan atau konfigurasi MCP berubah, restart `mcp-memory-server` dan buka sesi Copilot Agent baru agar daftar tool diperbarui.

## 7. Troubleshooting

### `memory_save` gagal dengan `No module named 'aiohttp'`

Penyebab: server MCP LTM kehilangan dependency Python.
Solusi:

1. Pastikan snapshot JSON tetap tersimpan di `storage/admin_data/ltm_snapshots/`.
2. Install dependency:
   ```bash
   /home/aseps/MCP/.venv/bin/pip install aiohttp
   ```
3. Jalankan sync manual setelahnya:
   ```bash
   /home/aseps/MCP/.venv/bin/python3 scripts/sync_ltm_to_postgres.py
   ```

### Namespace Tercampur

Audit dengan query:

```sql
SELECT namespace, COUNT(*) FROM memories GROUP BY namespace ORDER BY count DESC;
```

## 8. Referensi

- [02-agent-operational-rules.md](./02-agent-operational-rules.md)
- [05-human-interaction-protocol.md](./05-human-interaction-protocol.md)
- Skill: `.agents/skills/mcp-ltm-manager/SKILL.md`
