# Proposal: Peningkatan Kemampuan Agentic Satria (LibreChat) — Integrasi Domain SAKIP/LKjIP, Manajemen Risiko (SPIP), dan *Fraud Risk*

> **Versi:** 1.0.0  
> **Tanggal:** 22 Desember 2026  
> **Status:** Draft Proposal (Menunggu Persetujuan sebelum Implementasi)  
> **Target Platform:** LibreChat (`services/librechat` `:3080`) + Suite MCP Modular (`satria-mcp` `:8107`, `mcp-office` `:8017`, `mcp-ula` `:8018`)  
> **Sumber Penelitian:**
> - Laporan riset internal: [`storage/reports/RISET-PENINGKATAN-SATRIA-SAKIP-MR-20261222.md`](../../storage/reports/RISET-PENINGKATAN-SATRIA-SAKIP-MR-20261222.md)
> - Percakapan riset awal (`a1df5238-d28f-4dcd-a8a1-9dac54fc3daf`, sintesis `L19`–`L21`) — 5 rangkaian berkas sumber
> - Sampel nyata Dit. SUPD IV (sesi `5f8eae3d-4820-4f48-983d-f69d544dde00`) — 4 berkas MR 2025 & *Fraud Risk* 2026
> **Dokumen Terkait:** [`18-librechat-gemini-ux-audit-dan-rencana-implementasi.md`](./18-librechat-gemini-ux-audit-dan-rencana-implementasi.md) · [`24-roadmap-tooling-inspeksi-dokumen-office.md`](./24-roadmap-tooling-inspeksi-dokumen-office.md) · [`31-anti-ai-slop-quality-gate-arsitektur-mcp.md`](./31-anti-ai-slop-quality-gate-arsitektur-mcp.md) · [`35-custom-interactive-form-librechat.md`](./35-custom-interactive-form-librechat.md) · [`docs/generated/mcp-stack.md`](../generated/mcp-stack.md)

---

## 1. Latar Belakang & Ringkasan Eksekutif

Agent **Satria (LibreChat)** di ekosistem MCP Unified Hub telah memiliki 5 persona spesialis (`Build & Diagram`, `Riset Regulasi`, `Audit & Ekstraksi`, `Draft Naskah`, dan `Loket ULA Bangda`) yang terhubung ke suite MCP modular (`satria-free`/`satria-pro` `:8107`, `mcp-office` `:8017`, dan `mcp-ula` `:8018`).

Berdasarkan analisis **9 rangkaian berkas nyata** di lingkungan Ditjen Bina Pembangunan Daerah (khususnya Direktorat SUPD IV), ditemukan dua kebutuhan mendasar:

1. **Integrasi Lintas Domain:** Dokumen **SAKIP/LKjIP (LAPKIN)**, **Manajemen Risiko (SPIP Formulir 1–9)**, dan **Risiko Kecurangan (*Fraud Risk* Permendagri Nomor 9 Tahun 2025)** berbagi tulang punggung yang sama:

```mermaid
flowchart TD
    A["UKE I → UKE II"] --> B["Sasaran Program (IKP) → Sasaran Kegiatan (IKK)"]
    B --> C["Peta Lintas Fungsi / Proses Bisnis (DAGRI-01 s.d. DAGRI-14)"]
    C --> D["Manajemen Risiko (SPIP)<br/>Ex-Ante & On-Going · Formulir 1–9"]
    C --> E["Fraud Risk Assessment<br/>Integritas · Permendagri 9/2025"]
    C --> F["LAPKIN / LKjIP (SAKIP)<br/>Ex-Post · Bab I–IV + Reviu APIP"]
    D -. "RCA, RTP & status mitigasi" .-> F
    E -. "Kode DAGRI-xx.xx.CFM.xx" .-> D
```

2. **Pola Cacat Berulang yang Membutuhkan Validasi Deterministik:** Dokumen draf yang beredar di unit kerja secara konsisten mengandung cacat struktural, inkonsistensi angka lintas-tabel, sisa *copy-paste* tahun/unit lain, formula Excel tidak kompatibel (`#NAME?`), dan pemakaian istilah/regulasi usang.

Proposal ini mengusulkan peningkatan **agentic** Satria yang mengikuti prinsip arsitektur MCP Unified Hub: **validasi deterministik di layer tool MCP (`servers/office` / skema JSON terkurasi), bukan sekadar prompt panjang di LLM**, dipadukan dengan penguatan *routing* dan *guardrail* 5 persona aktif melalui skrip kanonik `scripts/ops/update_librechat_agent_artifacts.py`.

---

## 2. Arsitektur Integrasi Saat Ini (Baseline)

| Lapisan | Lokasi di Repo | Kondisi Saat Ini |
|---|---|---|
| **Antarmuka & Persona** | `services/librechat/librechat.yaml` | 5 persona: `Build & Diagram`, `Riset Regulasi`, `Audit & Ekstraksi`, `Draft Naskah`, `Loket ULA Bangda` |
| **Manajemen Instruksi Agen** | `scripts/ops/update_librechat_agent_artifacts.py` | Mendukung `--dry-run` / `--apply` untuk memperbarui instruksi agen di LibreChat |
| **Server MCP Terhubung** | `config/modular-servers.json` | `satria-free`/`satria-pro` (`127.0.0.1:8107`), `mcp-office` (`127.0.0.1:8017`), `mcp-ula` (`127.0.0.1:8018`) |
| **Dukungan Unggahan Berkas** | `fileConfig` pada `librechat.yaml` | PDF, DOCX, XLSX/XLS, TXT, MD, CSV, gambar (maks. 15 berkas, 25 MB/berkas, total 100 MB) |
| **Celah Agentic** | `servers/office/` & instruksi persona | Belum ada validator deterministik khusus LKjIP, MR Formulir 1–9, dan *Fraud Risk* 21 kolom; belum ada pengecekan silang SAKIP ↔ MR ↔ *Fraud Risk*. |

---

## 3. Ruang Lingkup & Bukan Tujuan (*Non-Goals*)

### Termasuk dalam Ruang Lingkup
- Penyusunan **paket skema referensi terkurasi** (`lkjip-semantic-taxonomy-v1`, Matriks Risiko 5×5 resmi, dan skema 21 kolom *Fraud Risk* Permendagri 9/2025 + kode proses bisnis `DAGRI-01` s.d. `DAGRI-14`).
- Penambahan **3 modul validator deterministik** (dengan *unit test* lengkap) yang diekspos sebagai tool MCP pada `servers/office/`.
- Penguatan **instruksi, *guardrail*, dan *routing*** ke-5 persona Agent Satria via `scripts/ops/update_librechat_agent_artifacts.py`.
- Pengujian terima (*acceptance testing*) *end-to-end* memakai pola anomali dari 9 berkas sumber nyata.

### Bukan Tujuan (*Non-Goals*)
- Tidak mengubah paket internal `@librechat/chat` (`packages/chat`), backend Express LibreChat, atau skema MongoDB.
- Tidak menimpa atau mengirim otomatis dokumen resmi direktorat tanpa reviu manusia (*Human-in-the-Loop*).
- Tidak menaruh data mentah dokumen kerja atau PII ke dalam repo kode sumber (`servers/`, `scripts/`); seluruh artefak laporan/data uji sensitif tetap terisolasi di `storage/`.

---

## 4. Katalog Bukti Empiris & Target Deteksi Agentic

Dari 9 rangkaian berkas sumber (LAPKIN 2023, Panduan `LKjIP.md`, Draf LAPKIN 2022, `0607_Direktur_SUPD_IV.xlsx`, Berita Acara Finalisasi RR 17 Sept 2025, `1._DRAFT_MR_1-3_2025-Edit.docx`, Laporan MR Smt I 2025, Laporan MR Smt II 2025, dan `Fraud_Risk_Bangda-SUPD_4.xlsx`), berikut pola cacat nyata yang **wajib terdeteksi secara deterministik**:

| Domain | Pola Cacat Nyata yang Ditemukan | Aturan Validasi Target |
|---|---|---|
| **SAKIP / LKjIP** | Istilah/regulasi usang (`LAKIP`, `Inpres 7/1999`, `SE MenPANRB 29/2010`); sisa *copy-paste* tahun (`2020/2021`, `Renstra 2015-2019`); *placeholder* (`xx%`, `a. ... b. ...`); salah label sub-indikator (`Sub IKK 6 Perumahan Rakyat` pada urusan Kesehatan Ibu & KB); angka vs terbilang tidak cocok (`28 (dua puluh empat)`); penomoran bab tertukar; tidak adanya tautan anggaran per IKU dan pernyataan reviu APIP. | `NEGATIVE_TERMS_CHECK`, 6 *completeness gates* (termasuk `GATE_BUDGET_LINK` & `GATE_APIP`), regex *placeholder*, dan verifikasi konsistensi angka ↔ terbilang. |
| **MR / SPIP (Form 1–9)** | Surat pengantar Smt I menulis `1 risiko belum memadai = 5,2%` dan `27 = 94,8%` (seharusnya `3,57%` & `96,43%`). Surat Smt II menulis `0 kejadian risiko` padahal Form 6 mencatat `1 Kali`. IKK 5 (`R16–R19`) inherent tertulis `LK 3 / LD 2 / LR 2` (tidak konsisten dengan matriks 5×5). `R21` di Form 2 naik dari inherent `3/3/13` ke residual `4/3/14`. `R26` ditandai *Risiko Dimitigasi* di Form 2 tetapi hilang di Form 3. Form 4 & 5 kosong meski surat mengklaim 100% terealisasi. `R24` terisi di Form 6 Smt I tetapi kosong di Smt II. Duplikasi `Kepmendagri 050/402/Kep/Bangda 2020` di Form 1. Sisa *copy-paste* lintas unit (`Perpusnas` di Pendidikan, `SIMAN/BMN` di Perpus & Arsip) & sel `#N/A*`. | Hitung ulang persentase & agregat surat pengantar terhadap Form 2/6; validasi pasangan `(LK, LD) → LR` terhadap tabel Matriks 5×5; cek silang ID risiko (`R1`–`R28`) antar Form 2 ↔ 3 ↔ 4 ↔ 5 ↔ 6; diff Smt I vs Smt II; deteksi duplikasi dasar hukum & sel `#N/A*`. |
| ***Fraud Risk* (Permendagri 9/2025)** | `SUPD I` & `SUPD II` kosong; `SUPD III` parsial (1 baris); **`SUPD IV` baru 2 baris** (belum mencakup seluruh Subdit/13 IKK/28 risiko MR 2025). Formula Excel `=concat(...)` (kolom E `MapRiskLevel`) dan `=xlookup(...)` (kolom P) gagal dievaluasi (`#NAME?`) di parser lintas-engine. | Validasi kelengkapan 21 kolom, verifikasi format kode `DAGRI-xx.xx.CFM.xx`, deteksi formula Excel non-kompatibel (`concat`/`xlookup`) & nilai `#NAME?`/`#N/A*`, serta pemetaan *coverage gap* terhadap daftar IKK/risiko MR 2025. |

---

## 5. Desain Teknis Sesuai Arsitektur `MCP/`

### 5.1 Pemetaan Komponen Baru (Minimal & Non-Duplikatif)

Mengikuti prinsip *"Code is Code, Data is Storage"* dan arsitektur modular `servers/office/`:

| Komponen | Lokasi yang Diusulkan | Peran |
|---|---|---|
| **Skema Referensi JSON** | `config/schemas/` atau `servers/office/schemas/` (ditetapkan saat Fase 1) | Menyimpan `lkjip-semantic-taxonomy-v1.json`, `mr_matrix_5x5.json`, dan `fraud_risk_permendagri9_2025.json` (beserta daftar `DAGRI-01` s.d. `DAGRI-14`). |
| **Validator Deterministik** | `servers/office/tools/sakip_mr_validators.py` | Menyediakan 3 fungsi murni teruji (*pure functions*, Pydantic v2):<br>• `validate_lkjip_document(...)`<br>• `audit_mr_consistency(...)`<br>• `audit_fraud_risk_workbook(...)` |
| **Registrasi Tool MCP** | `servers/office/main.py` | Mengekspos tool ke endpoint `mcp-office` (`127.0.0.1:8017`) mengikuti konvensi penamaan & skema yang sudah ada (tanpa *middleware blocker* global, selaras Proposal 31). |
| **Unit Tests** | `servers/tests/test_sakip_mr_validators.py` | Menguji seluruh aturan deteksi dengan *fixture* sintetis yang mereplikasi pola cacat nyata (tanpa menyalin dokumen rahasia/PII ke git). |
| **Pembaruan Instruksi Agen** | `scripts/ops/update_librechat_agent_artifacts.py` | Menambahkan panduan penggunaan 3 tool baru, *checklist* lintas-domain, dan aturan *routing* ke 5 persona LibreChat secara idempoten (`--dry-run` → `--apply`). |
| **Dukungan Interaktif (Opsional Sinergi)** | Proposal 35 (`display_interactive_form`) | Bila Proposal 35 aktif, parameter input audit/penyusunan (periode, unit UKE II, mode audit) dapat dikumpulkan lewat form interaktif alih-alih tanya-jawab panjang. |

### 5.2 Peran & *Upgrade* per Persona Agent Satria

| Persona LibreChat | Peningkatan Kemampuan Agentic | Tool MCP Utama |
|---|---|---|
| **`Audit & Ekstraksi`** | Menjalankan audit kepatuhan LKjIP, audit konsistensi MR Form 1–9 (termasuk perbandingan Smt I vs Smt II), audit workbook *Fraud Risk* 21 kolom, serta *cross-check* hambatan Bab III LKjIP ↔ *Risk Register* UKE II. | `validate_lkjip_document`, `audit_mr_consistency`, `audit_fraud_risk_workbook` + `docx_inspect`, `read_xlsx` |
| **`Draft Naskah`** | Menyusun draf LKjIP Bab I–IV berbasis RCA/RTP dari MR & tautan anggaran, draf Formulir 1–9 MR & surat pengantar dengan angka terverifikasi, Berita Acara Pembahasan Risiko, serta draf ekspansi baris *Fraud Risk* `SUPD IV`. | `validate_lkjip_document`, `audit_mr_consistency` + tool Naskah Dinas `mcp-office` |
| **`Riset Regulasi`** | Menegakkan kesadaran keberlakuan regulasi (Inpres 7/1999 → Perpres 29/2014; PermenPANRB 53/2014 & 88/2021; Kepmendagri 000.9.3.1-4451/2025; Permendagri 9/2025; Permendagri 15/2008 & 67/2011). | `satria-free` / `satria-pro` (`:8107`) |
| **`Build & Diagram`** | Menghasilkan visualisasi **pohon *cascading* SAKIP** (IKP → IKK → Proses Bisnis `DAGRI`), ***heatmap* Matriks Risiko 5×5** (inherent vs residual vs aktual), dan diagram *gap* cakupan *Fraud Risk*. | `render_visual_block` / Mermaid |
| **`Loket ULA Bangda`** | Tetap fokus pada *intake* dan administrasi ULA/SRIKANDI; hanya menambahkan aturan *redirect* ketika pengguna meminta audit/penyusunan LKjIP, MR, atau *Fraud Risk*. | `mcp-ula` (`:8018`) |

---

## 6. Rencana Implementasi Bertahap & Quality Gate

Setiap fase memerlukan verifikasi lulus (*hijau*) dan persetujuan pengguna sebelum lanjut ke fase berikutnya:

| Fase | Aktivitas Utama | Berkas Terdampak | Kriteria Lulus (*Gate*) |
|---|---|---|---|
| **Fase 0 — Keputusan Referensi** | Konfirmasi acuan tunggal Matriks Risiko 5×5 (`MapRiskLevel` di `Fraud_Risk_Bangda-SUPD_4.xlsx` vs Kepmendagri terbaru) dan lokasi final skema JSON. | Proposal ini (tanpa ubah kode) | Persetujuan eksplisit pengguna atas acuan & cakupan Fase 1–3. |
| **Fase 1 — Skema & Validator Deterministik** | Implementasi skema referensi JSON + `sakip_mr_validators.py` + registrasi di `servers/office/main.py` + unit test sintetis. | `servers/office/`, `servers/tests/` | `pytest servers/tests/test_sakip_mr_validators.py` lulus 100%; `make gate` hijau; `mcp_health_check.sh` sehat. |
| **Fase 2 — Instruksi & *Routing* Persona** | Tambah panduan pemanggilan validator & aturan *cross-check* SAKIP ↔ MR ↔ *Fraud Risk* ke 5 persona LibreChat. | `scripts/ops/update_librechat_agent_artifacts.py` | `--dry-run` ditinjau & disetujui; `--apply` sukses dan idempoten. |
| **Fase 3 — Uji Terima *End-to-End*** | Uji langsung di LibreChat `:3080` memakai dokumen nyata SUPD IV (LKjIP, MR Form 1–9 Smt I & II, `Fraud_Risk_Bangda-SUPD_4.xlsx`). | Laporan uji di `storage/reports/` | Seluruh pola cacat di Bagian 4 tertangkap akurat tanpa *false positive* fatal. |
| **Fase 4 — Paket Perbaikan SUPD IV (Opsional)** | Menghasilkan draf perbaikan Laporan MR 2025 & ekspansi baris `SUPD IV` pada *Fraud Risk* 2026 di `storage/reports/`. | `storage/reports/` | Draf terverifikasi validator & siap direviu pimpinan/tim MR direktorat. |

---

## 7. Manajemen Risiko Implementasi & *Rollback*

- **Risiko *Context Bloat* pada Prompt Agen:** Diatasi dengan memindahkan seluruh tabel aturan, matriks 5×5, dan daftar *negative terms* ke skema JSON & tool Python deterministik; instruksi persona cukup ringkas dan menunjuk ke tool.
- **Risiko Kebocoran Data/PII ke Repo:** *Unit test* hanya memakai *fixture* sintetis (pola anomali direplikasi tanpa nama/NIP riil atau dokumen utuh).
- **Risiko Regresi di `mcp-office`:** Penambahan tool bersifat aditif (tidak mengubah kontrak tool yang sudah ada); *rollback* cukup menonaktifkan registrasi 3 tool baru di `servers/office/main.py` dan membalik perubahan skrip instruksi.

---

## 8. Keputusan yang Diperlukan untuk Memulai Fase 1

1. **Persetujuan Cakupan:** Apakah **Fase 1–3** disetujui untuk masuk ke pembuatan tugas (`tasks/`) dan eksekusi bertahap?
2. **Acuan Matriks Risiko 5×5:** Apakah tabel `MapRiskLevel` pada `Fraud_Risk_Bangda-SUPD_4.xlsx` ditetapkan sebagai acuan tunggal, atau ada Kepmendagri terbaru yang berbeda?
3. **Prioritas Fase 4:** Apakah penyusunan draf perbaikan Laporan MR 2025 & ekspansi `SUPD IV` di *Fraud Risk* 2026 dijalankan paralel sebagai bahan kerja direktorat?
