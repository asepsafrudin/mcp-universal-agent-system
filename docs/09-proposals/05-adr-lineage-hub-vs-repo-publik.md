# ADR — Lineage Hub `aseps/MCP` ↔ Repo Publik `multiple-mcp-server-by-kimi`

> **Status:** ✅ **ACCEPTED — 2026-10-13** (TASK-141) · arah: **Opsi A**
> **Tanggal:** 2026-10-13
> **Konteks teknis:** [`docs/02-architecture/17-lineage-modular-mcp-vs-kimi.md`](../02-architecture/17-lineage-modular-mcp-vs-kimi.md)
> **Epic:** [`TASK-135`](../../tasks/04_backlog/TASK-135-lineage-hardening-epic.md)

---

## 1. Konteks

Hub `/home/aseps/MCP` dan repo publik `asepsafrudin/multiple-mcp-server-by-kimi` berasal dari **akar yang sama** (`services/modular-mcp`; commit SHA identik, beberapa berkas byte-identical). Keduanya lalu **berdivergensi**:

| | Hub `/home/aseps/MCP` | Repo publik `...-by-kimi` |
|---|---|---|
| Fokus | Kedalaman operasional (PostgreSQL LTM, scheduler, systemd, persona agent, integrasi OpenHands/GitHub/Supabase) | Produk standalone (paket, docs, CI, blueprint MAF/SemIf/Hindsight) |
| Migrasi terakhir | — | **PostgreSQL** (commit `cf0a858`), CI, dll |

**Masalah:** tanpa keputusan eksplisit, keduanya terus berdivergensi dan **setiap patch keamanan harus dikerjakan dua kali**. Bukti nyata: selama sesi hardening lineage ini, patch yang sama (rotasi kredensial, `is_relative_to`, sandbox path) menyentuh **dua repo** (`shared/security.py` disinkronkan dua arah).

## 2. Bukti ringkas (dari dok. 17)

- **F1/F2 (CRITICAL):** kredensial PostgreSQL LTM hardcoded di repo publik → **sudah dirotasi & dipurge** (TASK-136/137).
- **F3 (HIGH):** sandbox `str().startswith()` (prefix bypass `allowed-evil`) → **sudah dipatch** `Path.is_relative_to` (TASK-138).
- **F4 (HIGH):** tool menerima path absolut bebas → **sudah ditutup** (TASK-139).
- **F5–F8 (MEDIUM/HIGH):** FTS5, `make test`, peta infra publik, fitur stub.
- **G1–G13 (epik TASK-164):** anti-silent-success, perkakas eksekusi (run_tests/git_write/…), packaging, registry health → **selesai**.

## 3. Opsi

| Opsi | Deskripsi | Konsekuensi | Biaya |
|---|---|---|---|
| **A. Hub = induk; repo publik = downstream distribusi ringan** *(rekomendasi)* | `shared/` diduplikasi, tapi patch keamanan disinkronkan **sekali per sesi** | Termurah; tetap ada duplikasi dua berkas | Rendah |
| **B. Migrasi fitur bernilai ke hub, lalu arsipkan repo publik** | `servers/document/`, Docker sandbox, pola `tasks/01-10_*.md` dipindah; repo publik diarsipkan | **Satu sumber kebenaran**; **kehilangan kanal distribusi publik** | Tinggi (migrasi) |
| **C. Divergen bebas; hanya menyatukan `shared/security.py`** | Tidak ada sinkronisasi fitur; hanya patch keamanan bersama | Tercepat, tapi risiko drift & duplikasi patch **berlanjut** | Terendah |

## 4. Rekomendasi

**Opsi A**, dipadukan patch keamanan bersama (TASK-138/139), **sambil mengadopsi selektif** dari repo publik hanya yang bernilai:

1. `servers/document/` (OCR + PDF rendering) — **sudah dieksekusi** (`docs/17` §10, hub-native via `core/bootstrap.py` §5k1).
2. Pola spesifikasi task `tasks/01-10_*.md`.
3. Blueprint MAF/SemIf/Hindsight **tanpa kode stub**-nya.

> **Catatan status:** Opsi A + adopsi selektif **sudah dieksekusi** pada 2026-09-30 (`docs/17` §10: Serena didecommission, document server hub-native). ADR ini **memformalkan** keputusan yang sudah berjalan tersebut.

## 5. Keputusan yang diminta dari user

- [x] **K1** — Arah: **Opsi A** (hub = induk; repo publik = downstream distribusi ringan). *Diputuskan 2026-10-13.*
- [x] **K2** — Adopsi selektif (§4) **disetujui** **dan** **larangan membawa kode stub** (MAF/SemIf/Hindsight). *Disetujui 2026-10-13.*
- [x] **K3** — Prosedur sinkronisasi patch (§6) **disetujui**; kadens review = **per sesi hardening**. *Disetujui 2026-10-13.*

## 6. Prosedur sinkronisasi patch (usulan)

1. **Berkas acuan:** `shared/security.py` (helper `SafePath`/`is_path_allowed`) + `servers/core/`.
2. Patch keamanan dikerjakan di **hub** lebih dulu, diuji, lalu **disalin** ke repo publik (`/home/aseps/reviews/multiple-mcp-server-by-kimi`) dan diuji di sana.
3. **Jangan menimpa buta**: repo publik mungkin **lebih baru** di berkas lain (contoh nyata: `bridge/vision_server.py` publik punya fallback Ollama; migrasi PostgreSQL). Terapkan patch **selektif per-region**, bukan `cp` seluruh berkas.
4. Commit menyertakan `Refs: TASK-{NNN}` di kedua repo; push ke remote masing-masing.
5. **Checklist review berkala:** "apakah `shared/security.py` kedua repo identik (md5)?" dan "apakah ada patch keamanan hub yang belum disinkron?"

## 7. Konsekuensi

- **Positif:** biaya patch keamanan turun (sekali per sesi); hub sebagai sumber kebenaran; repo publik tetap hidup sebagai distribusi.
- **Negatif:** duplikasi `shared/` berlanjut; butuh disiplin sinkronisasi manual (mitigasi: prosedur §6 + checklist review).
- **Netral:** blueprint MAF/SemIf/Hindsight tetap dokumentasi (tanpa stub), tidak diadopsi sebagai kode sampai matang.

## 8. Aksi lanjutan (sesuai AC TASK-141)

- **141-A** — ADR ini (draf) → final setelah K1–K3. *(dokumen ini)*
- **141-B** — Perbarui `docs/02-architecture/17-...md` §8 dari "Rekomendasi" → **"Keputusan"** (lampiran usulan di bawah).
- **141-C** — Bila opsi **B** dipilih: pecah migrasi menjadi **satu task per fitur** (bukan satu task besar).
- **141-D** — Bila opsi **A/C**: dokumentasikan prosedur dua arah (butir §6) + jadwalkan di review berkala.
- **141-E** — Sinkronkan status TASK-135 (Wave 3 tuntas) setelah keputusan.

## 9. Lampiran — usulan pembaruan §8 dokumen 17 (jika A disetujui)

> ## 8. Keputusan Arsitektur
>
> **KEPUTUSAN (2026-xx-xx): Opsi A** — hub sebagai induk; repo publik sebagai downstream distribusi ringan. Patch keamanan bersama disinkronkan mengikuti prosedur di ADR [`docs/09-proposals/05-adr-lineage-hub-vs-repo-publik.md`](../09-proposals/05-adr-lineage-hub-vs-repo-publik.md).
> Adopsi selektif dari repo publik: `servers/document/` (sudah hub-native, §10), pola `tasks/01-10_*.md`, blueprint MAF/SemIf/Hindsight **tanpa stub**.
> Opsi B/C ditolak karena [alasan].

---

## 10. Review Ulang 2026-12-30 — Komit `d522be9` Repo Publik

**Status keputusan:** ✅ Opsi A tetap berlaku; tidak ada perubahan arah.

- **Pemicu:** komit `d522be9` (2026-12-29) di `asepsafrudin/multiple-mcp-server-by-kimi` menambah `rust/fs-mcp`, `rust/mcp-core`, `rust/cli-anything`, `servers/octofs`, dan Hindsight.
- **Keputusan:** dituangkan di [Proposal 42](./42-adopsi-selektif-repo-kimi-fs-mcp-cli-anything.md) (K1–K4 disetujui 2026-12-30) dan ikhtisar di [dok 17 §11](../02-architecture/17-lineage-modular-mcp-vs-kimi.md).
- **Adopsi dieksekusi:** toolset `octofs` (`rust/fs-mcp`) sebagai modul aditif `fs` di `services/mcp-rust-hub` (port 8020, `runtime: rust`, 8 tool) — [TASK-367](../../tasks/02_completed/TASK-367-fase-b-integrasi-octofs-fs-mcp-modul-fs.md) selesai. `servers/core` tidak diganti.
- **Dihentikan/ditangguhkan:** `cli-anything` dihentikan karena Gerbang G1 tidak lulus ([TASK-366](../../tasks/02_completed/TASK-366-fase-a-pengukuran-token-skema-mcp-lokal.md): klien aktif 3.431 token; setelah `fs` terdaftar menjadi 4.413 token, tetap <5.000; proyeksi hemat ~18–25%); `mcp-core-rs` sebagai pengganti core ditolak; Hindsight ditangguhkan sampai verifikasi skema 768-d + migrasi tabel.
- **Prosedur §6 tetap berlaku** (patch keamanan disinkronkan per sesi hardening; `shared/security.py` acuan).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-13 | DRAFT | Command Code Agent | Draf ADR disusun untuk TASK-141; menunggu keputusan user (K1–K3). |
| 2026-10-13 | ACCEPTED | user + Command Code Agent | Disetujui: **K1=Opsi A**, **K2=adopsi selektif + larangan stub**, **K3=prosedur §6 + review per sesi**. |
| 2026-12-30 | REVIEWED | Zed Agent + user | Review ulang komit `d522be9`: `octofs` diadopsi sebagai modul `fs` (TASK-367); `cli-anything` dihentikan (G1 gagal, TASK-366); `mcp-core`/orchestrator/decision/document ditolak; Hindsight ditangguhkan. Opsi A tetap. |
