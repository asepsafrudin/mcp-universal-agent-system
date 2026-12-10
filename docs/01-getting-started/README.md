# 01-getting-started — Memulai dengan MCP Unified Hub

> Panduan onboarding untuk manusia dan AI Agent agar dapat beroperasi secara efektif dalam ekosistem ini.

---

## 🚦 Urutan Langkah Onboarding

Untuk pemahaman yang maksimal, silakan ikuti urutan berikut:

1.  **[`01-project-overview.md`](./01-project-overview.md)**
    Pahami visi, arsitektur tinggi, dan filosofi di balik MCP Unified.
2.  **[`02-quickstart.md`](./02-quickstart.md)**
    Ikuti langkah teknis untuk instalasi, konfigurasi environment, dan menjalankan server pertama kali.
3.  **[`03-session-brief.md`](./03-session-brief.md)**
    Ketahui status pengembangan terkini, task yang sedang berjalan, dan fokus sesi saat ini.
4.  **[Aturan kanonik agen](../../.agents/AGENTS.md)**
    Pelajari invariant workspace dan batas operasi sebelum bekerja.

---

## 🛠️ Prasyarat (Prerequisites)

Sebelum memulai langkah teknis, pastikan environment Anda memiliki:
- **Python 3.12+** dan virtual environment pusat `/home/aseps/MCP/.venv/`.
- Dependensi dan langkah persiapan mengikuti [alur developer satu jalur](../02-architecture/26-alur-developer-satu-jalur.md).
- PostgreSQL, Redis, dan Docker hanya diperlukan untuk alur/layanan yang menggunakannya; tidak menjadi prasyarat untuk menjalankan server MCP via stdio.

---

## 📖 Referensi Cepat

Jika Anda sudah familiar dengan sistem dan hanya butuh referensi:
- **Aturan Agent** ➔ [`.agents/AGENTS.md`](../../.agents/AGENTS.md)
- **Arsitektur** ➔ [`docs/02-architecture/01-system-overview.md`](../02-architecture/01-system-overview.md)
- **Alur developer dan smoke check** ➔ [`docs/02-architecture/26-alur-developer-satu-jalur.md`](../02-architecture/26-alur-developer-satu-jalur.md)
- **Database Schema** ➔ [`docs/06-database/README.md`](../06-database/README.md)

---

*Terakhir Diperbarui: 2026-12-10*
