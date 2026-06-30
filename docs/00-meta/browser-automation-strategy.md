# Strategi Otomatisasi Browser: Kombinasi Agent Browser & Playwright

**Konteks LTM**: Memori ini dicatat untuk panduan otomatisasi tugas web di masa mendatang (terutama untuk sistem dengan otentikasi kompleks atau privat).

## Latar Belakang
Sistem *MCP Unified* memiliki modul *agent-browser* yang berjalan murni secara *headless* di backend. Pendekatan ini efektif untuk *scraping* atau tugas publik, tetapi memiliki kendala signifikan ketika berhadapan dengan portal privat (misalnya Sikerja Kemendagri) yang mewajibkan **Login Manual**, Captcha, atau autentikasi berbasis sesi privat.

## Strategi Kombinasi
Untuk menangani kasus tersebut tanpa memaparkan kredensial pengguna ke AI Agent secara plain-text, gunakan **Kombinasi Playwright (Client-side) dan Agent (Logic-side)**:

1. **Analisis Struktur oleh Agent**: 
   Agent tidak melakukan input secara langsung melalui *browser_subagent* atau eksekusi *agent-browser*. Sebaliknya, Agent menganalisis DOM (HTML) dari target halaman untuk memetakan input fields, *dropdown*, dan memetakan datanya.

2. **Pembuatan Skrip Kustom (Playwright)**:
   Agent membuat skrip Python berbasis `playwright` (dengan mode `headless=False`). Skrip ini menyertakan:
   - Jeda interaktif (`input()`) agar pengguna dapat melakukan **login secara manual** di antarmuka browser yang terlihat.
   - Logika ekstraksi data dan eksekutor klik/ketik yang dijalankan *setelah* pengguna mengonfirmasi login.

3. **Eksekusi Lokal oleh Pengguna**:
   Pengguna menjalankan skrip tersebut secara lokal. Hal ini menjamin:
   - Keamanan kredensial (tidak tersimpan di memori Agent atau di log server).
   - Pengguna dapat mengawasi (observasi visual) proses *data entry* yang sedang berjalan dan menginterupsinya (`Ctrl+C`) bila perlu.

---
*Memory Tag: `[LTM]`, `[Browser Automation]`, `[Playwright]`, `[Agent-Browser]`*
*Recorded by: Antigravity AI*
