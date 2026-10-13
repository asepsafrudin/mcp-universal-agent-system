# TASK-141: Keputusan Arsitektur Lineage & Adopsi Selektif Fitur

**Dibuat:** 2026-09-28
**Status:** COMPLETED ✅
**Priority:** MEDIUM
**Assignee:** user (pemilik keputusan) + Command Code Agent (eksekusi)

---

## Deskripsi

Hub `/home/aseps/MCP` dan repo publik `multiple-mcp-server-by-kimi` berasal dari akar yang sama (`services/modular-mcp`). Keduanya kini berkembang ke arah berbeda: hub menekankan kedalaman operasional (PostgreSQL LTM, scheduler, systemd, persona agent, integrasi OpenHands/GitHub/Supabase), sedangkan repo publik menekankan produk standalone (paket, dokumentasi, CI, serta blueprint MAF/SemIf/Hindsight/Dashboard HITL).

Tanpa keputusan eksplisit, keduanya akan terus berdivergensi dan setiap patch keamanan harus dikerjakan dua kali.

## Keputusan (2026-10-13)

| # | Keputusan |
|---|---|
| **K1** | **Opsi A** — hub sebagai induk; repo publik sebagai downstream distribusi ringan |
| **K2** | **Adopsi selektif disetujui**: `servers/document/` (sudah hub-native), pola `tasks/01-10_*.md`, blueprint MAF/SemIf/Hindsight **tanpa kode stub** |
| **K3** | **Prosedur sinkronisasi patch disetujui** (ADR §6) + **review per sesi hardening** |

Formalisasi: ADR [`docs/09-proposals/05-adr-lineage-hub-vs-repo-publik.md`](../../docs/09-proposals/05-adr-lineage-hub-vs-repo-publik.md); §8 dokumen 17 diperbarui dari "Rekomendasi" → "Keputusan".

## Opsi yang Dipertimbangkan

| Opsi | Konsekuensi | Status |
|---|---|---|
| **A** | Hub = induk; repo publik = downstream distribusi ringan | ✅ dipilih |
| **B** | Migrasi fitur ke hub, lalu arsipkan repo publik | ❌ ditolak |
| **C** | Divergen bebas; hanya menyatukan `shared/security.py` | ❌ ditolak |

## Acceptance Criteria

- [~] `semantic_analyze_file` sebelum memodifikasi berkas kode >100 baris — **n/a** (keputusan ini hanya menyentuh dokumen; berkas kode tidak diubah).
- [x] Opsi dipilih & dicatat sebagai **ADR ringkas** di `docs/09-proposals/` (`05-adr-lineage-hub-vs-repo-publik.md`, status ACCEPTED).
- [x] Hasil keputusan tercermin pada `docs/02-architecture/17-lineage-modular-mcp-vs-kimi.md` §8 ("Rekomendasi" → "Keputusan").
- [x] Rencana/prosedur sinkronisasi patch antar-repo dituliskan (ADR §6: patch hub-dulu → salin selektif per-region; checklist md5 `shared/security.py`).
- [x] Bila opsi B: daftar fitur disetujui + larangan stub — **tidak berlaku** (opsi A); larangan stub tetap ditegaskan untuk adopsi selektif.
- [x] Status dilaporkan di `tasks/05_status_reports/TASK-141-status.md`.

## Subtasks

- [x] 141-A: ADR ringkas (konteks, opsi, keputusan, konsekuensi) di `docs/09-proposals/`.
- [x] 141-B: Perbarui §8 dokumen 17 → "Keputusan".
- [x] 141-C: (opsi B) task migrasi terpisah — n/a.
- [x] 141-D: (opsi A/C) dokumentasikan prosedur sinkronisasi + jadwal review.
- [x] 141-E: Updated status TASK-135.

## Dependensi

- Depends on: TASK-135 (Wave 1–2 sebagai masukan) — **selesai**
- Blocks: Rencana adopsi fitur Wave 3 — **tuntas**

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Drift berlanjut | Prosedur ADR §6 + checklist review per sesi |
| Opsi B tanpa perencanaan membawa stub | Tidak berlaku (opsi A); larangan stub tetap ditegaskan |
| Duplikasi patch berulang | Butir "sinkronkan `shared/security.py`" masuk checklist review |

## Catatan

Keputusan bersifat arsitektural (domain user); agent menyiapkan bahan, mengeksekusi formalisasi, dan mencatat.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-28 | BLOCKED | Cline IDE Agent | Task dibuat, menunggu keputusan arah arsitektur |
| 2026-10-13 | BLOCKED | Command Code Agent | Draf ADR disiapkan: `docs/09-proposals/05-adr-lineage-hub-vs-repo-publik.md`. Menunggu keputusan user (K1–K3). |
| 2026-10-13 | COMPLETED | user + Command Code Agent | Keputusan: **K1=Opsi A**, K2=adopsi selektif + larangan stub, K3=prosedur §6 + review/sesi. ADR ACCEPTED; §8 dok 17 diperbarui → "Keputusan". |
