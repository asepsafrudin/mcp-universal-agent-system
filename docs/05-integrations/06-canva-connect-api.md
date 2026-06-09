# 06 — Canva Connect API Integration

> Integrasi Canva Connect API untuk pembuatan presentasi dan manajemen aset desain secara programatik melalui ekosistem MCP Unified.

---

## 📋 Ikhtisar

Canva Connect API memungkinkan agent MCP Unified untuk:
- **Mengunggah aset gambar** ke library Canva pengguna
- **Membuat desain baru** (Presentation, Poster, Social Media Post, dll.)
- **Mengambil URL edit** desain yang sudah ada
- **Menampilkan daftar desain** milik pengguna

Integrasi ini digunakan oleh `DesignerAgent` melalui skill `create_canva_presentation_pipeline`.

---

## 🔧 Konfigurasi Awal

### 1. Buat Canva App
1. Buka [Canva Developer Portal](https://www.canva.com/developers/)
2. Buat aplikasi baru (Connect API type)
3. Catat **Client ID** dan **Client Secret**
4. Set Redirect URI ke: `http://127.0.0.1:3000/oauth/redirect`

> ⚠️ **Penting**: Gunakan `127.0.0.1` (bukan `localhost`) — ini requirement dari Canva.

### 2. Konfigurasi Environment
Tambahkan ke file `.env` di root project:

```env
CANVA_CLIENT_ID=OC-AxxxxYourClientID
CANVA_CLIENT_SECRET=your_client_secret_here
```

### 3. Jalankan OAuth2 PKCE Flow
```bash
python scratch/canva_oauth_helper.py
```
Skrip ini akan:
1. Membuka browser untuk otorisasi Canva
2. Menerima callback di `http://127.0.0.1:3000/oauth/redirect`
3. Menukar authorization code menjadi access token
4. Menyimpan token di `config/credentials/canva/token.json`

---

## 🏗️ Arsitektur Layer

```
┌───────────────────────────────────────────────────────┐
│                   Agent Layer                         │
│   DesignerAgent (agents/profiles/designer_agent.py)   │
│   domain: media_and_design                            │
└──────────────────────┬────────────────────────────────┘
                       │ memanggil
┌──────────────────────▼────────────────────────────────┐
│                   Skill Layer                         │
│   create_canva_presentation_pipeline()                │
│   (skills/media/graphic_design_skill.py)              │
│   Orkestrasi: Search → Download → Upload → Create     │
└──────────────────────┬────────────────────────────────┘
                       │ menggunakan
┌──────────────────────▼────────────────────────────────┐
│                   Tool Layer                          │
│   canva_tools.py    │  unsplash_tools.py              │
│   - get_canva_token │  - search_unsplash_image        │
│   - upload_asset    │  - download_unsplash_image       │
│   - create_design   │                                 │
│   - get_edit_url    │  pexels_tools.py                │
│   - list_designs    │  - search_pexels_image          │
└───────────────────────────────────────────────────────┘
```

---

## 📡 API Endpoints yang Digunakan

### Token Management
| Endpoint | Method | Deskripsi |
|----------|--------|-----------|
| `/rest/v1/oauth/token` | `POST` | Refresh access token menggunakan refresh_token |

### Asset Management
| Endpoint | Method | Deskripsi |
|----------|--------|-----------|
| `/rest/v1/asset-uploads` | `POST` | Upload file gambar ke Canva Assets (async job) |
| `/rest/v1/asset-uploads/{job_id}` | `GET` | Polling status upload job |

### Design Management
| Endpoint | Method | Deskripsi |
|----------|--------|-----------|
| `/rest/v1/designs` | `POST` | Buat desain baru (Presentation, Poster, dll.) |
| `/rest/v1/designs` | `GET` | List desain milik pengguna |
| `/rest/v1/designs/{design_id}` | `GET` | Ambil detail dan URL edit desain |

---

## 🔑 Token Lifecycle

```
┌─────────────────────────────────────────┐
│           get_canva_token()             │
│                                         │
│  1. Baca config/credentials/canva/      │
│     token.json                          │
│  2. Cek apakah expires_in sudah lewat   │
│     (dengan buffer 5 menit)             │
│  3. Jika expired → panggil              │
│     _refresh_access_token()             │
│  4. Simpan token baru ke file           │
│  5. Return access_token                 │
└─────────────────────────────────────────┘
```

- **Access Token TTL**: 4 jam (14400 detik)
- **Refresh Token**: Berlaku lama, digunakan untuk mendapatkan access token baru
- **Auto-refresh**: Fungsi `get_canva_token()` otomatis me-refresh jika token hampir kedaluwarsa

---

## 💡 Penggunaan

### Langsung via Tool Layer
```python
from tools.media.canva_tools import (
    upload_canva_asset,
    create_canva_design,
    get_design_edit_url,
    list_canva_designs
)

# Upload gambar
asset = upload_canva_asset("/path/to/image.jpg")
print(f"Asset ID: {asset['id']}")

# Buat presentasi
design = create_canva_design("Judul Presentasi", preset_name="presentation")
print(f"Edit URL: {design['urls']['edit_url']}")

# Dapatkan URL edit fresh (jika URL lama expired)
fresh = get_design_edit_url("DESIGN_ID")
print(f"Fresh Edit URL: {fresh['edit_url']}")
```

### Via Orchestrator (Delegasi ke DesignerAgent)
```python
from agents.orchestrator import AgentOrchestrator, SubTask

orchestrator = AgentOrchestrator()
agent = orchestrator._select_agent(
    SubTask(type="design", agent_domain="media_and_design", payload={
        "topic": "Smart City Indonesia 2030",
        "images": ["smart city background", "AI technology"]
    })
)
result = await agent.execute(task)
```

---

## ⚠️ Troubleshooting

### Error 500 pada Edit URL
**Penyebab**: Edit URL Canva memiliki masa berlaku (expiry di-encode dalam JWT di URL).
**Solusi**: Panggil `get_design_edit_url(design_id)` untuk mendapatkan URL baru. Design ID bersifat permanen.

### OAuth Redirect Mismatch
**Penyebab**: Redirect URI di Canva App Settings tidak sesuai.
**Solusi**: Pastikan redirect URI di Canva portal adalah tepat `http://127.0.0.1:3000/oauth/redirect`.

### Token Refresh Gagal
**Penyebab**: Refresh token kedaluwarsa atau dicabut.
**Solusi**: Jalankan ulang `scratch/canva_oauth_helper.py` untuk mendapatkan token baru.

---

## 📂 Struktur File Terkait

```
MCP/
├── .env                                     # CANVA_CLIENT_ID, CANVA_CLIENT_SECRET
├── config/credentials/canva/token.json      # OAuth2 tokens (auto-refresh)
├── mcp-unified/
│   ├── tools/media/canva_tools.py           # Tool layer (API calls)
│   ├── skills/media/graphic_design_skill.py # Skill layer (orkestrasi)
│   └── agents/profiles/designer_agent.py    # Agent layer (persona)
└── scratch/
    ├── canva_oauth_helper.py                # OAuth2 PKCE helper
    └── test_designer_agent.py               # E2E test script
```

---

*Versi: 1.0 | Terakhir Diperbarui: 2026-06-09*
