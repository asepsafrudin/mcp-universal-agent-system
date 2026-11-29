# Sikerja Kemendagri Automation Pipeline

Repositori ini memuat otomatisasi (*End-to-End Pipeline*) cerdas berbasis Playwright untuk mengelola, menginput, dan memvalidasi rekaman laporan pekerjaan ke sistem Sikerja Kementerian Dalam Negeri Republik Indonesia.

## Entrypoint Produksi (Fase 2 — satu sumber logika)

Sejak 2026-11-29 seluruh aturan bisnis berada di paket `core/` dan hanya ada satu
entrypoint produksi:

```bash
# 1) validasi berkas sumber saja (tanpa browser)
/home/aseps/MCP/.venv/bin/python workspace/sikerja_kemendagri/run_laporan.py \
    --json workspace/sikerja_kemendagri/data/november.json --offline

# 2) hitung selisih terhadap portal tanpa mengirim data
/home/aseps/MCP/.venv/bin/python workspace/sikerja_kemendagri/run_laporan.py \
    --json workspace/sikerja_kemendagri/data/november.json --dry-run

# 3) eksekusi penuh + verifikasi ulang + laporan rekonsiliasi
/home/aseps/MCP/.venv/bin/python workspace/sikerja_kemendagri/run_laporan.py \
    --json workspace/sikerja_kemendagri/data/november.json
```

| Modul | Tanggung jawab |
|---|---|
| `core/loader.py` | Strict Ingestion + Future-Date Guard (tanpa narasi dummy) |
| `core/matcher.py` | Pencocokan tanggal + jam + kemiripan teks, konsumsi 1:1 |
| `core/skp.py` | Pemetaan uraian tugas *fail-closed* → `SKIP_UNMAPPED` |
| `core/state.py` | State atomik (`flock` + `os.replace`); korup = gagal keras |
| `core/portal.py` | Satu-satunya modul yang menyentuh Playwright; sapuan **semua tab status** |
| `core/runner.py` | Orkestrasi + laporan rekonsiliasi ke `storage/sikerja/reports/` |
| `core/verify.py` | Bandingkan state vs portal (matched / orphan / untracked / duplikat) |
| `core/compat.py` | Pembungkus runner lama (bawaan *dry-run*) |

Idempotensi tidak bergantung pada satu tab: laporan yang sudah **disetujui atau
ditolak** tetap dihitung sebagai "sudah ada". Bantuannya:

```bash
# ringkasan state (current vs legacy)
.venv/bin/python workspace/sikerja_kemendagri/state_tool.py stats
# pisahkan entri hash lama (dry-run; tambahkan --apply untuk menulis)
.venv/bin/python workspace/sikerja_kemendagri/state_tool.py archive-legacy
# audit drift state vs portal (butuh login)
.venv/bin/python workspace/sikerja_kemendagri/state_tool.py verify
```

## Verifikasi Hasil (Fase 4)

`INJECTED` bukan sukses — status akhir hanya ditetapkan lewat sapuan ulang:

| Status | Arti |
|---|---|
| `VERIFIED` | Terbukti ada di portal (slot persis, atau kemiripan ≥ ambang) |
| `UNVERIFIED` | Terkirim tetapi tidak terbukti → dikarantina + state `FAILED` |
| `FAILED` | Ditolak portal / error UI |
| `SKIP_UNMAPPED` | Tidak ada opsi SKP yang memenuhi ambang |

```bash
# jeda sebelum verifikasi & retry opt-in (bawaan 0 = anti-duplikat)
run_laporan.py --json data/november.json --settle 8 --retry-unverified 1
```

Skrip lama (`pipeline_sikerja.py`, `sikerja_injector.py`, `validator.py`,
`scripts/sikerja_injector.py`, `scripts/inject_oktober_sikerja.py`) kini hanya
pembungkus: injeksi nyata mensyaratkan `--live` eksplisit.

## Arsitektur Alur Kerja (*Workflow*)

```mermaid
flowchart TD
    Z[Fetch Source ID from GDrive] --> A[Load Source Data]
    A --> B{Ping Server}
    B -- Timeout/50x --> C[Abort Pipeline]
    B -- 200 OK --> D[Login Sikerja]
    D --> E[Fetch Existing Data]
    E --> F[Smart Diff Validation]
    F --> G{Is Data Missing?}
    G -- No --> H[Generate Final Report]
    G -- Yes --> I[Injection Loop]
    
    subgraph Injection Loop
    direction TB
    I1[Fill Form Fields] --> I2[Wait for #loadprosess]
    I2 --> I3[Intercept POST /home2/add]
    I3 --> I4{HTTP 200?}
    I4 -- No --> I5[Flag as Failed]
    I4 -- Yes --> I6[Mark Success]
    I5 --> I7[Check Next Record]
    I6 --> I7
    end
    
    I --> J[Post-Validation]
    J --> H
```

## Penjelasan Teknis Tiap Node

### 1. `[Z] Fetch Source ID from GDrive` & `[A] Load Source Data`
Fase pra-eksekusi di mana *pipeline* mengambil *Source File ID* dari dokumen Google Drive untuk mengunduh laporan kinerja bulanan. Setelah berhasil diunduh, skrip (`pipeline_sikerja.py`) mengurai data *source* (berformat JSON) yang didapatkan. Modul ini bertugas merapikan *formatting* tanggal (ISO ke `DD-MM-YYYY`) dan menambal kolom keterangan jika kosong.

### 2. `[B] Ping Server` & `[C] Abort Pipeline`
Mengingat *server* Sikerja sangat rentan terhadap *overload*, *pipeline* menerapkan *Pre-flight Check* menggunakan `page.request.get()`. Jika situs utama tidak merespon dalam 60 detik atau mengirimkan *error 50x*, eksekusi akan digugurkan secara elegan untuk mencegah penggantungan (*hanging*) tak berujung di tengah sesi.

### 3. `[D] Login Sikerja`
Otentikasi otomatis menuju `/admin` menggunakan kredensial yang disuntikkan secara dinamis (via *Environment Variables* `SIKERJA_USER_ASEP` dan `SIKERJA_PASSWORD_ASEP`). 

### 4. `[E] Fetch Existing Data`
Mekanisme ekstraksi tabel Sikerja secara utuh (*Data Scraping*). Skrip ini didesain kebal terhadap paginasi (*DataTables Pagination*) karena ia menggunakan JavaScript *injection* (`page.evaluate`) untuk mengeklik tombol "Halaman Selanjutnya" (#table_belum_diperiksa_next) secara iteratif hingga halaman terakhir, melampaui batasan HTML *hidden state*.

### 5. `[F] Smart Diff Validation` & `[G] Is Data Missing?`
Algoritma proteksi anti-duplikasi. Skrip melakukan pencocokan (*matching*) terhadap data sumber JSON dengan data tabel yang sukses diekstrak. Hanya baris yang **belum ada** di *database* Sikerja yang akan dilewatkan ke tahap Injeksi, mengamankan pengguna dari penumpukan data.

### 6. `[Injection Loop]`
Fase kritis penyuntikan data. Proses ini dilengkapi sistem **Network Traffic Validation**:
*   `[I1] & [I2]` : Seleksi form dan pengisian *textarea* menggunakan API Playwright murni. Skrip juga dikonfigurasi untuk terus memantau elemen _overlay_ `#loadprosess` (tabir *loading* dari server Sikerja) dan hanya mengeksekusi klik saat _overlay_ benar-benar musnah dari DOM HTML.
*   `[I3], [I4], [I5], [I6]` : Saat tombol "Simpan" ditekan, skrip tidak menggunakan jeda waktu statis (seperti `time.sleep()`), melainkan menyadap jaringan untuk menangkap paket HTTP POST yang dikirimkan ke `/transaksi/home2/add`. Keberhasilan injeksi baris murni ditentukan berdasarkan balasan HTTP dari *server*, bukan perubahan antarmuka UI.

### Catatan Teknis / *UI Behavior* (Sikerja Kemendagri)

1. **Redireksi Pasca-Penghapusan Data (*Redirect After Delete*)**: Saat sebuah baris rekaman pada tab "Tahap Belum Diperiksa" (atau tabel mana pun) dihapus, antarmuka web Sikerja **tidak** secara statis memuat ulang tabel tersebut. Peladen Sikerja justru akan secara otomatis memicu *redirect* atau memuat form "Tambah Data Kinerja" (mengarah ke URL/view `add`). 
   - **Implikasi Pipeline**: Modul otomatisasi (*script*) yang bertugas memanipulasi atau menghapus tabel secara sekuensial (misalnya pembersihan data ganda/redundan) **wajib** menyertakan instruksi navigasi ulang ke tab tabel semula (mengeksekusi `page.goto` ke indeks tabel atau mengklik `#tab_belum_diperiksa` lagi) setiap kali satu siklus "Hapus" dieksekusi. Tanpa langkah ini, iterasi berikutnya akan kehilangan konteks DOM dan gagal (DOM *ElementNotFound*).

2. **Perilaku Anomali Pasca-Penyimpanan (*Post-Submit UI Glitch*)**: Berdasarkan temuan visual, setelah formulir "Tambah Data Kinerja" berhasil di-*submit*, peladen Sikerja memuat ulang halaman di URL `.../transaksi/home2/add` (tab "Tambah Data Kinerja" tetap menyala kuning), **TETAPI konten yang dirender di bawahnya justru adalah tabel "Tahap Belum Diperiksa"**, bukan *form* kosong!
   - **Implikasi Pipeline**: *Script* dilarang keras berasumsi bahwa ia masih berada di dalam *form* setelah menekan tombol Simpan. Di dalam `pipeline_sikerja.py`, kita telah mengamankan ini dengan mewajibkan pemanggilan `page.goto(".../transaksi/home2")` secara absolut pada awal setiap iterasi *loop* penambahan data (memaksa *hard-reset* state tampilan). Jika tidak, sistem akan gagal menemukan elemen isian form (seperti `#tgl_mulai` atau `#jam_mulai`).

### 7. `[J] Post-Validation`
Setelah proses injeksi seluruh sisa data (seperti 8 data yang terlewat) selesai, *pipeline* tidak serta-merta mempercayai balasan HTTP 200 dari fase sebelumnya. Skrip akan kembali menjalankan Node `[E]` (membaca ulang seluruh tabel) untuk membuktikan apakah *database* benar-benar menerima baris tersebut, atau justru membuangnya diam-diam (*silent drop*) akibat deteksi duplikasi *backend*.

### 8. `[H] Generate Final Report`
Mencetak CLI Report ke *terminal* berisi: Total Data Sumber, Total Data yang terbukti ada di Sikerja, dan Residu Data yang harus diperbaiki secara manual oleh pengguna.

## Direktori Tools & Skills Agent
Agar asisten AI (*Agent*) selanjutnya dapat mengenali dan mengeksekusi *pipeline* Sikerja ini dengan akurasi tinggi, berikut adalah daftar referensi *tools* dan *skills* terkait yang berinteraksi dalam sistem ini:

### Required Skills
1. **`mcp-etl-operator`**: Digunakan sebagai pedoman operasional untuk mengeksekusi integrasi *pipeline* data (seperti injeksi Sikerja bulanan ini) secara aman dengan *preflight checks*.
2. **`managing-python-dependencies`**: *Skill* wajib sebelum menjalankan `pipeline_sikerja.py` agar AI selalu mengecek ketersediaan paket `playwright` dan `python-dotenv` di dalam *virtual environment*.
3. **`accidental-data-loss-prevention`**: Protokol *guardrails* yang mencegah terjadinya *duplicate request* massal ke server Sikerja tanpa konfirmasi ulang.

### Technical & System Tools
1. **`run_command`**: Mengeksekusi `/home/aseps/MCP/.venv/bin/python workspace/sikerja_kemendagri/pipeline_sikerja.py --json <path_to_data>`.
2. **`view_file` / `read_file`**: Digunakan untuk membaca _file_ sumber `.json` atau hasil *output log* dari proses sebelumnya.
3. **`mcp_health_check`** / **`run_shell`**: Jika terjadi *timeout* di node `[B] Ping Server`, AI akan menggunakan *tool* jaringan untuk melacak status *downtime* server Kemendagri dari perspektif *host* lokal.

---

## Pipeline Data Mentah → `data/<periode>.json` (2026-11-29)

Sebelum injeksi, berkas mentah diproses menjadi dataset 5 kolom oleh empat CLI di
`scripts/sikerja/` (tidak menyentuh portal):

```bash
# 1) index kejadian dari folder berkas mentah (OCR 300 DPI bila pindaian)
.venv/bin/python scripts/sikerja/build_raw_index.py \
  --sumber "/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/November" --periode "November 2026"

# 2) kejadian dari basis data SRIKANDI (read-only; surat_masuk + verifikasi_naskah)
.venv/bin/python scripts/sikerja/import_srikandi_events.py --periode "November 2026"

# 3) dataset 5 kolom + jejak penempatan + daftar tanpa slot
.venv/bin/python scripts/sikerja/build_laporan_dataset.py \
  --index storage/sikerja/source/november-2026-raw/index.json \
  --tambahan storage/sikerja/source/november-2026-raw/srikandi-events.json \
  --pilihan storage/sikerja/source/november-2026-raw/pilihan-slot.json \
  --periode "November 2026" --keluaran workspace/sikerja_kemendagri/data/november.json

# 4) validasi (wajib)
.venv/bin/python workspace/sikerja_kemendagri/run_laporan.py \
  --json workspace/sikerja_kemendagri/data/november.json --offline

# 5) ekspor untuk dibaca manusia (xlsx/docx/md; PDF via LibreOffice)
.venv/bin/python scripts/sikerja/export_dataset.py \
  --data workspace/sikerja_kemendagri/data/november.json \
  --penempatan storage/sikerja/source/november-2026-raw/penempatan.json \
  --tanpa-slot storage/sikerja/source/november-2026-raw/tanpa-slot.json \
  --periode "November 2026" --keluaran storage/sikerja/source/november-2026-raw/ekspor
```

Rujukan aturan & keputusan: `config/sikerja/taksonomi-skp.json`,
`docs/03-development/taksonomi-skp.md`, dan `storage/reports/sikerja-november-2026-rekonsiliasi.md`.
