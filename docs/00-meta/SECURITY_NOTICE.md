# Petunjuk Keamanan & Pencegahan Kebocoran Kredensial

Repositori ini menerapkan standar keamanan ketat untuk mencegah kebocoran data sensitif dan kredensial (*secrets*).

## Kebijakan Pengelolaan Rahasia (*Secrets*)

1. **Dilarang Menulis Kredensial Secara Hardcoded:**
   - Semua *sandi*, *kunci API*, *token*, dan *kredensial* database lainnya **tidak boleh** ditulis secara langsung di dalam kode atau skrip.
   - Gunakan pustaka pembaca lingkungan seperti `load_env` untuk memuat variabel dari berkas `.env` lokal Anda.

2. **Gunakan Berkas `.env` Lokal:**
   - Salin berkas `.env.example` menjadi `.env` di komputer Anda untuk keperluan pengembangan lokal:
     ```bash
     cp .env.example .env
     ```
   - Isi kredensial Anda di dalam berkas `.env`. Berkas `.env` telah masuk daftar `.gitignore` dan tidak akan pernah di-*commit* ke repositori publik.

3. **Penyensoran Otomatis (Gitleaks):**
   - Repositori ini dilengkapi dengan deteksi otomatis kebocoran menggunakan `gitleaks`.
   - Pastikan Anda memasang *pre-commit hook* agar *gitleaks* memindai kode Anda sebelum komit dilakukan:
     ```bash
     chmod +x .git/hooks/pre-commit
     ```

## Prosedur jika Kredensial Bocor

Jika Anda secara tidak sengaja mengkomit kredensial rahasia:
1. **Segera Rotasi Kredensial:** Anggap kredensial tersebut telah disusupi oleh pihak luar dan lakukan rotasi segera di sisi server/layanan terkait.
2. **Bersihkan Riwayat Git:** Gunakan alat seperti `git-filter-repo` untuk bersihkan riwayat komit dari berkas atau teks sensitif tersebut sebelum melakukan *push* ke repositori utama.
