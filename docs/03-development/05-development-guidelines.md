# 05-development-guidelines — Panduan Pengembangan

> Standar koding, testing, dan workflow kontribusi untuk pengembang MCP Unified.

---

## 💻 Standar Koding

1.  **Arsitektur 4-Layer**: Selalu ikuti hierarki `Agents` -> `Skills` -> `Tools` -> `Core`.
2.  **Async First**: Gunakan `async/await` untuk seluruh operasi I/O dan tool calls.
3.  **Type Hinting**: Wajib menggunakan type hints untuk argumen fungsi dan return types.
4.  **Docstrings**: Gunakan format Google-style untuk dokumentasi kelas dan fungsi.

---

## 🧪 Strategi Testing

Sebelum melakukan commit, pastikan Anda melakukan langkah verifikasi berikut:

1.  **Unit Testing**: Jalankan test pada modul yang Anda ubah.
2.  **Import Check**: Pastikan tidak ada *circular imports* baru.
    ```bash
    python3 -c "from agents import AgentOrchestrator; print('OK')"
    ```
3.  **Health Check**: Jalankan skrip health check sistem.
    ```bash
    bash scripts/ops/mcp_health_check.sh
    ```

---

## 🛠️ Menambah Kapabilitas Baru

### Cara Menambah Tool Baru
1.  Buat file di `mcp-unified/execution/tools/`.
2.  Daftarkan fungsi menggunakan decorator `@registry.register`.
3.  Tambahkan tool ke whitelist di profile agent yang relevan.

### Cara Menambah Skill Baru
1.  Buat folder di `mcp-unified/skills/`.
2.  Implementasikan class yang mewarisi `BaseSkill`.
3.  Daftarkan menggunakan `@register_skill`.

---

## 📦 Manajemen Dependensi

- Selalu update `requirements.txt` jika menambah library baru.
- Hindari menambah dependensi berat di layer `Core`.
- Gunakan `venv` untuk isolasi environment.

---

*Terakhir Diperbarui: 2026-04-21*
