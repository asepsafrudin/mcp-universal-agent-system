# LTM: Graphic Designer Agent — Canva Connect API Integration (2026-06-08 s/d 2026-06-09)

## Status Terakhir (2026-06-09 10:44 WIB)
- **Status:** **SUCCESS** ✅ — `DesignerAgent` berhasil terdaftar di AgentRegistry dan dapat dieksekusi melalui Orchestrator.
- Pipeline E2E (Unsplash → Canva Upload → Create Design) berjalan tanpa error.

## Konteks
Proyek ini bertujuan membuat **Agent otonom** yang mampu membuat presentasi Canva secara programatik:
1. Mencari gambar relevan di Unsplash/Pexels
2. Mengunggah gambar sebagai Canva Assets
3. Membuat draf desain Canva (Presentation preset)
4. Mengembalikan Edit URL ke pengguna

## Arsitektur yang Dibangun

```
┌──────────────────────────────────────────────────┐
│                  AgentOrchestrator                │
│    (task type: "design" → designer_agent)         │
└─────────────────────┬────────────────────────────┘
                      │
         ┌────────────▼────────────┐
         │     DesignerAgent       │
         │  domain: media_and_design│
         └────────────┬────────────┘
                      │ calls
         ┌────────────▼─────────────────┐
         │  create_canva_presentation_  │
         │  pipeline() (Skill)          │
         └──┬───────────┬──────────┬───┘
            │           │          │
    ┌───────▼──┐ ┌──────▼────┐ ┌──▼──────────┐
    │ Unsplash │ │  Canva    │ │   Canva     │
    │ search + │ │  upload   │ │   create    │
    │ download │ │  asset    │ │   design    │
    └──────────┘ └───────────┘ └─────────────┘
```

## File yang Dibuat / Dimodifikasi

### File Baru
| File | Deskripsi |
|------|-----------|
| `mcp-unified/tools/media/canva_tools.py` | Tool layer: `get_canva_token()`, `upload_canva_asset()`, `create_canva_design()`, `get_design_edit_url()`, `list_canva_designs()` |
| `mcp-unified/skills/media/__init__.py` | Inisialisasi modul media skills |
| `mcp-unified/skills/media/graphic_design_skill.py` | Skill layer: `create_canva_presentation_pipeline()` — orkestrasi Unsplash + Canva |
| `mcp-unified/agents/profiles/designer_agent.py` | Agent layer: `DesignerAgent` — persona agen desain grafis |
| `config/credentials/canva/token.json` | Token OAuth2 Canva (auto-refresh) |
| `scratch/canva_oauth_helper.py` | Skrip helper untuk OAuth 2.0 PKCE flow |
| `scratch/test_designer_agent.py` | Skrip uji coba E2E |

### File Dimodifikasi
| File | Perubahan |
|------|-----------|
| `mcp-unified/tools/media/__init__.py` | Registrasi `canva_tools` |
| `mcp-unified/skills/__init__.py` | Registrasi `create_canva_presentation_pipeline` |
| `mcp-unified/agents/profiles/__init__.py` | Registrasi `DesignerAgent` |
| `mcp-unified/agents/orchestrator.py` | Bugfix: `get_agents_by_domain` → `list_agents_by_domain`, `_current_tasks` → `len(state.active_tasks)` |

## Pelajaran & Gotchas

### 1. Canva OAuth2 PKCE Flow
- Canva **wajib** menggunakan PKCE (`code_challenge_method=s256`).
- Redirect URI di Canva App Settings **harus tepat** `http://127.0.0.1:3000/oauth/redirect` (bukan `localhost`).
- Token berlaku 4 jam (`expires_in: 14400`), auto-refresh via `refresh_token`.

### 2. Canva Asset Upload
- Gunakan `POST /v1/asset-uploads` dengan header `Asset-Upload-Metadata` berisi `name_base64`.
- Content-Type harus `application/octet-stream` (binary body).
- Upload bersifat async — perlu polling `GET /v1/asset-uploads/{job_id}` sampai `status: "success"`.

### 3. Canva Design URL Expiry
- **Edit URL dari Canva memiliki expiry** (encoded di JWT dalam URL).
- Jika URL kembali error 500, panggil `get_design_edit_url(design_id)` untuk mendapatkan URL fresh.
- Design ID permanen (contoh: `DAHMC6h2aq8`), hanya URL edit yang berubah.

### 4. Orchestrator Bug
- `AgentOrchestrator._select_agent()` menggunakan atribut `_current_tasks` yang tidak ada di `BaseAgent`. Fix: gunakan `len(agent.state.active_tasks)`.
- Method `get_agents_by_domain()` tidak ada di `AgentRegistry`. Fix: gunakan `list_agents_by_domain()`.

### 5. Filesystem Agent False Positive
- `FilesystemAgent.can_handle()` cocok dengan keyword `"image"` di payload — menyebabkan task design di-route ke filesystem_agent.
- Workaround: gunakan `agent_domain="media_and_design"` pada SubTask untuk routing eksplisit.

## Credential & Environment
- **CANVA_CLIENT_ID**: Disimpan di `.env`
- **CANVA_CLIENT_SECRET**: Disimpan di `.env`
- **Token OAuth2**: `config/credentials/canva/token.json` (auto-refresh)
- **Unsplash Access Key**: Disimpan di `.env` sebagai `UNSPLASH_ACCESS_KEY`

## Hasil Verifikasi
```text
Mulai Uji Coba Graphic Designer Agent...
Mendelegasikan tugas ke Orchestrator untuk topik: Smart City Indonesia 2030
Registered Agents: ['code_agent', 'admin_agent', 'research_agent', 'filesystem_agent', 'legal_agent', 'office_admin_agent', 'app_developer_agent', 'designer_agent']
✅ Orchestrator memilih: designer_agent
[Skill] Searching Unsplash for: smart city futuristic background
[Skill] Downloaded: unsplash_s8JOKMUiyo4_1780976627.jpg
[Canva API] Asset uploaded successfully. Asset ID: MAHMC6Xp4Ks
[Canva API] Design created successfully!
🎉 Tugas Selesai dengan Sukses!
Topic: Smart City Indonesia 2030
Assets Uploaded: 2
Design URL: https://www.canva.com/api/design/.../edit
```

---

*Versi: 1.0 | Terakhir Diperbarui: 2026-06-09*
