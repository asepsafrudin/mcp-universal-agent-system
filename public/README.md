# `public/` — Kanal Publik (materi "keluar")

Folder ini adalah **satu-satunya permukaan publik** repositori: semua artefak yang
boleh dilihat pihak luar (laporan, dashboard, policy brief, hasil build) berada di sini.

## Aturan

1. **Terdaftar wajib**: setiap artefak publik WAJIB didaftarkan di `manifest.json`. Tidak ada materi publik di luar registry.
2. **Tanpa data pribadi**: jangan pernah menaruh PII (email pribadi, telepon, NIK, data klien) di sini. Gunakan langkah validasi `publish_public.py`.
3. **Self-contained**: berkas yang disajikan disalin ke `assets/` agar `public/` bisa dideploy berdiri sendiri.
4. **Jangan sunting manual** `index.html` — ia dihasilkan generator.
5. **Di-track git** (tidak di-ignore), agar kanal publik ikut versioned.

## Struktur

```
public/
├── manifest.json   # SUMBER KEBENARAN: daftar artefak publik (id, path, tipe, tag, ...)
├── index.html      # registry, dihasilkan otomatis dari manifest.json
├── assets/         # berkas statis yang dilayani (hasil salin dari sumber)
└── README.md       # berkas ini
```

## Menambah artefak publik

1. Tambah entri di `manifest.json` (`id`, `title`, `summary`, `type`, `source`, opsional `publish_to`, `owner`, `tags`).
2. Jalankan generator:

   ```bash
   python3 scripts/publish_public.py
   ```

   Generator: memvalidasi `source` ada, menyalin ke `assets/` bila `publish_to` diisi, merender `index.html`, dan memindai PII.
3. Tinjau peringatan PII (bila ada), lalu commit.

## Batas Internal vs Publik

- **Publik** (di sini): materi siap-tampil untuk pihak luar.
- **Internal**: `scripts/`, `configs/`, `core/`, `servers/`, `services/`, `storage/`, `infrastructure/`, `tasks/` — tidak boleh muncul di `public/`.

Spesifikasi & kebijakan lengkap: lihat `docs/kanal-publik/`.
