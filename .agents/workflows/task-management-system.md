---
description: Protokol Verifikasi & Manajemen Task (WAJIB)
---

# Protokol Manajemen Task & Verifikasi Agen (WAJIB DIBACA SEBELUM MELAPORKAN TASK SELESAI)

Dokumen ini berisi protokol wajib yang **HARUS** ditaati oleh semua AI Agent sebelum mengklaim bahwa sebuah subtask atau task utama telah selesai.

## 🛑 LARANGAN KERAS
**DILARANG KERAS** menulis ringkasan penyelesaian (walkthrough/summary), mencentang checkbox di file task, atau melaporkan kepada pengguna bahwa task "telah selesai" **SEBELUM** Anda menjalankan langkah-langkah verifikasi faktual di bawah ini. Asumsi bahwa operasi berhasil berdasarkan pesan commit atau log tool tanpa memverifikasi output akhir adalah sebuah **PELANGGARAN PROTOKOL**.

## ✅ Protokol Verifikasi (Wajib Dijalankan)

Setiap penyelesaian task harus dibuktikan dengan fakta lapangan (faktual). Gunakan tool terminal untuk memverifikasi pekerjaan Anda:

### 1. Bukti Eksistensi & Perubahan File
Jika Anda mengklaim telah membuat, mengubah, atau memindahkan file:
- **WAJIB** kutip output nyata dari perintah seperti `ls -la <path>`, `find`, atau `cat` untuk file kecil, guna membuktikan file benar-benar ada di path yang direncanakan.
- Gunakan tool pencarian atau list_dir untuk memastikan perubahan.

### 2. Bukti Operasi Git & Repository
Jika task mewajibkan Anda untuk commit atau push kode:
- **Bukti Commit:** Wajib tunjukkan output dari `git log -1 --oneline` atau `git status` sebagai bukti commit benar-benar berhasil, bukan hanya mengutip pesan rencana commit.
- **Bukti Push:** Wajib tunjukkan output dari perintah `git push` yang mencantumkan status update remote repositori. Mengeksekusi command tanpa mengecek exit code atau output akhir tidak dianggap sebagai push yang berhasil.

### 3. Validasi Sintaks dan Integrasi (Jika Berlaku)
- Jika memodifikasi kode (contoh: Python, Node, dll.), jalankan tool linter atau semantic_analyze_file (jika file >100 baris) sebelum mengklaim kode valid.
- Pastikan tidak merusak komponen terkait lainnya.

### 4. Protokol Task Chunking (<300 Baris Diff) & Anti-Token Exhaustion
- Jika implementasi diperkirakan menyentuh lebih dari 3 berkas atau menghasilkan lebih dari 300 baris diff:
  - Agen **WAJIB** memecah tugas ke dalam sub-fase bernomor (Fase 1, 2, 3) di dalam berkas task.
  - Setiap fase mikro dieksekusi dan diverifikasi secara independen sebelum beralih ke fase berikutnya.
  - Hal ini wajib ditaati untuk mencegah *context window exhaustion* dan kegagalan eksekusi mendadak.

## 📝 Format Pelaporan Penyelesaian (Walkthrough)
Setelah verifikasi sukses, tuliskan laporan dengan menyertakan:
1. **Tindakan & Perubahan Riil:** Rangkuman berkas yang dimodifikasi.
2. **Bukti Verifikasi Faktual:** Output pytest/linter/gate asli (exit code 0).
3. **Matriks Cakupan Tanpa Filter (Unfiltered Coverage Matrix):**
   - *Status Teruji Riil:* Fitur/alur yang sudah dieksekusi pada data nyata.
   - *Status Mock/Simulasi:* Fitur yang baru teruji secara sintesis.
   - *Batasan Nyata:* Area yang belum teruji beserta alasannya.

Jika verifikasi ini gagal dilakukan, subtask atau task tersebut **TIDAK BOLEH** dilaporkan selesai.

