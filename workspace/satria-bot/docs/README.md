# Dokumen Satria Bot

Indeks dokumen proyek `workspace/satria-bot`. Seluruh tautan bersifat relatif terhadap folder ini.

| No | Dokumen | Isi |
|---|---|---|
| 01 | [PRD Satria Bot](01-PRD-Satria-Bot.md) | Product Requirements — kebutuhan produk, lingkup, dan kriteria sukses |
| 02 | [TDD Satria Bot](02-TDD-Satria-Bot.md) | Technical Design Document — arsitektur 5-Layer Cognitive, alur data, dan konvensi teknis |
| 03 | [SOP Refactoring Satria](03-SOP-Refactoring-Satria.md) | Prosedur baku migrasi Strangler Fig dan refactor bertahap |
| 04 | [RFC-004 Remote Sandbox CLI](04-RFC-Remote-Sandbox-CLI.md) | Spesifikasi Remote Sandbox, SSE streaming kompatibel OpenAI, RBAC, dan HITL |
| 05 | [Audit Penulisan Kode](05-audit-penulisan-kode.md) | Hasil audit penulisan kode 6 Oktober 2026 — temuan P0/P1/P2 beserta bukti verifikasi |
| 06 | [Rencana Pelaksanaan Rekomendasi Audit](06-rencana-pelaksanaan-rekomendasi-audit.md) | Rencana bertahap (Fase 0-4), kriteria penerimaan, jadwal, dan rollback untuk seluruh rekomendasi audit |
| 07 | [Rencana Implementasi KAK Omnichannel](07-rencana-implementasi-kak-omnichannel-handoff.md) | SOP integrasi penyusunan KAK via Omnichannel Handoff (WhatsApp ➔ Web App) & Fixed Tunneling |
| 08 | [Skenario Pengujian Agent WhatsApp Satria](08-skenario-pengujian-agent-whatsapp-satria.md) | Spesifikasi uji mutu komparatif (A–J), ambang batas rilis, dan evaluasi penalaran kognitif |

## Peta Baca yang Disarankan

- **Kontributor baru**: 01 → 02 → 03, lalu 05 untuk memahami kondisi teknis terkini.
- **Pengembang KAK/Dokumen**: 07 untuk arsitektur omnichannel handoff dan adaptasi exporter DOCX.
- **Pengembang sandbox/CLI**: 04 → 06 (Fase 4).
- **Pelaksana perbaikan audit**: 05 → 06, kerjakan per Fase 0 sampai 4 sesuai urutan di [`06-rencana-pelaksanaan-rekomendasi-audit.md`](06-rencana-pelaksanaan-rekomendasi-audit.md).

Dokumen status klaim pekerjaan berada di root: [`../CLAIMED_BY_AGENT.md`](../CLAIMED_BY_AGENT.md).
