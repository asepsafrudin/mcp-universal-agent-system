# 28 — Tata Kelola Perubahan Arsitektur MCP dan Repository

> Panduan operasional untuk menjaga arsitektur, dokumentasi, task, dan repository
> MCP tetap konsisten. Peran di bawah adalah tanggung jawab fungsional; nama
> pemilik setiap repository/modul harus ditetapkan berdasarkan bukti, bukan asumsi.

## 1. Tujuan dan cakupan

Panduan ini mengatur perubahan yang berdampak pada batas layanan MCP, transport,
manifest, port, dependensi, storage, integrasi, repository, dan konsumennya.
Tujuannya adalah memastikan setiap perubahan dapat ditelusuri dari keputusan
hingga rilis, memiliki pemilik, diuji pada batas yang tepat, dan disertai
dokumentasi yang relevan.

Panduan ini tidak memberi izin untuk mengubah remote GitHub, branch protection,
secret, menjalankan atau menghentikan layanan, mengarsipkan repository, atau
melakukan operasi Git yang memerlukan persetujuan. Perubahan seperti itu tetap
mengikuti aturan kanonik workspace dan persetujuan pemilik yang berwenang.

## 2. Prinsip kebenaran dan rekam jejak

Satu sumber kebenaran ditetapkan **per jenis fakta**; README dan indeks menjadi
navigasi, bukan salinan tandingan.

| Fakta | Sumber kanonik | Perlakuan dokumentasi |
|---|---|---|
| Aturan kerja agent dan batas keselamatan | [`.agents/AGENTS.md`](../../.agents/AGENTS.md) | Jangan menyalin aturan menjadi versi yang berpotensi drift. |
| Identitas, modul, dependensi, port deklaratif, dan mode operasi server MCP | [`config/modular-servers.json`](../../config/modular-servers.json), sesuai cakupannya | Jangan menyalin inventaris server secara manual; periksa generated-doc drift. |
| Alokasi port | [`config/port-registry.json`](../../config/port-registry.json) | Manifest dan runbook harus konsisten dengan registry. |
| Arsitektur dan keputusan yang disetujui | Dokumen arsitektur/rekam keputusan aktif di `docs/02-architecture/` | Proposal belum menjadi keputusan. Keputusan yang diganti ditautkan, tidak dihapus dari sejarah. |
| Status dan siklus hidup task | File task dan [`tasks/tasks_manifest.json`](../../tasks/tasks_manifest.json) | Task mencatat pekerjaan, owner, dependensi, dan bukti; task bukan pengganti keputusan arsitektur. |
| Keadaan runtime pada waktu tertentu | Hasil health/status bertanggal | Jangan menyatakan service aktif/sehat hanya berdasarkan konfigurasi statis. |
| Repository, upstream, dan commit yang dikonsumsi | `.gitmodules` untuk Git submodule; konfigurasi repository pada masing-masing checkout untuk repository lain | Catat commit/tag yang benar-benar diuji. Jangan mengikuti branch tip secara implisit. |

Generated documentation diperbarui melalui generator atau sumber yang ditetapkan,
bukan diedit manual. Bila otoritas suatu fakta belum jelas, catat konflik dan
pemilik tindak lanjut; jangan memilih sumber secara diam-diam.

## 3. Peran dan akuntabilitas

Peran berikut dapat dipegang orang yang sama pada perubahan kecil, tetapi
akuntabilitasnya tetap harus jelas pada task atau pull request.

| Peran | Tanggung jawab |
|---|---|
| **Peminta / Product atau System Owner** | Menetapkan tujuan, prioritas, risiko yang dapat diterima, serta menyetujui perubahan batas layanan, breaking change, dan perubahan siklus hidup. |
| **Pemilik Arsitektur MCP** | Menilai kesesuaian lintas-server, memilih atau memperbarui keputusan arsitektur, menyelesaikan konflik SSOT, dan memastikan konsumen serta dampak migrasi terpetakan. |
| **Author / Change Owner** | Menyiapkan task dan bukti, mengubah kode pada repository yang benar, memperbarui docs yang terdampak dalam rangkaian perubahan yang sama, menjalankan gate, dan menghubungkan hasil ke PR/commit. |
| **Maintainer Modul / Upstream** | Meninjau dan merilis perubahan pada repository kanonik modul; menjaga kontrak publik, kompatibilitas, changelog, dan CI repository tersebut. |
| **Integrator Repository Hub** | Meninjau perubahan upstream yang dikonsumsi hub, mengunci versi/commit, memperbarui gitlink submodule atau referensi dependensi, dan menguji integrasi konsumen. |
| **Docs Maintainer** | Membantu mendeteksi drift dan mengusulkan perubahan dokumentasi berdasarkan sumber yang dapat diverifikasi. Peran ini bukan pengganti owner arsitektur atau reviewer kode. |
| **Task Owner / Supervisor** | Menjaga status task dan manifest sesuai lifecycle task; menghubungkan task dengan keputusan, PR, commit, hasil tes, serta laporan penutupan. |

Nama atau akun pemilik tiap peran/repository belum ditetapkan oleh tabel ini.
Sebelum perubahan lintas-repo disetujui, tentukan owner yang berwenang atau
catat sebagai blocker pada task.

## 4. Pengelolaan repository dan kepemilikan modul

### 4.1 Inventaris dan status repository

Untuk setiap repository atau modul yang menjadi dependensi arsitektur, catat
setidaknya:

- nama dan path lokal;
- tipe: hub/monorepo, submodule, repository bertingkat, mirror, atau konsumen;
- URL repository kanonik dan upstream, bila ada;
- scope kode/data yang dimiliki dan konsumennya;
- owner/maintainer yang dapat menyetujui perubahan;
- default branch, strategi rilis, dan aturan kompatibilitas yang terverifikasi;
- versi atau commit yang dipin oleh hub;
- gate dan bukti pemeriksaan terakhir;
- status lifecycle: aktif, deprecated, retired, atau archived, beserta tanggal
  dan keputusan yang mendasarinya.

Catat `belum diketahui` apabila owner, upstream, atau status belum diverifikasi.
Inventaris awal dan batas konsolidasi lintas-repo dirinci dalam [Proposal
Konsolidasi Repository dan SSOT](../09-proposals/25-rencana-konsolidasi-repo-dan-single-source-of-truth.md);
proposal tersebut tetap berstatus panduan berjalan, bukan izin untuk
mengarsipkan atau memindahkan repository.

### 4.2 Hub, submodule, dan sumber resmi

Bukti hubungan Git yang saat ini tercatat:

| Komponen | Hubungan yang diketahui | Aturan perubahan |
|---|---|---|
| Repository hub | `asepsafrudin/mcp-universal-agent-system` | Mengelola `servers/`, manifest, dokumentasi, dan integrasi yang memang dimiliki hub. |
| `core/` | Git submodule `asepsafrudin/mcp-core-unified` | Perubahan pada kode submodule dibuat dan ditinjau di repository upstream; hub mengonsumsi commit submodule yang telah diuji. |
| `deployments/` | Git submodule `asepsafrudin/mcp-service-connectors` | Perubahan pada kode submodule dibuat dan ditinjau di repository upstream; hub mengonsumsi commit submodule yang telah diuji. |
| `servers/` | Suite MCP kanonik yang berada di repository hub | Tidak ada pemetaan ke repository eksternal terpisah yang dinyatakan oleh `.gitmodules`; jangan membuat sinkronisasi dua arah tanpa keputusan dan owner yang disetujui. |
| `services/modular-mcp/` | Checkout legacy/deprecated bila masih ada | Bukan sumber stack MCP aktif; jangan menganggap repository serupa di GitHub otomatis sebagai upstream kanonik. |

`.gitmodules` membuktikan URL submodule, bukan identitas maintainer manusia,
aturan branch protection, atau kebijakan rilis. Verifikasi informasi tersebut
di repository kanonik sebelum menjadikannya prosedur wajib.

### 4.3 Alur perubahan lintas-repository

1. Buat satu task induk untuk hasil lintas-repo; buat task turunan bila tiap
   repository memerlukan owner, review, urutan, atau gate yang berbeda.
2. Tentukan repository pemilik perubahan dan sumber kanonik sebelum mengedit.
   Jangan mengubah salinan hub bila source of truth berada di upstream, dan
   jangan mengirim perubahan `servers/` ke repository lama tanpa keputusan.
3. Buat perubahan dan PR pada repository pemilik; jalankan CI dan tes kontrak
   modul di sana. Untuk API/tool yang dipakai konsumen, dokumentasikan perubahan
   kompatibilitas, deprecation, migrasi, dan rollback.
4. Setelah upstream menerima perubahan, konsumsi release/tag atau commit spesifik
   yang telah ditinjau. Untuk submodule, perbarui gitlink di hub secara eksplisit;
   jangan menjalankan update ke branch tip tanpa review.
5. Jalankan gate integrasi hub dan tes konsumen yang terdampak. Perbarui manifest,
   indeks/generated docs, runbook, dan catatan keputusan bila memang berubah.
6. Tutup task dengan tautan PR/commit di setiap repository, versi/commit yang
   dikonsumsi, hasil pemeriksaan, serta status migrasi konsumen.

Perubahan atau push ke remote hanya dilakukan oleh pihak berwenang dan setelah
persetujuan sesuai aturan workspace. Mengubah URL remote, mengarsipkan repo,
menghapus branch, atau memindahkan kode memerlukan persetujuan eksplisit terpisah.

## 5. Siklus perubahan arsitektur

### Tahap A — Intake dan klasifikasi

Catat tujuan, peminta, owner perubahan, repository, server/consumer terdampak,
dan alasan perubahan. Klasifikasikan:

- **Dokumentasi/patch internal** — tidak mengubah kontrak atau batas runtime.
- **Perubahan komponen** — mengubah implementasi satu server atau adapter tanpa
  mengubah kontrak publik.
- **Perubahan arsitektur** — mengubah ownership, transport, dependency,
  deployment, storage, atau alur lintas-server; memerlukan rekam keputusan.
- **Breaking/lifecycle** — memutus kompatibilitas, memindahkan sumber kanonik,
  atau men-deprecate/retire layanan/repository; memerlukan persetujuan owner dan
  rencana migrasi.
- **Emergency** — perbaikan insiden dengan risiko waktu; catat alasan, approver,
  dampak dan rollback pada task/PR, lalu lengkapi rekam keputusan sebelum task
  ditutup.

### Tahap B — Task dan keputusan

Sebelum implementasi, task harus memuat:

- konteks dan hasil yang diharapkan;
- owner yang bertanggung jawab dan reviewer/approver;
- repo, modul, consumer, data, dan konfigurasi terdampak;
- dependensi dan urutan rollout;
- kriteria penerimaan yang dapat diuji;
- risiko keamanan, privasi, reliabilitas, biaya, observabilitas, dan rollback;
- tautan ke proposal/rekam keputusan yang berlaku.

Untuk perubahan arsitektur atau breaking change, dokumentasikan alternatif,
trade-off, keputusan, status, approver, tanggal, konsekuensi, dan rencana
migrasinya di `docs/02-architecture/`. Gunakan status **proposed** untuk usulan
yang belum disetujui, **accepted** untuk keputusan berlaku, dan **superseded**
untuk keputusan yang diganti. Task melacak pelaksanaan; keputusan normatif
tetap berada pada rekam keputusan arsitektur.

### Tahap C — Implementasi dan perubahan docs

Implementasikan dalam PR kecil yang bisa ditinjau, pada repository pemilik kode.
Perbarui dokumentasi dalam PR yang sama sejauh mungkin. Minimal periksa:

- README/index yang menautkan atau merangkum komponen;
- dokumen arsitektur dan rekam keputusan;
- manifest mesin dan dokumen yang dihasilkan;
- kontrak tool/API, konfigurasi dan contoh;
- deployment, health check, runbook, security, dan rollback;
- task, checklist rilis, serta dokumentasi konsumen lintas-repo.

README dan proposal tidak boleh menjadi salinan manual daftar server, port, atau
status runtime. Tandai dokumen yang sudah tidak normatif sebagai historis atau
superseded dan tautkan ke penggantinya; jangan hapus riwayat keputusan.

### Tahap D — Review, validasi, dan rilis

Reviewer memastikan owner benar, bukti menguatkan klaim, dampak consumer
ditangani, dan docs sesuai implementasi. Jalankan subset gate sesuai perubahan:

| Jenis perubahan | Pemeriksaan minimum |
|---|---|
| Manifest atau inventaris server MCP | `make docs-drift-check` dan tes manifest terkait. |
| Task atau lifecycle task | `make tasks-check`. |
| Tool, transport, atau kontrak server | `make contract-check` dan tes domain terkait. |
| Perubahan kode lebih luas | `make gate`; gunakan health check untuk validasi runtime bila dibutuhkan dan diizinkan. |
| Sebelum merge PR | `make premerge PR=<nomor>` atau gate PR yang berlaku; periksa required checks pada [`config/ci-required-checks.json`](../../config/ci-required-checks.json). |

Gate memverifikasi cakupan yang disebutkan, bukan seluruh kebenaran arsitektur.
Catat gate yang gagal, dilewati, atau tidak dapat dijalankan secara terbuka.
Setelah merge/release, perbarui pin versi di consumer/hub, tutup task dengan
bukti, dan pantau rollout serta rollback sesuai runbook.

## 6. Pemeliharaan docs dan task

- **Docs** adalah panduan operasional/arsitektur yang ditinjau bersama kode.
  Satu fakta memiliki satu sumber kanonik; indeks menautkan, generated docs
  diregenerasi, dan klaim status runtime selalu bertanggal.
- **Tasks** adalah catatan kerja dan audit trail: setiap task punya owner,
  status, dependensi, acceptance criteria, dan bukti penyelesaian. Hubungkan
  task dengan keputusan, repository, PR, commit, dan release yang relevan.
- **Docs Maintainer** menjalankan audit drift dan mengusulkan perbaikan
  dokumentasi. Task Owner/Supervisor menjaga lifecycle dan manifest task.
  Jangan memberikan hak tulis task atau repository kepada Docs Maintainer hanya
  karena ia membaca perubahan kode.
- **Review berkala** memeriksa status dokumen, pin upstream, status deprecated,
  repo/owner yang belum diketahui, generated-doc drift, serta task/PR yang belum
  ditutup. Hasil review menjadi laporan dengan temuan, owner tindak lanjut, dan
  referensi bukti.

Persona Docs Maintainer dan runner yang ada belum membuktikan bahwa jadwal audit
berjalan aktif. Jangan mengklaim audit otomatis berlangsung sampai jadwal
terdaftar dan hasil eksekusinya terverifikasi. Penyesuaian persona, runner, atau
cron adalah perubahan terpisah yang memerlukan review dan gate tersendiri.

## 7. Definition of Done perubahan arsitektur

Perubahan dapat dinyatakan selesai bila:

1. Owner perubahan, pemilik keputusan, repository pemilik kode, dan konsumen
   terdampak diketahui atau ketidakpastiannya tercatat dengan owner tindak lanjut.
2. Keputusan arsitektur disetujui dan ditautkan bila perubahan menyentuh batas,
   dependency, kontrak, atau lifecycle.
3. Kode, manifest, generated docs, dan dokumentasi normatif konsisten.
4. PR/commit/release dan pin dependency/submodule dapat ditelusuri.
5. Gate yang relevan lulus atau pengecualiannya disetujui dan dicatat.
6. Task memiliki bukti tes, status rollout, serta rollback atau alasan mengapa
   rollback tidak relevan.
7. Tidak ada perubahan remote, repository, service, atau konfigurasi sensitif
   yang dilakukan di luar persetujuan dan cakupan yang disepakati.

## Referensi

- [Ikhtisar arsitektur MCP aktif](./01-system-overview.md)
- [Alur developer satu jalur](./26-alur-developer-satu-jalur.md)
- [Inventaris MCP hasil generate](../generated/mcp-stack.md)
- [Proposal Konsolidasi Repository dan SSOT](../09-proposals/25-rencana-konsolidasi-repo-dan-single-source-of-truth.md)
- [Task Management System](../../tasks/README.md)
- [Required CI checks](../../config/ci-required-checks.json)
