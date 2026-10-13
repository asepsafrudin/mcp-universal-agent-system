# TASK-141: Keputusan Arsitektur Lineage & Adopsi Selektif Fitur

**Dibuat:** 2026-09-28
**Status:** BLOCKED
**Priority:** MEDIUM
**Assignee:** user (pemilik keputusan) + Cline IDE Agent (eksekusi setelah keputusan)

---

## Deskripsi

Hub `/home/aseps/MCP` dan repo publik `multiple-mcp-server-by-kimi` berasal dari akar yang sama (`services/modular-mcp`). Keduanya kini berkembang ke arah berbeda: hub menekankan kedalaman operasional (PostgreSQL LTM, scheduler, systemd, persona agent, integrasi OpenHands/GitHub/Supabase), sedangkan repo publik menekankan produk standalone (paket, dokumentasi, CI, serta blueprint MAF/SemIf/Hindsight/Dashboard HITL).

Tanpa keputusan eksplisit, keduanya akan terus berdivergensi dan setiap patch keamanan harus dikerjakan dua kali.

## Opsi yang Perlu Diputuskan

| Opsi | Deskripsi | Konsekuensi |
|---|---|---|
| **A** | Hub sebagai induk; repo publik menjadi downstream distribusi ringan | Termurah; `shared/` diduplikasi namun patch disinkronkan sekali per sesi |
| **B** | Migrasi fitur bernilai ke hub (`servers/document/`, pola spesifikasi `tasks/01-10_*.md`, Docker sandbox), lalu arsipkan repo publik | Satu sumber kebenaran; kehilangan kanal distribusi publik |
| **C** | Divergen bebas; hanya menyatukan `shared/security.py` | Tercepat; risiko drift berlanjut dan duplikasi patch tetap ada |

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi berkas kode >100 baris.
- [ ] Opsi (A/B/C) dipilih dan dicatat sebagai keputusan (ADR ringkas) pada `docs/09-proposals/`.
- [ ] Hasil keputusan tercermin pada `docs/02-architecture/17-lineage-modular-mcp-vs-kimi.md` (§8 diperbarui dari rekomendasi menjadi keputusan).
- [ ] Rencana sinkronisasi patch antar repo (`shared/security.py` sebagai berkas acuan) dituliskan sebagai prosedur singkat.
- [ ] Bila opsi B dipilih: daftar fitur yang dimigrasikan disetujui, termasuk persetujuan eksplisit untuk **tidak** membawa kode stub (MAF/SemIf/Hindsight).
- [ ] Status keputusan dilaporkan di `tasks/05_status_reports/TASK-141-status.md`.

## Subtasks

- [ ] 141-A: Susun ADR ringkas berisi konteks, opsi, keputusan, dan konsekuensi di `docs/09-proposals/`.
- [ ] 141-B: Perbarui §8 dokumen arsitektur 17 dari "rekomendasi" menjadi "keputusan".
- [ ] 141-C: Bila opsi B: buat task migrasi terpisah per fitur (satu task per fitur, bukan satu task besar).
- [ ] 141-D: Bila opsi A/C: dokumentasikan prosedur sinkronisasi dua arah dan jadwalkan pada review berkala.

## Dependensi

- Depends on: TASK-135 (butuh hasil Wave 1-2 sebagai masukan keputusan)
- Blocks: Rencana adopsi fitur pada Wave 3

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Keputusan tertunda sehingga drift berlanjut | Wave 1-2 tetap dikerjakan tanpa menunggu; task ini hanya memblokir adopsi fitur, bukan hardening |
| Pemilihan opsi B tanpa perencanaan memindahkan kode stub | DoD mewajibkan persetujuan eksplisit daftar fitur dan larangan membawa stub |
| Duplikasi patch berulang setelah keputusan | Sertakan butir "sinkronkan `shared/security.py`" pada checklist review berkala |

## Catatan

Keputusan ini bersifat arsitektural sehingga berada pada domain user; agent hanya menyiapkan bahan, menjalankan, dan mencatat. Sampai keputusan dibuat, sikap default yang aman adalah memperlakukan hub sebagai sumber kebenaran dan repo publik sebagai downstream.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-28 | BLOCKED | Cline IDE Agent | Task dibuat, menunggu keputusan arah arsitektur |
| 2026-10-13 | BLOCKED | Command Code Agent | Draf ADR disiapkan: `docs/09-proposals/05-adr-lineage-hub-vs-repo-publik.md` (opsi A/B/C + rekomendasi A + prosedur sinkronisasi). Menunggu keputusan user (K1–K3). |
