# The Factory — Katalog Arketipe Proyek (Layer 2)

Katalog ini berisi cetakan arketipe perangkat lunak standar yang siap diproduksi oleh **The Factory Scaffolder (`scripts/ops/scaffold_project.py`)** ke dalam direktori `workspace/`.

## 📦 Arketipe yang Tersedia

| Nama Arketipe | Direktori | Stack Teknologi | Kegunaan |
|---|---|---|---|
| `dashboard-react-ts` | `dashboard-react-ts/` | React 19 + Vite 6 + TypeScript + TailwindCSS v4 + Lucide Icons | Dashboard visual, portal analisis, viewer matriks regulasi (lolos gate `frontend_detect`). |
| `service-fastapi-py` | `service-fastapi-py/` | Python 3.12 + FastAPI + SQLite WAL + Pydantic v2 + TestClient | Backend microservice, daemon API, background worker dengan endpoint `/health`. |

---

## 🛠️ Cara Penggunaan (Otomatis via Scaffolder)

Agen AI cukup menjalankan perintah eksekutif:
```bash
python3 scripts/ops/scaffold_project.py --name sipd-analisis --archetype dashboard-react-ts
```

Skrip akan secara otomatis:
1. Menyalin cetakan arketipe ke `workspace/<nama-projek>/`.
2. Mengganti variabel template (`{{PROJECT_NAME}}`, `{{PROJECT_TITLE}}`, `{{PORT}}`).
3. Mengalokasikan port jaringan bebas dari `config/port-registry.json`.
4. Membuat symlink `storage/` terpusat.
5. Menerbitkan akta kelahiran `PROJECT.md`.
