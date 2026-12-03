# Rencana Konsolidasi Repo dan Dokumentasi Single Source of Truth

> **Tanggal:** 1 Desember 2026
> **Status:** Panduan berjalan; Fase 0 read-only dilanjutkan setelah laporan pemeriksaan Orchestrator diterima pada 1 Desember 2026. Snapshot repo ditinjau ulang pada 2 Desember 2026; inventaris owner/konsumen masih belum lengkap. Tidak ada persetujuan untuk mengubah kode aplikasi, konfigurasi, atau layanan; perubahan sejauh ini terbatas pada dokumen panduan ini.
> **Ruang lingkup:** Inventaris semua root Git dalam ekosistem `/home/aseps/MCP`; target konsolidasi dibatasi pada platform MCP dan service yang terbukti menjadi bagian runtime. Aplikasi domain di `workspace/` dicatat sebagai produk/konsumen terpisah kecuali diputuskan lain.

## 1. Ringkasan

Repo MCP berkembang dari MCP server dan integrasi CrewAI menjadi monorepo ekosistem yang mencakup server modular, integrasi, otomasi domain, skills, deployment, dan dokumentasi. Pertumbuhan ini mungkin sesuai kebutuhan, tetapi batas produk, kepemilikan komponen, dan status operasional perlu dibakukan agar repo tidak semakin sulit dipahami atau dipelihara.

Proposal ini menyarankan **pembekuan perubahan baru yang terkontrol, bukan penghapusan massal**. `mcp/` menjadi titik acuan arsitektur setelah baseline disepakati. Repo atau komponen lama dipertahankan beserta riwayatnya; pengarsipan dan reintegrasi dilakukan satu per satu setelah dependensi serta dampaknya diperiksa.

Dokumentasi single source of truth (SSOT) berarti **setiap jenis fakta memiliki satu sumber kanonik yang jelas**, bukan menumpuk semua informasi ke dalam satu dokumen. README dan indeks menjadi navigasi/ringkasan; manifest menjadi sumber konfigurasi mesin; dokumen keputusan mencatat keputusan arsitektur; status runtime hanya dinyatakan berdasarkan pemeriksaan operasional bertanggal.

## 2. Kondisi Awal dan Batas Bukti

Snapshot clone lokal yang diperiksa pada 1 Desember 2026, sebelum penyusunan proposal ini, menunjukkan:

| Indikator | Snapshot lokal | Makna dan batas |
|---|---:|---|
| File terlacak di commit awal | 89 | Ukuran pohon awal, bukan ukuran kode aplikasi saja. |
| File terlacak di `HEAD` lokal | 2.974 | Termasuk dokumentasi, konfigurasi, data, dan artefak beragam. |
| Perubahan sejak commit awal | 3.059 file; sekitar 674 ribu penambahan baris | Ukuran historis, bukan ukuran kompleksitas atau kualitas secara langsung. |
| Commit `main` lokal di depan `origin/main` yang tersimpan | 262 | Ref `origin/main` lokal tercatat pada 16 November 2026; keadaan remote terkini belum dapat dipastikan. |
| Perubahan lokal yang belum menjadi commit | 48 file terlacak berubah; 58 file belum terlacak | Wajib diperlakukan sebagai pekerjaan yang ada dan tidak boleh ditimpa atau dibuang. |

Angka di atas adalah **baseline awal yang perlu dikonfirmasi ulang pada Fase 0**. Pemeriksaan remote GitHub terkini belum berhasil, sehingga angka ahead/behind bukan pernyataan tentang keadaan GitHub saat proposal dijalankan. Kondisi runtime juga tidak disimpulkan dari dokumen atau manifest saja.

Terdapat indikasi konflik dokumentasi yang perlu direkonsiliasi: [README proyek](../../README.md) menyatakan monolit telah dipensiunkan, sedangkan [evaluasi arsitektur MCP](../02-architecture/24-evaluasi-arsitektur-mcp-unified-dan-rencana-migrasi.md) memuat pernyataan status yang berbeda di bagian-bagiannya. [Indeks dokumentasi](../README.md) juga perlu diselaraskan dengan status arsitektur yang akhirnya disetujui.

## 3. Tujuan, Non-Tujuan, dan Prinsip

### Tujuan

1. Memastikan tidak ada pekerjaan lokal atau sejarah Git yang hilang dalam proses konsolidasi.
2. Menyepakati fungsi inti, batas, dan repo kanonik untuk sistem MCP.
3. Mengetahui komponen yang aktif, on-demand, legacy, eksperimental, atau tidak lagi diperlukan berdasarkan bukti.
4. Mengarsipkan hanya komponen yang disetujui dan tidak memiliki konsumen/dependensi yang belum ditangani.
5. Mengurangi dokumentasi ganda dan mencegah klaim status yang saling bertentangan.

### Bukan tujuan

- Menghapus semua repo, folder, branch, riwayat Git, atau data.
- Menghentikan semua service atau mengubah runtime demi menyederhanakan dokumentasi.
- Memindahkan seluruh komponen ke `mcp/` tanpa pemeriksaan kepemilikan dan dependensi.
- Menganggap sebuah komponen tidak dipakai hanya karena tidak terlihat aktif pada satu pemeriksaan.
- Mengubah database, secret, port, cron, deployment, atau layanan eksternal sebagai bagian otomatis dari proposal ini.

### Prinsip keselamatan

- **Pertahankan sebelum merapikan:** jangan timpa perubahan lokal, commit yang belum dipublikasikan, atau riwayat repo.
- **Bukti sebelum status:** pisahkan fakta kode, konfigurasi, dokumentasi, dan kondisi runtime.
- **Arsipkan, jangan hapus:** repo yang dinilai tidak aktif tetap dipertahankan read-only jika pengarsipan disetujui.
- **Persetujuan per tindakan:** pengarsipan remote, perubahan konfigurasi, pemindahan kode, penghentian service, atau penghapusan memerlukan persetujuan eksplisit terpisah.
- **Freeze bukan shutdown:** pembekuan berarti tidak menambah perubahan fitur baru selama evaluasi; service yang berjalan tetap berjalan kecuali ada keputusan terpisah.
- **Tahap dengan gate:** fase berikutnya tidak otomatis dimulai bila keluaran fase sebelumnya belum ditinjau.

## 4. Model Kebenaran yang Diusulkan

SSOT ditetapkan berdasarkan jenis informasi. Sebelum pelaksanaan, pemilik proyek perlu menyetujui pemetaan ini atau memperbaikinya.

| Jenis informasi | Sumber kanonik yang diusulkan | Peran dokumen lain |
|---|---|---|
| Tujuan produk, batas sistem, keputusan arsitektur | Dokumen overview/ADR arsitektur yang ditetapkan sebagai aktif di `docs/02-architecture/` | README memberi ringkasan dan tautan; proposal lama diberi status historis atau superseded. |
| Aturan kerja agent | [`.agents/AGENTS.md`](../../.agents/AGENTS.md) | [AGENTS.md root](../../AGENTS.md) tetap menjadi loader/ringkasan, bukan salinan tandingan. |
| Identitas, modul, proses, dan dependensi server MCP | [`config/modular-servers.json`](../../config/modular-servers.json), sesuai cakupan yang memang dimiliki manifest | Dokumen stack dihasilkan atau diturunkan dari manifest; tidak menyalin daftar secara manual. |
| Alokasi dan kepemilikan port | [`config/port-registry.json`](../../config/port-registry.json) | Manifest server merujuk alokasi; konflik diselesaikan berdasarkan batas tanggung jawab yang terdokumentasi. |
| Kondisi server dan service pada suatu waktu | Hasil health check/status yang dijalankan dan diberi tanggal | Dokumentasi normatif menjelaskan cara memeriksa; tidak mengklaim runtime selalu sehat/aktif. |
| Isi skill dan lokasi mirror per harness | Sumber skill kanonik yang disepakati, dengan mirror yang dapat diperiksa drift-nya | Indeks dan katalog hanya menunjuk sumber; mirror tidak diedit manual. |
| Riwayat dan rencana perubahan | ADR untuk keputusan yang disetujui; proposal untuk opsi yang belum disetujui | Proposal tidak diperlakukan sebagai konfigurasi atau keputusan operasional. |
| Navigasi dokumentasi | [`docs/README.md`](../README.md) dan README root | Berisi ringkasan, status tingkat tinggi, serta tautan; detail normatif tetap berada di sumber terkait. |
| Namespace dan korpus knowledge index (RAG) | [`config/knowledge-namespaces.json`](../../config/knowledge-namespaces.json) | Doktrin pemakaian di [`docs/04-operations/12-namespace-korpus-knowledge.md`](../04-operations/12-namespace-korpus-knowledge.md); dokumen dan agent menautkan manifest, tidak menyalin daftarnya. |

Jika satu manifest memuat informasi di luar tanggung jawabnya, jangan memperluasnya secara diam-diam. Tetapkan batas kepemilikan, validasi lintas-sumber, atau hasilkan dokumen turunan secara eksplisit.

## 5. Rencana Bertahap

### Fase 0 — Inventaris dan pengamanan baseline (read-only)

**Tujuan:** Mengetahui keadaan yang benar sebelum membekukan, mengarsipkan, atau memindahkan apa pun.

**Pekerjaan**

- Catat branch, commit lokal, ref remote yang tersedia, submodule, repo terpisah, dan perubahan tracked/untracked.
- Identifikasi commit yang belum ada di remote; jangan push atau membuangnya sebagai bagian inventaris.
- Buat matriks repo/komponen dengan kolom: fungsi, pemilik, status yang diklaim, bukti kode, konsumen, dependensi, sumber konfigurasi, tes, dan rekomendasi.
- Bedakan status **terkonfigurasi**, **dapat dijalankan**, **sedang berjalan**, **dipakai konsumen**, serta **masih dipelihara**. Status tersebut tidak saling membuktikan.
- Catat service dan konsumen berdasarkan sumber yang dapat diperiksa secara read-only. Klaim runtime diberi waktu pemeriksaan dan batas cakupannya.
- Inventarisasi dokumentasi aktif, dokumentasi historis, duplikasi, tautan rusak, dan klaim yang bertentangan.

**Keluaran**

- Snapshot branch/worktree dan daftar risiko kehilangan perubahan.
- Matriks repo, komponen, konsumen, dependensi, dan kandidat status.
- Daftar konflik dokumentasi dengan sumber bukti dan pemilik keputusan.
- Daftar pertanyaan yang belum dapat dijawab tanpa pemilik sistem atau pemeriksaan runtime tambahan.

**Gate keluar**

- Semua perubahan lokal dan commit di luar ref remote tercatat tanpa diubah.
- Setiap kandidat arsip memiliki daftar konsumen/dependensi yang sudah diperiksa atau ditandai belum diketahui.
- Tidak ada komponen diberi status “aman dihapus” hanya dari bukti tidak aktif.

### Fase 1 — Freeze perubahan baru

**Tujuan:** Menahan pertumbuhan scope selama baseline dan batas arsitektur diputuskan.

**Pekerjaan**

- Setelah persetujuan, umumkan freeze sementara untuk fitur dan repo yang masuk ruang lingkup.
- Perubahan perbaikan kritis, keamanan, dan operasi tetap dapat diajukan sebagai pengecualian; catat alasan, pemilik, dan dampaknya.
- Freeze tidak menghentikan service, job terjadwal, atau integrasi yang sudah berjalan.
- Jangan mengubah status repository di GitHub atau menutup akses tim tanpa keputusan terpisah.

**Gate keluar**

- Cakupan freeze, pemilik keputusan, pengecualian, dan waktu peninjauan disepakati.
- Tidak ada penghentian runtime atau perubahan GitHub yang tersirat dari freeze.

### Fase 2 — Tetapkan baseline dan batas `mcp/`

**Tujuan:** Menentukan apa arti `mcp/` sebagai titik acuan.

**Keputusan yang perlu dibuat**

- Pernyataan tujuan produk dan fungsi inti `mcp/`.
- Batas yang termasuk/tidak termasuk: server MCP, runtime agent, aplikasi domain, data, deployment, dan tooling pengembangan.
- Repo kanonik dan kepemilikan kode/config/data untuk tiap komponen.
- Klasifikasi: **aktif-kanonik**, **aktif-terintegrasi eksternal**, **on-demand**, **legacy masih diperlukan**, **eksperimental**, **kandidat arsip**, atau **tidak diketahui**.
- Kriteria menerima komponen baru dan kriteria mengakhiri atau mengarsipkan komponen.

**Keluaran**

- Keputusan arsitektur yang disetujui, bukan sekadar proposal.
- Matriks kepemilikan komponen dan diagram batas yang konsisten dengan manifest.
- Daftar kandidat perubahan yang memerlukan persetujuan tersendiri.

**Gate keluar**

- Tidak ada status atau owner komponen yang ambigu tanpa pemilik tindak lanjut.
- Perbedaan antara repo kanonik dan repo pendukung dijelaskan.

### Fase 3 — Dokumentasikan baseline dan rencana migrasi

**Tujuan:** Membuat baseline yang disetujui dapat dipahami sebelum pengarsipan atau reintegrasi.

**Pekerjaan**

- Catat keputusan Fase 2 sebagai dokumen arsitektur/ADR aktif; cantumkan keputusan yang digantikan beserta tautannya.
- Perbarui README root dan indeks dokumentasi menjadi ringkasan navigasi.
- Tandai proposal lama: tetap aktif, superseded, atau historis; jangan menghapus riwayat keputusan.
- Buat daftar perubahan berdasarkan komponen dan urutan dependensi, dengan tes, pemilik, risiko, dan rollback.

**Gate keluar**

- Pembaca dapat menemukan tujuan, repo kanonik, status komponen, manifest, dan prosedur operasi tanpa harus menyimpulkan dari beberapa proposal.
- Materi usulan dibedakan tegas dari keputusan yang berlaku.

### Fase 4 — Pengarsipan terkendali

**Tujuan:** Mengurangi jumlah repo/komponen aktif tanpa kehilangan sejarah atau memutus konsumen.

**Pekerjaan per kandidat**

1. Tampilkan bukti penggunaan, pemilik, konsumen, dependensi, dan dampak bila diarsipkan.
2. Tentukan apakah kode harus tetap menjadi submodule/dependensi, dipindahkan, atau hanya diarsipkan read-only.
3. Periksa backup dan akses pemeliharaan; pertahankan riwayat Git serta lokasi referensi.
4. Ajukan tindakan spesifik kepada pengguna untuk disetujui sebelum mengarsipkan repo remote, mengubah konfigurasi, memutus integrasi, atau menghapus berkas.
5. Terapkan satu kandidat per perubahan terbatas; verifikasi konsumen dan dokumentasi setelahnya.

**Larangan dan gate**

- Tidak ada `rm`/penghapusan massal, penghapusan branch, penimpaan submodule, atau perubahan remote tanpa persetujuan eksplisit.
- Jika konsumen atau owner tidak diketahui, status kandidat tetap **belum diputuskan**.
- Setelah tiap tindakan, tes dan pemeriksaan operasional yang relevan harus lulus sebelum kandidat berikutnya diproses.

### Fase 5 — Reintegrasi selektif ke `mcp/`

**Tujuan:** Memasukkan hanya kemampuan yang dibutuhkan baseline, dengan batas kepemilikan yang jelas.

**Pekerjaan**

- Reintegrasi dilakukan berdasarkan dependensi dan manfaat; tidak semua repo perlu digabung.
- Pilih lokasi berdasarkan domain dan kontrak arsitektur; hindari menyatukan kode hanya untuk mengurangi jumlah repo.
- Tetapkan strategi riwayat: mempertahankan repo sebagai dependency, migrasi dengan riwayat bila layak, atau porting dengan catatan asal dan verifikasi.
- Jalankan tes unit/integrasi, kontrak MCP, health check, dan pemeriksaan deployment yang relevan sebelum perubahan dinyatakan selesai.
- Perbarui manifest, dokumentasi, dan konsumennya pada perubahan yang sama atau fase terkoordinasi.

**Gate keluar**

- Pemilik, jalur build/test, konfigurasi, data, dan prosedur rollback jelas untuk komponen yang direintegrasikan.
- Tidak ada konsumen yang diam-diam bergantung pada salinan lama.

### Fase 6 — Rekonsiliasi SSOT dan pencegahan drift

**Tujuan:** Membuat dokumentasi akhir sesuai keadaan yang telah disetujui dan dapat dijaga tetap konsisten.

**Pekerjaan**

- Terapkan matriks SSOT Bagian 4 setelah batas sumber disetujui.
- Tinjau README, indeks docs, dokumen arsitektur, runbook, generated docs, proposal, dan instruksi agent.
- Hapus klaim duplikat yang mudah basi; ganti dengan tautan ke sumber kanonik atau hasil generated.
- Tandai dokumen dengan status dan tanggal: aktif, proposal, historis, atau superseded.
- Tambahkan pemeriksaan otomatis hanya bila pola repo mendukungnya: generated-doc drift, tautan internal, nama/port server, status legacy, dan duplikasi instruksi.
- Jika pemeriksaan runtime tidak tersedia, dokumentasikan perintah dan tandai status runtime belum diverifikasi; jangan membuat klaim statis.

**Gate keluar**

- Tidak ada dua dokumen aktif yang memberi status berbeda tentang komponen, port, atau model operasi yang sama.
- Manifest dan generated docs sinkron.
- Dokumen proposal lama tidak tampil sebagai norma aktif.
- README dan indeks mengarahkan ke dokumen yang benar tanpa menyalin detail normatif.

## 6. Kriteria Selesai Program

Program dianggap selesai setelah:

1. Tujuan dan batas arsitektur `mcp/` disetujui dan tersedia dalam dokumen kanonik.
2. Setiap repo/komponen di dalam cakupan memiliki status, owner, konsumen, dan lokasi sumber yang diketahui atau risiko/ketidakpastiannya tercatat.
3. Tidak ada commit lokal, perubahan worktree, atau sejarah yang dibuang tanpa persetujuan eksplisit.
4. Setiap kandidat arsip ditangani individual dengan bukti, persetujuan, dan verifikasi.
5. Komponen yang direintegrasikan lulus tes dan validasi operasional yang relevan.
6. Dokumen aktif menunjuk sumber kebenaran yang tepat; konflik penting sudah ditutup atau diberi status unresolved yang jelas.
7. Health check dan gate yang relevan dijalankan; hasil yang tidak dapat diverifikasi dilaporkan secara terbuka.
8. Layanan yang sedang berjalan tidak dihentikan sebagai efek samping konsolidasi.

## 7. Format Matriks Inventaris

Gunakan satu baris per repo atau komponen. Nilai status harus menyertakan bukti dan waktu pemeriksaan.

| Repo/komponen | Fungsi | Owner | Status konfigurasi | Status runtime (waktu/bukti) | Konsumen | Dependensi | Sumber kanonik | Tes/gate | Rekomendasi | Persetujuan |
|---|---|---|---|---|---|---|---|---|---|---|
| Diisi pada Fase 0 |  |  |  |  |  |  |  |  |  | Belum |

Gunakan `belum diketahui` jika buktinya belum cukup. Jangan mengubahnya menjadi `tidak dipakai` tanpa pemeriksaan konsumen.

## 8. Risiko dan Mitigasi

| Risiko | Mitigasi |
|---|---|
| Commit lokal atau perubahan belum dipublikasikan hilang | Inventaris read-only dahulu; jangan reset, clean, checkout/restore destruktif, atau push sebagai bagian otomatis rencana. |
| Repo arsip masih dipakai service atau workflow eksternal | Telusuri konfigurasi/konsumen dan minta konfirmasi owner sebelum tindakan per repo. |
| Freeze mengganggu perbaikan mendesak | Sediakan pengecualian terdokumentasi untuk keamanan, reliabilitas, dan insiden. |
| Baseline arsitektur hanya merapikan dokumen, bukan keadaan sistem | Cocokkan klaim dengan manifest, kode, tes, dan pemeriksaan runtime bertanggal. |
| Reintegrasi menghapus sejarah atau memperkenalkan regresi | Tentukan strategi riwayat, lakukan perubahan terbatas, tes, verifikasi konsumen, serta siapkan rollback. |
| “Satu dokumen” berubah menjadi dokumen besar yang sulit dipelihara | Tetapkan SSOT per jenis fakta dan tautkan sumber; generate ringkasan berulang bila memungkinkan. |
| Otomasi drift menghasilkan false positive atau menutupi konflik | Mulai dari pemeriksaan deterministik dan laporkan temuan; jangan otomatis menulis ulang dokumen atau menghapus konten. |

## 9. Log Kemajuan

Status di bawah mencatat pekerjaan aktual, bukan persetujuan otomatis untuk memulai fase berikutnya.

| Fase | Status | Bukti/keluaran terakhir | Langkah berikutnya |
|---|---|---|---|
| 0 — Inventaris dan baseline | **Berjalan; cakupan disepakati, owner/dependensi belum lengkap** | Pengguna menyetujui inventaris semua root Git, dengan target konsolidasi hanya platform MCP dan service runtime terkait. Laporan Orchestrator serta beberapa README dan konfigurasi consumer telah diperiksa. | Lengkapi owner, konsumen, dependensi, dan rekomendasi status tiap root Git secara read-only. |
| 1 — Freeze perubahan | Belum dimulai | Cakupan target ditentukan, tetapi freeze belum diumumkan atau diterapkan. | Tunggu Fase 0 selesai dan minta persetujuan eksplisit untuk kebijakan freeze serta pengecualiannya. |
| 2 — Baseline dan batas `mcp/` | Belum dimulai | Belum ada keputusan baru. | Menunggu Fase 0 dan keputusan pemilik proyek. |
| 3 — Dokumentasikan baseline | Belum dimulai | Proposal ini adalah panduan, bukan ADR yang disetujui. | Menunggu baseline Fase 2. |
| 4 — Pengarsipan terkendali | Belum dimulai | Tidak ada repo yang diarsipkan atau dihapus. | Perlu matriks dampak dan persetujuan spesifik per kandidat. |
| 5 — Reintegrasi selektif | Belum dimulai | Tidak ada kode yang dipindahkan. | Perlu baseline, rencana migrasi, tes, dan persetujuan spesifik. |
| 6 — Rekonsiliasi SSOT | Belum dimulai | Konflik dokumentasi awal sudah dicatat pada Bagian 2; belum diperbaiki. | Dilakukan setelah sumber kanonik disetujui. |

### Cakupan turunan — 3 Desember 2026

- Ditambahkan manifest [`config/knowledge-namespaces.json`](../../config/knowledge-namespaces.json) sebagai turunan Bagian 4 untuk namespace korpus knowledge index. Batas `platform`/`domain`/`archive` mengikuti inventaris root Git pada Bagian 9, dan `status` memakai kosakata Fase 2.
- Penegakan dilakukan di kode ([`servers/knowledge/namespace.py`](../../servers/knowledge/namespace.py) + tool `knowledge_index`/`knowledge_reindex`), bukan di prosa. Doktrin pemakaian: [`docs/04-operations/12-namespace-korpus-knowledge.md`](../04-operations/12-namespace-korpus-knowledge.md).
- Enam belas korpus terdaftar (9 platform, 6 domain `workspace/`, 1 arsip). Indeksasi massal **belum** dijalankan; menunggu keputusan korpus prioritas.
- Tidak ada repo yang diarsipkan/dihapus, tidak ada kode atau konfigurasi runtime yang dipindahkan, dan tidak ada service yang dihentikan.

### Snapshot inventaris awal — 1–2 Desember 2026

- Pemeriksaan ulang pada 2 Desember tidak menunjukkan perubahan pada ringkasan branch lokal: repo utama tetap `main`, 262 commit di depan ref `origin/main` yang tersimpan. Worktree memiliki banyak perubahan tracked dan untracked, termasuk kode, konfigurasi, dan dokumentasi. **Tidak ada perubahan tersebut yang ditimpa atau dibuang.** Status remote GitHub terkini belum terverifikasi.
- [`.gitmodules`](../../.gitmodules) mendeklarasikan `core` dan `deployments`. `core` lokal berada 2 commit di depan upstream dan memiliki perubahan lokal; `deployments` berada 3 commit di depan upstream. Repo `services/whatsapp-bot-ai` berada 20 commit di depan upstream.
- Teridentifikasi 13 root Git dalam workspace termasuk repo utama: submodule, repo dalam `services/`, repo arsip `storage/archive/legacy_modular_mcp`, serta sejumlah repo proyek di `workspace/`. Salah satu repo arsip memiliki perubahan tracked dan untracked yang belum diputuskan; beberapa repo workspace tidak memiliki upstream yang tercatat. Belum ada kesimpulan bahwa repo-repo tersebut aman diarsipkan.
- Batas direktori tidak sama dengan batas repo: `core/` dan `deployments/` adalah submodule; isi `services/` berada di repo root, kecuali `services/whatsapp-bot-ai/` yang merupakan root Git tersendiri pada snapshot ini. `workspace/` memuat delapan root Git yang ditemukan dan banyak direktori produk/proyek lain yang bukan root Git. Semua itu belum otomatis masuk cakupan konsolidasi.
- [`config/modular-servers.json`](../../config/modular-servers.json) mendefinisikan 11 server MCP. `python3 scripts/ops/mcp_servers.py status` melaporkan **10/11 healthy dan ready**; Orchestrator `:8010` listening tetapi tanpa respons health dalam batas waktu pemeriksaan awal. Laporan read-only [pemeriksaan Orchestrator](../../storage/reports/pemeriksaan-orchestrator-20261201.md) mengidentifikasi self-probe sebagai akar masalah yang dilaporkan: `config.py` memasukkan URL Orchestrator sendiri, `client.all_status()` memprobe semua entri, `client.health()` memakai `httpx.get` sinkron, dan `/health` memanggil `executor.preflight()`. Rantai kode tersebut cocok dengan pembacaan statis [config.py](../../servers/orchestrator/config.py), [client.py](../../servers/orchestrator/client.py), [executor.py](../../servers/orchestrator/executor.py), dan [main.py](../../servers/orchestrator/main.py). Tidak ada probe runtime tambahan, restart, atau perubahan service dalam tindak lanjut ini. Rekomendasi perbaikan laporan tidak diterapkan karena berada di luar Fase 0 dan memerlukan keputusan terpisah.
- Pengguna mengklarifikasi bahwa pemeriksaan berlangsung sekitar **18:00–18:15 WIB**; waktu **12:00–12:15 WIB** pada header laporan adalah salah ketik. Dengan koreksi ini, waktu proses mulai **18:05:26 WIB** konsisten dengan jendela pemeriksaan. Angka latensi dan log tetap bersumber dari laporan, bukan pengukuran ulang pada sesi ini.
- Penelusuran dokumentasi menemukan referensi monolit `core/mcp-unified` pada sejumlah dokumen arsitektur dan operasi. Referensi itu perlu diklasifikasikan sebagai aktif, instruksi usang, atau sejarah; tidak boleh diganti massal sebelum fungsi dokumennya diperiksa.
- Tidak ada freeze, pengarsipan, penghapusan, push, pemindahan kode, atau penghentian layanan yang dilakukan.

**Batas snapshot:** status repo adalah hasil pemeriksaan lokal pada saat tersebut. Status GitHub aktual, owner tiap repo, dan daftar seluruh konsumen runtime belum diverifikasi. Diagnosis runtime Orchestrator berasal dari laporan; pengukuran runtime tidak diulang.

### Daftar root Git yang ditemukan

Status di bawah adalah snapshot lokal yang diperiksa ulang pada 2 Desember. “Sinkron” hanya berarti tidak ada ahead/behind yang ditampilkan terhadap upstream lokal yang tercatat; itu bukan verifikasi bahwa remote GitHub mutakhir. Fungsi beberapa repo sudah diidentifikasi dari README/kode, tetapi owner dan cakupan konsolidasi belum ditetapkan.

| Root Git | Relasi/lokasi | Status branch saat inventaris | Kondisi lokal | Catatan cakupan |
|---|---|---|---|---|
| Repo MCP utama | Root `/home/aseps/MCP` | `main`, 262 commit di depan ref `origin/main` lokal | Worktree memiliki banyak perubahan tracked dan untracked | Kandidat repo kanonik; tidak ada perubahan lokal yang dibuang. |
| [`core/`](../../core/) | Submodule | `main`, 2 commit di depan `origin/main` | Ada perubahan lokal pada submodule | Relasi dan consumer perlu dipetakan. |
| [`deployments/`](../../deployments/) | Submodule | `main`, 3 commit di depan `origin/main` | Tidak ada perubahan lokal yang dilaporkan | Relasi dan consumer perlu dipetakan. |
| [`services/whatsapp-bot-ai/`](../../services/whatsapp-bot-ai/) | Repo bertingkat di `services/` | `main`, 20 commit di depan `origin/main` | Tidak ada perubahan lokal yang dilaporkan | Service; owner dan konsumen perlu dipetakan. |
| [`storage/archive/legacy_modular_mcp/`](../../storage/archive/legacy_modular_mcp/) | Repo di lokasi arsip | `workspace-antigravity`, tidak ada ahead/behind yang ditampilkan | Banyak perubahan tracked dan untracked | Jangan menyamakan label folder “archive” dengan repo yang aman dihapus/diarsipkan. |
| [`workspace/DASHTU-SUPD-II/`](../../workspace/DASHTU-SUPD-II/) | Repo proyek workspace | `main`, 1 commit di depan `origin/main` | Tidak ada perubahan lokal yang dilaporkan | README menjelaskan aplikasi React/FastAPI/SQLite tata usaha SUPD II; produk domain, bukan modul MCP menurut bukti yang dibaca. |
| [`workspace/Panitia-agustusan-2026/`](../../workspace/Panitia-agustusan-2026/) | Repo proyek workspace | `main`, sinkron dengan upstream lokal | Tidak ada perubahan lokal yang dilaporkan | Pohon berisi situs statis; tujuan dan owner belum terdokumentasi. |
| [`workspace/SIP-DADES-BAKEUDA/`](../../workspace/SIP-DADES-BAKEUDA/) | Repo proyek workspace | `master`, sinkron dengan upstream lokal | Tidak ada perubahan lokal yang dilaporkan | Aplikasi Next.js/Appwrite dengan OCR; `src/lib/mcpClient.ts` memakai default MCP `:8005`, sehingga menjadi konsumen suite MCP. |
| [`workspace/SIP-DADES-BAKEUDA/worker-repo/`](../../workspace/SIP-DADES-BAKEUDA/worker-repo/) | Repo bertingkat di proyek workspace | `main`, sinkron dengan upstream lokal | Tidak ada perubahan lokal yang dilaporkan | Worker OCR lokal/FastAPI; relasi build/deploy dengan aplikasi induk perlu dikonfirmasi. |
| [`workspace/SIP-DADES/`](../../workspace/SIP-DADES/) | Repo proyek workspace | `main`, upstream tidak tercatat | Tidak ada perubahan lokal yang dilaporkan | Situs proposal statis, terpisah dari aplikasi SIP-DADES-BAKEUDA. README berisi resep orphan/delete/force-push; instruksi berisiko itu tidak dijalankan dan perlu ditinjau sebelum panduan repo dipakai. |
| [`workspace/evaluasi-uu23-2014-toolkit/`](../../workspace/evaluasi-uu23-2014-toolkit/) | Repo proyek workspace | `main`, sinkron dengan upstream lokal | Tidak ada perubahan lokal yang dilaporkan | Toolkit verifikasi HITL berbasis HTML statis; README menyatakan tanpa service/port dan tanpa data sumber di repo. |
| [`workspace/ghs-keuangan/`](../../workspace/ghs-keuangan/) | Repo proyek workspace | `master`, upstream tidak tercatat | Tidak ada perubahan lokal yang dilaporkan | Aplikasi keuangan RT; README/script menghubungkan ekspor ringkasan publik ke `workspace/landingpage/`. |
| [`workspace/landingpage/`](../../workspace/landingpage/) | Repo proyek workspace | `main`, sinkron dengan upstream lokal | Tidak ada perubahan lokal yang dilaporkan | Situs statis yang menerima artefak ekspor keuangan dari GHS; konsumen/penerbit berpasangan, bukan komponen MCP. |

Daftar ini adalah inventaris lokasi Git, **bukan daftar kandidat penghapusan**. Tidak ada perubahan remote atau kode aplikasi yang dilakukan; hanya dokumen Proposal 25 ini yang diperbarui untuk mencatat kemajuan. Langkah inventaris berikutnya perlu menetapkan apakah repo workspace tersebut masuk cakupan konsolidasi, siapa pemiliknya, serta konsumen dan dependensinya.

### Integrasi dan konflik dokumentasi yang teramati

- `workspace/SIP-DADES-BAKEUDA` adalah konsumen yang terlihat pada kode: `src/lib/mcpClient.ts` memakai default `http://127.0.0.1:8005`. Proposal arsitektur lama juga merujuk konsumen ini ke server Knowledge.
- Repo proyek `workspace/` tidak setara dengan modul platform: misalnya DASHTU adalah aplikasi web tata usaha, SIP-DADES-BAKEUDA aplikasi pengelolaan keuangan dengan OCR, toolkit evaluasi UU 23 adalah alat verifikasi HITL mandiri, dan GHS Keuangan merupakan aplikasi domain yang mengekspor ringkasan ke landing page. Pemetaan ini berasal dari README/kode yang dibaca; owner dan batas tanggung jawab tetap perlu dikonfirmasi.
- `services/satria-mcp/src/config.py` memakai default `:8019` melalui `MCP_LEGAL_URL`/`MCP_UNIFIED_URL`, tetapi README dan docstring pada `upstream_bridge.py` masih menyebut monolit `:8000`; sebagian tes juga masih memakai `:8000` sebagai fixture. Ini perlu dipisahkan menjadi dokumentasi stale versus kebutuhan kompatibilitas tes, bukan diseragamkan secara mekanis.
- [Arsitektur ekosistem workspace](../02-architecture/23-the-factory-architecture-dan-ekosistem-workspace.md) membingkai sejumlah aplikasi sebagai “Product Layer” yang dihasilkan oleh platform. Bukti yang dibaca mendukung pemisahan repo aplikasi domain dari repo platform MCP; hubungan tidak otomatis berarti kode aplikasi harus digabung.
- Instruksi reset repo pada README `workspace/SIP-DADES` bertentangan dengan prinsip mempertahankan sejarah pada Proposal 25. Instruksi tersebut diperlakukan sebagai konten dokumentasi untuk ditinjau, bukan perintah operasional.
- Laporan Orchestrator yang dibaca ulang pada 2 Desember masih menampilkan header waktu `12:00–12:15 WIB`; klarifikasi pengguna `18:00–18:15 WIB` dicatat di proposal ini. Laporan sumber tidak diedit.

## 10. Keputusan dan Langkah Berikutnya

### Keputusan terkonfirmasi — 2 Desember 2026

- Inventaris mencakup semua root Git yang ditemukan di workspace.
- Target konsolidasi adalah platform MCP dan service yang terbukti menjadi bagian runtime; aplikasi domain dicatat sebagai produk/konsumen terpisah.
- Fase 0 dilanjutkan secara read-only.
- Layanan yang berjalan tidak dihentikan.

### Persetujuan yang masih diperlukan

1. Kebijakan freeze sementara: cakupan repo platform yang persis, durasi/peninjauan, dan pengecualian.
2. Baseline arsitektur, kepemilikan komponen, dan pemetaan SSOT.
3. Pengarsipan atau reintegrasi per kandidat setelah bukti dampak ditinjau.

**Persetujuan proposal ini tidak berarti izin untuk menghapus repo, mengarsipkan repo GitHub, mengubah konfigurasi, memindahkan kode, melakukan push, atau menghentikan service.** Tindakan tersebut harus diajukan kembali secara spesifik setelah bukti dan dampaknya tersedia.
