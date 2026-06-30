---
title: "Telegram Bot Agentic Refactor & SQL Fixes"
date: "2026-06-24"
namespace: "mcp-universal-agent-system"
tags: ["telegram", "agentic", "sqlglot", "pydantic", "router", "disposition"]
---

# LTM: Telegram Bot Agentic Refactor Session

## Context
Bot Telegram sebelumnya menggunakan *hardcoded regex/if-else* dan pencegatan (intercept) CLI usang yang menyebabkan bot sering *hang*, berhalusinasi, dan gagal mengeksekusi alat (tool). Data database juga sering kacau karena input masa depan (typo data entry) yang tidak difilter.

## Actions Taken
1. **Fase 1 (AST & SQLGlot)**: Memperbarui layanan konversi teks ke SQL menggunakan `sqlglot` dan parsing AST agar aman dari SQL Injection dan query yang tidak valid.
2. **Fase 2 (Pydantic Tooling)**: Mengimplementasikan Validasi Pydantic di `tool_executor.py` sehingga AI selalu memberikan argumen tipe data yang tepat.
3. **Fase 3 (LTM & Vector)**: Menambahkan integrasi pgvector untuk *Long Term Memory* (memori jangka panjang) dan memori obrolan agar AI mengingat riwayat percakapan.
4. **Fase 4 (Router Intent)**: Membangun arsitektur *Agentic Routing* yang mendelegasikan perintah Telegram ke alat yang paling relevan (Chat, Database, atau Correspondence).
5. **Bugfix Intercept & Fallback**: Menghapus `gemini_cli` intercept yang usang di `messages.py` sehingga API LLM dapat berfungsi secara asli melalui pipeline `generate_with_tools`.
6. **SQL Query Fixes (Surat Luar Bangda)**:
   - Menambahkan filter `NULLS LAST` dan `tgl_surat <= CURRENT_DATE` untuk mencegah bot menarik data kosong atau data hasil *typo* masa depan.
   - Menambahkan `LEFT JOIN` ke `disposisi_distributions` dan menggunakan `STRING_AGG` pada `diteruskan_kepada` agar bot bisa melihat dan memberikan informasi Disposisi secara akurat.
   - Menyempurnakan deskripsi (Prompt) tool `get_surat_luar_bangda` di `tool_executor.py` agar AI tidak lagi menghapus keyword entitas spesifik seperti "PUU" ketika menangkap instruksi mencari surat "terbaru".

## Outcomes
- Skema *Master-Child Hierarchy* pada tabel surat-menyurat terintegrasi sempurna dengan kueri alat AI.
- Bot dapat secara cerdas menarik data surat dari entitas eksternal yang spesifik, memfilter data dengan tanggal tidak masuk akal, dan menyajikan status disposisi secara *real-time*.
- Transisi dari arsitektur monolitik ke *Modular Agentic Architecture* telah sukses, menjadikan bot level produksi yang lebih tangguh dan minim halusinasi.

## Future Recommendations
- Mengembangkan *Interactive Dashboard* untuk merepresentasikan data persuratan dan disposisi secara visual kepada pimpinan.
- Mengimplementasikan sistem *approval* berbasis web hook untuk tindakan administratif langsung via Telegram.
