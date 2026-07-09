# Panduan Operasional WhatsApp AI Bot

## 1. Sinkronisasi Google Contacts (RBAC)
Bot menggunakan fitur *Role-Based Access Control* (RBAC) dinamis berdasarkan data kontak dari Google Workspace/Contacts. 
Jika pengguna meminta untuk mensinkronisasi kontak (misal setelah mereka mengedit kontak di Google), agent (AI) harus menjalankan perintah berikut untuk mensinkronisasi ulang:

```bash
/home/aseps/MCP/.venv/bin/python /home/aseps/MCP/services/ai-orchestrator/sync_contacts.py
```

Setelah skrip di atas berhasil dieksekusi, data kontak terbaru akan tertulis ke file `rbac_contacts.json`.
Selanjutnya, agent **wajib me-restart proses Uvicorn (FastAPI)** agar bot memuat ulang konfigurasi RBAC.

```bash
# Contoh Restart Uvicorn jika berjalan di terminal interaktif
pkill -f "uvicorn main:app"
/home/aseps/MCP/.venv/bin/python -m uvicorn main:app --port 8001
```
