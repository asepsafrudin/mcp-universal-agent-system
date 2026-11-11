# Prompt Sesi — Publikasi Online Sementara (Presentasi Rapat)

**Untuk sesi baru.** Tempelkan dokumen ini sebagai brief pembuka, lalu baca
`docs/sesi-publikasi-online.md` lebih dulu.

---

## 1. Peran

Anda bekerja pada proyek **Evaluasi UU 23/2014** di
`/home/aseps/MCP/workspace/evaluasi-uu23-2014`.

Tim penyusun aplikasi: **Substansi Perundang-Undangan, Sekretariat Direktorat
Jenderal Bina Pembangunan Daerah, Kementerian Dalam Negeri**.

## 2. Tujuan sesi

Menyiapkan akses **online sementara** atas kanal baca agar dapat ditampilkan
dalam rapat, lalu **diturunkan kembali** setelah rapat selesai.

Ini bukan peluncuran permanen. Eksposur dibatasi waktu, rute, dan audiens.

## 3. Kondisi sistem saat ini

- Layanan: uvicorn manual di `0.0.0.0:8085`, tanpa systemd, tanpa TLS.
- Rute: `/` (peta substansi, data live), `/internal` (dashboard QA),
  `/dokumen/`, `/arsip/`, `/review/`, `/review/riwayat/`,
  `/api/usulan`, `/api/usulan/{id}`, `/health`.
- Guard: hanya `.html` di dalam seksi; PDF `sumber/` dan `/openapi.json` → 404.
- Data: 814 record (769 aktif), lint kanonik **LOLOS**, atestasi HITL 1/44.
- Konten statis: 23 MB (dokumen 7,7 · review 12 · arsip 3,4).
- `cloudflared` belum terpasang; tidak ada unit systemd.

## 4. Empat keputusan yang harus dijawab sebelum kerja teknis

1. Rute mana yang tayang? (rekomendasi: **hanya `/`, `/dokumen/`, `/arsip/`**)
2. Apakah akses perlu token/kata sandi sederhana?
3. Nama host/domain untuk rapat.
4. Siapa yang menyetujui eksposur data sementara ini.

## 5. Urutan kerja

Ikuti fase **F0–F8** pada `docs/sesi-publikasi-online.md`. F0 (keputusan + izin)
memblokir fase lain. Jangan melewati F1 (audit PII).

## 6. Batasan yang wajib dipatuhi

- **Jangan** mengubah dataset (`inputs/`, master, manifest) pada sesi ini.
  Pekerjaan publikasi bersifat penyajian, bukan koreksi data.
- **Jangan** mengekspos `/internal` dan `/review/` ke publik.
- **Jangan** membuka kembali PDF sumber atau `/openapi.json`.
- Wajib memiliki **runbook take-down** yang dieksekusi setelah rapat.
- Tidak ada `sudo` di dalam workspace; service berjalan sebagai `aseps`.

## 7. Definisi selesai

- Rute publik dapat diakses lewat HTTPS dari luar, dan hanya rute yang disetujui.
- Laporan audit PII pra-publikasi tersedia dan bersih atau sudah ditindak.
- Unit systemd aktif, log terotasi, uptime terpantau.
- Runbook take-down diuji minimal sekali di lingkungan staging.
- Setelah rapat: layanan dan tunnel dimatikan, port tidak lagi terbuka.
