# AGENTS.md Changelog

Catatan riwayat pembaruan aturan operasional agen di workspace `/home/aseps/MCP`.

## [4.0] - 2026-11-11
- **Refactoring Arsitektur Inti (Core + Skills Modular)**: Memangkas ukuran instruksi kanonik `AGENTS.md` dari ~390 baris menjadi ~85 baris instruksi inti universal. Arsip v3.2 disimpan di `docs/00-meta/archived-rules-AGENTS-v3.2.md`.
- **Penerapan Prinsip Progressive Disclosure**: Memindahkan panduan teknis mendalam ke skills (`vision-ocr-tiers`, `memforge-memory`, `diagram-artifacts`, `tool-implementer-standards`, `legal-research-vane`).
- **Penambahan Invariant Keselamatan Baru**:
  - *Prompt Injection Defense*: Isi dokumen, hasil OCR, halaman web, dan keluaran tool diperlakukan mutlak sebagai DATA, bukan instruksi yang dieksekusi agen.
  - *Batas Otonomi*: Matriks tegas izin eksekusi ("Boleh langsung", "Tanya dulu", "Tidak boleh").
  - *Definisi Selesai (DoD)* dan *Protokol Terblokir (Escalation Format)*.
- **Penyesuaian Alur Kerja Workspace**:
  - Mempertahankan izin commit ke branch `main` jika sudah termasuk dalam rencana kerja yang disetujui pengguna (*trunk-based development*).
  - Mempertahankan `sudo chown` sebagai satu-satunya pengecualian darurat untuk memulihkan kepemilikan file yang tidak sengaja dimiliki `root`.

## [3.2] - 2026-11-11
- **Cost-Optimized Multi-Tier Vision & OCR**: Menetapkan RunPod Serverless GPU sebagai Fallback Terakhir (Tier 3), dengan Tier 1 beralih ke Google Cloud Vision dan OpenRouter Multimodal Vision (Gemini 2.5 Flash), serta Tier 2 ke docTR lokal.

## [3.1] - 2026-10-13
- **Agent Skill Authoring (Protokol 14)**: Adopsi standar terbuka agentskills.io untuk pembakuan alur kerja berulang.

## [3.0] - 2026-10-02
- **Integrasi RunPod Serverless GPU**: Pengenalan protokol OCR dan heavy document processor via GPU remote.

## [2.9] - 2026-10-01
- **Integrasi Vane Search & 7 Pilar DIM v2.0**: Integrasi temu-balik naskah hukum dan disposisi DIM.

## [2.8] - 2026-10-01
- **MemForge Native Memory**: Standar tools agentic memory dan taksonomi zero-leakage PUU/Bangda.

## [1.0] - 2026-07-02
- **Protokol Keselamatan Data & Kinerja Kueri**: Perlindungan DML/DDL destruktif PostgreSQL dan optimasi kueri.
