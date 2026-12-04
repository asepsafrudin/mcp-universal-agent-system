# Rencana Penyatuan Discovery Agent Skills dan Pengukuran Dampak

> **Tanggal:** 25 November 2026
> **Status:** 45 skills terindeks di MCP dan mirror native tersinkron; UI Copilot menampilkan 58 Skills setelah reload, sedangkan evaluasi task-level masih terbuka
> **Ruang lingkup:** Discovery, indeks, aktivasi, dan evaluasi Agent Skills untuk Copilot dan klien MCP workspace.

## 1. Ringkasan

Agent sudah menerima katalog tools dan metadata skill, tetapi ada beberapa jalur skill yang belum disatukan:

1. Agent Skills berbentuk direktori `SKILL.md`.
2. Registry prosedural MCP pada `skills/registry/` dan database SQLite.
3. Katalog skill yang dikenali oleh harness Copilot di VS Code.

Keberadaan skill pada salah satu jalur belum membuktikan skill itu dapat ditemukan dan diaktifkan oleh jalur lainnya. Proposal ini menyarankan sumber skill yang jelas, sinkronisasi yang dapat diperiksa, pemuatan bertahap, serta benchmark sebelum/sesudah perubahan.

**Tujuan bukan menambah jumlah skill**, melainkan membuat skill yang relevan lebih mudah ditemukan dan dipakai tanpa memuat instruksi yang tidak diperlukan.

## 2. Kondisi Saat Ini dan Bukti

| Area | Kondisi yang diamati | Dampak |
|---|---|---|
| Format Agent Skills | Panduan proyek menggunakan direktori berisi `SKILL.md`, frontmatter, serta materi pendukung opsional. | Sesuai pola Agent Skills, tetapi dukungan lokasi bergantung pada klien/harness. |
| Lokasi skill proyek | Skill berada di [`.agents/skills/`](../../.agents/skills/); empat entri kompatibilitas adalah symlink ke `.commandcode/skills/`. | `.github/skills/` disinkronkan sebagai mirror native Copilot; discovery UI tetap perlu diverifikasi pada sesi baru. |
| Registry MCP | Server skills mempunyai `skill_list`, `skill_recall`, `skill_load`, dan `skill_load_registry`. | Registry MCP dapat mencari/memuat skill yang sudah terdaftar, tetapi bukan bukti Copilot menampilkan skill itu sebagai native Agent Skill. |
| Sumber impor registry | [`skills/registry/`](../../skills/registry/) berisi definisi YAML; `load_registry` membaca `SKILL.md`, mengikuti hanya symlink skill kanonik di `.commandcode/skills/`, dan mengabaikan aset pendukung sebagai entri terpisah. | 45 Agent Skills sudah masuk ke namespace `workspace_agent_skills`; entri usang dilaporkan, tidak dihapus. |
| Koneksi server | Skills server terdaftar di [`.mcp.json`](../../.mcp.json) dan manifest domain di [`config/modular-servers.json`](../../config/modular-servers.json). | Koneksi MCP menyediakan tools; konfigurasi ini sendiri tidak membuktikan integrasi native MCP Skills Copilot aktif. |

Rujukan implementasi: [panduan authoring skill](../00-meta/08-agent-skill-authoring.md), [server skills](../../servers/skills/main.py), [tools registry skills](../../servers/skills/tools/), dan [modul database skills](../../servers/skills/tools/database.py).

## 3. Prinsip Desain

1. **Satu sumber kanonik untuk isi skill.** Hindari penyuntingan manual terhadap salinan skill yang sama di beberapa katalog.
2. **Kompatibilitas eksplisit per harness.** Uji lokasi dan mekanisme discovery Copilot, Codex, dan klien lain secara terpisah.
3. **Progressive disclosure.** Muat metadata untuk pencarian; muat `SKILL.md` hanya saat dipilih; muat referensi/aset hanya saat dibutuhkan.
4. **Indeks dapat dibangun ulang.** SQLite adalah indeks/runtime, bukan satu-satunya sumber kebenaran atas isi skill.
5. **Tidak ada aktivasi otomatis hanya karena ada file.** Skill baru perlu divalidasi, dipercaya, dan lolos uji relevansi.
6. **Tidak menjalankan instruksi/script eksternal saat indexing.** Proses indeks hanya membaca dan memvalidasi metadata; eksekusi script memerlukan alur terpisah dan persetujuan sesuai kebijakan.
7. **Kesalahan discovery terlihat.** Laporkan frontmatter tidak valid, nama duplikat, berkas hilang, atau kegagalan sinkronisasi; jangan abaikan diam-diam.

## 4. Arah Target

```text
Sumber skill kanonik (direktori Agent Skill)
            |
            +-- validasi frontmatter, nama, referensi, dan checksum
            |
            +-- sinkronisasi lokasi yang didukung oleh tiap harness
            |
            +-- indeks metadata -> pencarian/retrieval MCP
                                      |
                                      +-- muat SKILL.md saat dipilih
                                      +-- muat references/assets saat diperlukan
```

### Keputusan dan pagar arsitektur

- **Lokasi kanonik:** pertahankan sumber skill pada `.agents/skills/` (empat entri kompatibilitas tetap bersumber dari `.commandcode/skills/`); hasilkan mirror `.github/skills/` dengan skrip sync dan drift gate. Jangan edit mirror secara manual.
- **Peran registry MCP:** gunakan SQLite sebagai indeks metadata dan retrieval, bukan sumber salinan instruksi yang disunting terpisah.
- **Integrasi native Copilot:** utamakan dukungan filesystem native yang terdokumentasi. Evaluasi “Skills from MCP servers” sebagai opsi terpisah karena dokumentasi VS Code menyatakannya eksperimental dan memerlukan konfigurasi/trust klien.
- **Skema kompatibilitas:** pertahankan frontmatter standar Agent Skills. Field yang khusus MCP boleh berada di metadata tambahan, bukan mengganti format `SKILL.md`.
- **Pagar data:** `skill_load_registry` default ke `dry_run`; penghapusan entri usang tidak otomatis. Database workspace saat ini terlacak Git, jadi jangan melakukan apply ke database runtime sebelum impact ditinjau.

## 5. Rencana Implementasi Bertahap

### Fase 0 — Baseline dan matriks kompatibilitas

**Pekerjaan**
- Inventarisasi skill aktif di `.agents/skills/`, folder skill lain, dan `skills/registry/`.
- Untuk setiap harness sasaran, catat lokasi yang didukung, versi, mekanisme refresh, serta cara memverifikasi skill tersedia.
- Catat kondisi registry MCP: jumlah skill, sumber, duplikat, dan entri yang gagal dimuat.
- Jalankan benchmark dasar sebelum perubahan.

**Kriteria selesai**
- Matriks sumber → harness → status discovery terdokumentasi.
- Prompt benchmark dan rubrik penilaian dibekukan sebelum perubahan.
- Tidak ada berkas konfigurasi/runtime yang diubah pada fase audit.

### Fase 1 — Sumber kanonik dan validasi

**Pekerjaan**
- Tetapkan keputusan lokasi kanonik dan strategi kompatibilitas sesuai Bagian 4.
- Tetapkan aturan nama folder sama dengan `name`, `description` yang menyatakan fungsi dan pemicu, serta batas struktur referensi.
- Validasi frontmatter dan tautan ke berkas lokal; tandai duplikat nama dan path yang tidak didukung.

**Kriteria selesai**
- Keputusan sumber kanonik tercatat dan disetujui.
- Validator memberikan hasil yang dapat ditindaklanjuti dan gagal dengan jelas pada skill tidak valid.
- Belum ada perubahan perilaku aktivasi sebelum validasi lulus.
- **Hasil lokal:** 45 direktori skill di `.agents/skills/` tervalidasi, termasuk empat symlink kompatibilitas; frontmatter `code-and-ui-audit` diperbaiki agar YAML valid.

### Fase 2 — Sinkronisasi indeks Agent Skills ↔ MCP

**Pekerjaan**
- Tambahkan alur indeks yang membaca metadata `SKILL.md` dan mengaitkannya dengan isi serta path sumber.
- Hitung checksum sumber dan bandingkan isi terindeks untuk mengenali perubahan; laporkan entri usang tanpa menghapusnya.
- Pertahankan pencarian metadata melalui `skill_list`/`skill_recall`; muat instruksi lengkap hanya saat diminta.
- Sediakan mode pemeriksaan drift tanpa menulis dan ringkasan hasil: terindeks, berubah, hilang, duplikat, tidak valid.

**Kriteria selesai**
- Skill valid dari sumber kanonik dapat dicari dan dimuat melalui jalur MCP.
- Penghapusan/perubahan sumber terdeteksi; tidak ada entri lama yang dianggap valid tanpa status.
- Uji memastikan indexing tidak mengeksekusi script atau instruksi skill.
- **Hasil lokal:** implementasi mendukung preview/apply, checksum pada hasil, pelaporan entri usang, serta penolakan symlink di luar sumber tepercaya. Preview menghasilkan 4 insert, 41 unchanged, 0 update/error/stale; apply menambah empat skill sehingga namespace berisi 45 entri.
- **Efisiensi konteks:** `skill_recall` kini mengembalikan metadata saja; instruksi lengkap dimuat terpisah lewat `skill_load`. Uji karakter menunjukkan kandidat metadata 8.719 karakter dibanding 135.178 karakter jika seluruh template pada hasil retrieval ikut dikirim (sekitar 93,6% lebih kecil pada fixture ini; bukan hitungan token).

### Fase 3 — Integrasi dan refresh Copilot

**Pekerjaan**
- Verifikasi skill terlihat pada Copilot harness melalui lokasi native yang didukung.
- Dokumentasikan kapan sesi baru atau refresh diperlukan dan bagaimana memeriksa aktivasi.
- Bila menggunakan skills dari MCP server, aktifkan hanya melalui konfigurasi resmi, persetujuan trust, dan sesi baru; jangan menganggap tool `skill_load` sudah cukup untuk integrasi native.

**Kriteria selesai**
- Skill uji tampil pada UI/daftar skill dan dapat dipanggil pada sesi Copilot sasaran.
- Perubahan lokasi atau refresh tidak menghilangkan skill pada harness lain yang didukung.
- Kegagalan discovery menghasilkan diagnosis yang jelas.
- **Hasil lokal:** mirror `.github/skills/` dibuat dari 45 skill (118 berkas; cache Python dikecualikan). `make copilot-skills-check` memvalidasi isi dan drift. Setelah pengguna me-reload Windows, screenshot **Copilot · Customizations** menampilkan `Skills 58`, `MCP Servers 15`, dan `Tools 51`, menjadi bukti discovery skill pada UI aktif. Screenshot hanya menunjukkan jumlah; keanggotaan nama setiap skill belum diverifikasi satu per satu.

### Fase 4 — Benchmark, rollout, dan pemantauan

**Pekerjaan**
- Jalankan ulang prompt dan model yang sama dengan benchmark Fase 0.
- Bandingkan hasil discovery dan keberhasilan kerja, bukan hanya jumlah skill yang terindeks.
- Rollout bertahap; pantau false activation, skill usang, dan perubahan penggunaan token.

**Kriteria selesai**
- Ambang penerimaan Bagian 6 terpenuhi atau keputusan untuk iterasi/rollback terdokumentasi.
- Prosedur rebuild indeks, verifikasi skill, dan rollback tersedia bagi agent/operator lain.

## 6. Protokol Pengukuran

### Dataset awal

Mulai dengan **12 prompt tetap**: 6 prompt yang jelas membutuhkan skill tertentu dan 6 prompt serupa tetapi tidak semestinya mengaktifkan skill tersebut. Setiap prompt memiliki skill yang diharapkan (atau “tidak ada”), kondisi awal, dan rubrik hasil. Jika hasil terlalu bervariasi, tambah jumlah prompt/replikasi sebelum membuat klaim.

Jalankan baseline dan kandidat dengan model, tools, workspace, dan izin yang sama. Catat perubahan versi skill dan konfigurasi; jangan membandingkan run dengan lingkungan yang berbeda tanpa menandainya.

### Metrik dan ambang awal

| Metrik | Cara hitung | Ambang awal yang disarankan |
|---|---|---:|
| Recall discovery Top-3 | Prompt positif: skill yang diharapkan muncul di 3 hasil teratas / seluruh prompt positif | ≥ 90% |
| Aktivasi benar | Prompt positif: skill relevan benar-benar dipakai / seluruh prompt positif | ≥ 85% |
| False activation | Prompt negatif: skill tak relevan teraktifkan / seluruh prompt negatif | ≤ 10% |
| Keberhasilan tugas | Rubrik biner/bertingkat yang dinilai tanpa melihat konfigurasi eksperimen | Tidak turun; target awal +10 poin persentase |
| Perbaikan ulang | Jumlah koreksi atau percobaan ulang yang dibutuhkan | Tidak meningkat |
| Token dan latensi | Token input/output dan waktu per run jika telemetry tersedia | Laporkan median dan rentang; jangan klaim hemat tanpa data |

Ambang tersebut adalah **gate awal**, bukan klaim statistik universal. Laporkan jumlah sampel, variasi antar-run, serta tugas yang gagal. Jika telemetry token tidak tersedia, catat panjang metadata dan isi skill yang dimuat sebagai proksi dan tandai bahwa itu bukan token aktual.

### Hasil retrieval-only lokal

Perintah: `python scripts/ops/benchmark_agent_skill_discovery.py`
Dataset: 6 prompt positif dan 6 prompt negatif buatan untuk pengujian retrieval; database sementara, tidak mengubah `data/skills.sqlite`.

| Kondisi | Recall Top-3 positif | Recall Top-1 positif | False activation negatif | Karakter hasil |
|---|---:|---:|---:|---:|
| Registry YAML saja (baseline) | 1/6 (16,7%) | 1/6 (16,7%) | 0/6 (0%) | Metadata 1.794; full 3.366 |
| Registry + 45 Agent Skills | 6/6 (100%) | 5/6 (83,3%) | 0/6 (0%) | Metadata 8.719; full 135.178 |

Angka ini menunjukkan peningkatan **retrieval pada dataset kecil tersebut saja**. Benchmark belum mengukur keberhasilan tugas oleh model, token, latency, atau generalisasi ke prompt nyata; perlu diperluas sebelum rollout.
Skrip benchmark: [`scripts/ops/benchmark_agent_skill_discovery.py`](../../scripts/ops/benchmark_agent_skill_discovery.py).

### Rubrik hasil tugas

Nilai tiap tugas dengan rubrik yang ditetapkan sebelum run:

- ketepatan hasil terhadap kebutuhan prompt;
- kepatuhan terhadap prosedur yang diwajibkan skill;
- kelengkapan verifikasi dan pelaporan;
- tidak ada aktivasi/tool call yang tidak relevan atau berisiko.

## 7. Risiko dan Mitigasi

| Risiko | Mitigasi |
|---|---|
| Copilot harness tidak menemukan `.agents/skills/` | Uji dengan harness Copilot yang dituju; gunakan lokasi native atau sinkronisasi yang terverifikasi. |
| Isi ganda antara filesystem dan SQLite menjadi berbeda | Tetapkan filesystem kanonik, checksum, serta gate drift; hindari edit manual salinan indeks. |
| Deskripsi skill terlalu umum dan sering salah aktif | Tulis pemicu spesifik; gunakan prompt negatif dalam benchmark. |
| Skill ditemukan tetapi body terlalu panjang | Pertahankan instruksi inti ringkas dan pindahkan materi pendukung ke referensi on-demand. |
| Skill pihak ketiga berisi instruksi/script tidak aman | Review sebelum trust/aktivasi; indexing tidak menjalankan konten; izin eksekusi tetap terpisah. |
| Fitur MCP Skills berubah karena masih eksperimental | Jangan jadikan satu-satunya jalur produksi; gunakan filesystem-native path yang sudah diverifikasi sebagai fallback. |
| Klaim peningkatan dibuat dari sampel kecil | Nyatakan batas sampel; tambah prompt/replikasi dan ukur ulang sebelum rollout luas. |

## 8. Definition of Done

- [x] Keputusan sumber kanonik dan jalur mirror native disepakati.
- [x] Validator dan indeks memiliki uji untuk skill valid, metadata rusak, nama duplikat, perubahan, dan sumber symlink yang tidak dipercaya.
- [x] Proses indexing bersifat non-eksekusi dan melaporkan error secara eksplisit.
- [ ] Skill uji ditemukan dan dimuat pada Copilot harness yang dituju serta melalui registry MCP.
- [x] Benchmark retrieval baseline/kandidat, metrik, sampel, dan hasil tersimpan secara dapat direproduksi; evaluasi keberhasilan task masih terbuka.
- [x] Tidak ada false activation pada prompt negatif uji; tes akses registry yang sudah ada tetap lulus.
- [x] Dokumentasi menjelaskan refresh, preview/apply, pemeriksaan drift, dan perilaku aman terhadap konflik/usang.

**Batas rollout:** database [data/skills.sqlite](../../data/skills.sqlite) berisi 45 entri pada namespace `workspace_agent_skills`, dan mirror `.github/skills/` sudah tersedia. Pada koneksi MCP langsung, `skill_list` menampilkan 45 skill dan `skill_recall` mengembalikan metadata tanpa `prompt_template`; handshake stdio juga melewati `initialize`/`tools/list` dengan 7 tools. Screenshot UI setelah reload menunjukkan 58 Skills secara agregat, tetapi tidak memperlihatkan daftar nama. Dampak pada keberhasilan tugas, token aktual, dan latensi belum diukur.

## 9. Referensi

- Repository: [panduan authoring skill](../00-meta/08-agent-skill-authoring.md), [server skills](../../servers/skills/main.py), [database registry skills](../../servers/skills/tools/database.py), [konfigurasi MCP workspace](../../.mcp.json).
- Standar: [Agent Skills Specification](https://agentskills.io/specification).
- Copilot: [VS Code Agent Skills](https://code.visualstudio.com/docs/agent-customization/agent-skills), termasuk lokasi skill per harness, verifikasi, dan fitur eksperimental skills dari MCP.
- MCP: [Server Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools), untuk discovery tool melalui `tools/list`; mekanisme itu sendiri bukan bukti discovery Agent Skills native.
