---
name: legal-research-vane
description: Panduan operasional Vane Agentic Web & Legal Search Engine, Dual-Engine failover ke SearxNG, 3-Tier LLM Resiliency Chain (Groq -> RunPod vLLM -> Ollama), serta evaluasi regulasi berbasis 7 Pilar DIM v2.0 dan Matriks Disposisi DIM. Gunakan saat riset perundang-undangan, penelusuran web hukum, analisis naskah legislatif, atau pembuatan matriks DIM.
---

# Vane Agentic Search & Dual-Track Legal Synthesis

Panduan bagi AI Agent dalam melaksanakan riset web, penelusuran temu-balik regulasi hukum, dan sintesis naskah legislatif di workspace MCP Unified Hub.

## 1. Upstream Alignment & Multi-Provider Search
- **Mode Dual-Engine**: Panggilan riset web melalui MCP tools (`vane_search`, `vane_deep_research`, `vane_legal_search`, `vane_gap_fill`, `vane_7pillars_analyze`) memprioritaskan endpoint resmi Vane Next.js (`/api/search`).
- **Failover Otomatis**: Jika endpoint Vane tidak merespons atau mengembalikan status 5xx, sistem secara transparan beralih ke instance internal SearxNG di port `8091`.
- **Parameter Optimasi**:
  - `speed` — Respons cepat untuk verifikasi fakta singkat.
  - `balanced` — Penelusuran standar multi-sumber.
  - `quality` — Analisis naskah hukum mendalam dengan penelusuran referensi berlapis.

## 2. Rantai Ketahanan Sintesis 3-Tier (3-Tier LLM Resiliency Chain)
Dalam merangkum hasil riset dan menyusun telaah yuridis:
1. **Tier 1 (Cloud Primary)**: Groq API (`openai/gpt-oss-120b` / `qwen/qwen3-32b`) dengan latensi ultra-rendah.
2. **Tier 2 (GPU Serverless)**: RunPod Serverless vLLM (`Qwen/Qwen2.5-32B-Instruct` / `deepseek-ai/DeepSeek-R1-Distill-Qwen-32B`) saat terjadi rate-limit pada cloud publik.
3. **Tier 3 (Local Edge)**: Ollama runtime lokal (`qwen2.5:14b` / `qwen2.5:7b`) untuk ketersediaan 100% offline.

## 3. Integrasi MemForge Native & Namespace Isolasi
- Jika parameter `save_to_kb=True` diaktifkan, hasil riset wajib dialirkan melalui `agent_remember` (MemForge Native).
- Namespace target resmi: `puu:regulasi:pencari`, `puu:legal:analyst`, atau `shared_legal`.
- Kuantisasi teks dipotong maksimal 2.000 karakter sebelum proses embedding pgvector.

## 4. Evaluasi 7 Pilar DIM v2.0 & Matriks Disposisi
Penyusunan telaah rancangan regulasi daerah (Perda/Perkada) pada Track A (Ditjen PP & Ditjen Bangda) wajib membedah 7 pilar:
1. **Kewenangan & Yurisdiksi** (Urusan Konkuren UU 23/2014 & Ultra Vires Check)
2. **Kelembagaan & Tata Kelola** (Struktur OPD Pelaksana)
3. **Hierarki Peraturan** (Kesesuaian UU 12/2011 jo UU 13/2022)
4. **Personil & SDM Aparatur** (Kesiapan PPNS & Pejabat Pengawas)
5. **Finansial & Beban APBD** (Kepatuhan UU HKPD 1/2022)
6. **Sarana & Prasarana** (Kesiapan SPBE & Fasilitas Standar)
7. **Prosedur & SPM** (Standar Pelayanan Minimal & Sanksi Bertahap)

Setiap pasal masukan harus diberi salah satu dari **6 Kode Disposisi DIM Resmi**:
- `APPROVED` — Usulan diterima utuh ke dalam batang tubuh.
- `PARKING_LOT` — Usulan ditampung sementara untuk sinkronisasi antarkementerian.
- `ENCLAVE` — Diberlakukan pembatasan wilayah/kekhususan tertentu.
- `ALTERNATIVE_VEHICLE` — Substansi diwadahi melalui regulasi turunan (Perpres/Permen/Perkada).
- `OUT_OF_SCOPE` — Berada di luar yurisdiksi urusan pemerintahan terkait.
- `FUTURE_AGENDA` — Dicatat sebagai agenda revisi jangka panjang.

