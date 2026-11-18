# 16-pemisahan-submodul-satria-dan-hasanah-bot — Arsitektur & Rencana Pemisahan Sub-Modul Satria Bot dan Hasanah Bot

> **Dokumen Rancangan Arsitektur & Rencana Implementasi (ADR / Proposal)**  
> **Status**: Siap Implementasi (Menunggu Persetujuan Fase Bernomor)  
> **Komponen Terkait**: `services/ai-orchestrator/`, `services/whatsapp-bot-ai/`, `workspace/ghs-keuangan/`, `workspace/satria-bot/`  
> **Tanggal**: 18 November 2026  
> **Rujukan Invariant**: `AGENTS.md` v4.4 (Invariant #7 Isolasi Namespace Memori, Standar #11 & #16)

---

## 1. Latar Belakang & Identifikasi Masalah (*Problem Statement*)

Saat ini, layanan **Unified AI Orchestrator** (`services/ai-orchestrator/`, Port `:8001`) melayani dua asisten AI dengan domain bisnis, audiens, dan tingkat kepatuhan regulasi yang sangat berbeda di atas satu sesi transport WhatsApp (`services/whatsapp-bot-ai/`, Port `:3001`):

1. **SATRIA Bot (*Sistem Analisis Tata Regulasi & Inteligensi Administrasi*)**:
   - **Domain**: Kedinasan pemerintahan (Ditjen Bina Pembangunan Daerah, Kemendagri).
   - **Kapabilitas**: Telaah produk hukum daerah (6 Dimensi BPHN, doktrin Jimly/Soerjono Soekanto, RIA), Evaluasi UU 23/2014, pencarian arsip regulasi & PDF Concierge, tata naskah dinas (Permendagri 1/2023), serta verifikasi mandiri (Onboarding NIP ASN).
2. **Hasanah Bot (*Asisten Virtual Perumahan Griya Hasanah Sukaasih / GHS*)**:
   - **Domain**: Manajemen komunitas warga RT, kas lingkungan, dan operasional pos keamanan/kebersihan perumahan (termasuk alur kerja petugas keamanan Bang Wawan).
   - **Kapabilitas**: Pencatatan buku tamu (`!tamu`), laporan patroli/mutasi (`!patroli`, `!mutasi`), presensi ronda malam (`!hadir`, `!alpha`), rekonsiliasi iuran kas RT (`:8088`), pengumuman warga, dan tanya-jawab AD/ART paguyuban GHS.

### 1.1 Bukti Gesekan Arsitektur pada Kode Monolitik Saat Ini

Penggabungan kedua bot di dalam file monolitik [`main.py`](../../services/ai-orchestrator/main.py), [`graph.py`](../../services/ai-orchestrator/graph.py), dan [`rbac.py`](../../services/ai-orchestrator/rbac.py) telah memicu empat risiko nyata:

| No | Titik Gesekan | Lokasi Kode Saat Ini | Dampak Operasional |
|:--:|---|---|---|
| 1 | **Tabrakan Alur *Routing* & *Onboarding* NIP** | [`services/ai-orchestrator/main.py` (L154–L311)](../../services/ai-orchestrator/main.py) | Pesan pribadi (*japri*) bebas dari warga/petugas GHS (mis. Bang Wawan) yang di-*ACK* oleh backend `:8088` jatuh ke blok pengecekan *Whitelist ASN* dan nyaris memicu undangan registrasi NIP Kemendagri bila tidak ditambal *bypass* manual. |
| 2 | **Polusi *Keyword Detector* Lintas Domain** | [`services/ai-orchestrator/graph.py` (L59–L145, L670–L811)](../../services/ai-orchestrator/graph.py) | `REGULATION_KEYWORDS` memuat kata umum seperti `"aturan"`, `"evaluasi"`, `"saran"`, `"masukan"`. Jika warga GHS bertanya *"Bagaimana aturan evaluasi iuran warga?"*, sistem menginjeksi prompt **Doktrin Hukum Kemendagri (Permendagri 1/2023 & Putusan MK)** ke percakapan RT. |
| 3 | **Kebocoran Namespace Memori (*LTM Leakage*)** | [`services/ai-orchestrator/memory/namespace_map.py`](../../services/ai-orchestrator/memory/namespace_map.py) & [`hooks.py`](../../services/ai-orchestrator/memory/hooks.py) | Belum ada namespace khusus `ghs` di `NAMESPACE_MAP`. Saat pengguna `ghs` berinteraksi di jalur `general_chat_node` atau `complex_task_node` dengan `tool_domain="general"`, hook MemForge me-*recall* dari `"puu:orchestrator:main"` (melanggar Invariant #7 *Zero-Leakage Policy*). |
| 4 | **Pencampuran Toolset di ReAct Agent** | [`services/ai-orchestrator/graph.py` (L698–L786)](../../services/ai-orchestrator/graph.py) | Di baris L777, terdapat aturan `if keyword_detected and search_mcp_knowledge not in tools: tools.append(search_mcp_knowledge)` yang membuka akses RAG regulasi kedinasan kepada segmen non-kedinasan bila terdapat kata kunci yang bersinggungan. |

---

## 2. Prinsip Desain & Batas Tanggung Jawab (*Separation of Concerns*)

Pemisahan dilakukan pada **Lapisan Orkestrasi & Domain (`services/ai-orchestrator/submodules/`)**, tanpa perlu menduplikasi daemon transport WhatsApp (`services/whatsapp-bot-ai`) selama masih menggunakan satu nomor WhatsApp bersama, namun **siap dipisah menjadi multi-nomor (multi-instance)** kapan saja melalui endpoint HTTP terdedikasi.

```mermaid
flowchart TD
    WA["📱 WhatsApp Gateway (Baileys :3001)<br/>services/whatsapp-bot-ai"] -->|"POST /api/v1/chat<br/>atau /api/v1/{satria|hasanah}/chat"| INGRESS

    subgraph ORCH["services/ai-orchestrator (:8001)"]
        INGRESS["🧭 Thin Ingress Dispatcher (main.py)<br/>Resolusi Konteks Pengirim & Grup (Zero-Ambiguity)"]

        INGRESS -->|"Konteks: Kedinasan / ASN / Publik PUU"| SUB_SATRIA
        INGRESS -->|"Konteks: Grup GHS / Warga & Satpam GHS"| SUB_HASANAH

        subgraph SUB_SATRIA["🏛️ Sub-Modul: submodules/satria/"]
            S_ROUTE["router.py<br/>Whitelist ASN, Onboarding NIP,<br/>PDF Concierge, Legal Madya"]
            S_GRAPH["graph.py & prompts.py<br/>Doktrin Kemendagri, UU 23/2014,<br/>Permendagri 1/2023"]
            S_TOOLS["tools.py<br/>MCP Regulasi, Legal, Kantor, ULA"]
            S_MEM["MemForge Namespace:<br/>puu:* & bot:satria:memory"]
            S_ROUTE --> S_GRAPH --> S_TOOLS
            S_GRAPH -.-> S_MEM
        end

        subgraph SUB_HASANAH["🏡 Sub-Modul: submodules/hasanah/"]
            H_ROUTE["router.py<br/>Dispatcher Pos Satpam (!tamu, !patroli, !hadir)<br/>& Kas RT Webhook (:8088)"]
            H_GRAPH["graph.py & prompts.py<br/>Persona HasanahBot, Bang Wawan,<br/>& Tata Tertib AD/ART GHS"]
            H_TOOLS["tools.py<br/>Iuran GHS, Ronda, Pengumuman, AD/ART"]
            H_MEM["MemForge Namespace:<br/>ghs:komunitas:hasanah"]
            H_ROUTE --> H_GRAPH --> H_TOOLS
            H_GRAPH -.-> H_MEM
        end

        subgraph SHARED["⚙️ Shared Core (shared/)"]
            LLM["llm_provider.py (Groq -> OpenRouter -> DeepSeek)"]
            DOC["document_intelligence.py (Ekstraksi PDF/DOCX/Gambar)"]
            TOK["token_callback.py & pii_sanitizer.py"]
        end

        SUB_SATRIA -.-> SHARED
        SUB_HASANAH -.-> SHARED
    end

    H_ROUTE -->|"HTTP :8088"| GHS_API["🏡 GHS Keuangan & Pos Satpam API<br/>workspace/ghs-keuangan (:8088)"]
    S_TOOLS -->|"MCP Bridge / HTTP"| MCP_STACK["🏛️ Modular MCP Servers<br/>(:8002-:8018, :5433 pgvector)"]
```

---

## 3. Spesifikasi Struktur Direktori Target

Struktur baru di dalam `services/ai-orchestrator/` dirancang agar *backward-compatible* dengan skrip startup dan unit test yang sudah ada:

```text
services/ai-orchestrator/
├── main.py                        # Thin Ingress API & Context Dispatcher (/api/v1/chat, /api/v1/satria/chat, /api/v1/hasanah/chat)
├── rbac.py                        # Facade RBAC & resolusi identitas pengirim (memuat segmen dari DB/JSON)
├── shared/                        # Komponen infrastruktur bersama (bebas logika domain spesifik)
│   ├── __init__.py
│   ├── llm_provider.py            # get_llm(), failover chain Groq -> OpenRouter -> DeepSeek -> OpenAI
│   ├── text_utils.py              # _sanitize_message(), _truncate_prompt(), is_simple_greeting()
│   └── delivery.py                # _deliver_response_with_retry(), _extract_generated_document_attachment()
├── submodules/
│   ├── __init__.py
│   ├── satria/                    # 🏛️ SUB-MODUL 1: SATRIA BOT (Kedinasan Ditjen Bina Bangda)
│   │   ├── __init__.py
│   │   ├── router.py              # Alur Whitelist Guard, Onboarding NIP, PDF Archive Concierge, Legal Madya Handler
│   │   ├── prompts.py             # Persona Superadmin/Kantor, REGULATION_KEYWORDS, Doktrin Kemendagri 2026
│   │   ├── tools.py               # Loader tool khusus regulasi, legal, dokumen dinas, kantor, keluarga
│   │   └── graph.py               # StateGraph & ReAct agent khusus domain Satria + LTM namespace puu:* / bot:satria:memory
│   └── hasanah/                   # 🏡 SUB-MODUL 2: HASANAH BOT (Komunitas & Keamanan Perumahan GHS)
│       ├── __init__.py
│       ├── router.py              # Integrasi ke GHS Backend :8088 (!tamu, !patroli, !mutasi, !hadir, !alpha, klaim kas)
│       ├── prompts.py             # Persona HasanahBot, sapaan kontekstual Bang Wawan, GHS_RULES_KEYWORDS (AD/ART)
│       ├── tools.py               # Toolset eksklusif GHS (get/update iuran, ronda, pengumuman, search_ghs_rules)
│       └── graph.py               # StateGraph & ReAct agent khusus GHS (TANPA injeksi regulasi Kemendagri, LTM ghs:*)
└── graph.py                       # Compatibility wrapper (mendelegasikan run_orchestrator ke satria/hasanah sesuai segmen)
```

---

## 4. Kontrak Isolasi Antar Sub-Modul (*Zero-Leakage Guarantees*)

### 4.1 Resolusi Konteks Deterministik di Ingress (`is_hasanah_context`)
Sebuah pesan masuk diklasifikasikan ke **Sub-Modul Hasanah (`submodules/hasanah`)** jika dan hanya jika memenuhi salah satu syarat berikut:
1. Dikirim di dalam grup WhatsApp dengan nama/ID grup GHS (`"griya hasanah"`, `"ghs"`, `"sukaasih"`).
2. Memuat trigger eksplisit Hasanah (`!hasanah`, `@hasanah`, `!ghs`) atau command operasional pos satpam/warga (`!tamu`, `!patroli`, `!mutasi`, `!hadir`, `!alpha`, `!pindah`, `!izin`, `!satpam`, `klaim `, `setuju aud-`, `tolak aud-`, `jawab aud-`).
3. Pengirim memiliki segmen RBAC `"ghs"` di `USER_SEGMENTS` (baik melalui JID `@s.whatsapp.net` maupun `@lid` seperti Bang Wawan `247871219699963@lid` / `6288294969615@s.whatsapp.net`), **kecuali** pengirim memanggil trigger eksplisit `!satria`.

Seluruh pesan di luar kriteria di atas diarahkan sepenuhnya ke **Sub-Modul Satria (`submodules/satria`)**.

### 4.2 Isolasi Memori (MemForge LTM Namespace)
Sesuai **Invariant #7 `AGENTS.md`**, [`memory/namespace_map.py`](../../services/ai-orchestrator/memory/namespace_map.py) dan [`memory/hooks.py`](../../services/ai-orchestrator/memory/hooks.py) diperbarui dengan pemisahan tegas:
- **Sub-Modul Satria**: menggunakan namespace `puu:regulasi:pencari`, `puu:legal:analyst`, `puu:dokumen:verifikator`, `puu:naskah:penyusun`, `bot:satria:memory`, dan `puu:orchestrator:main`.
- **Sub-Modul Hasanah**: menggunakan namespace terisolasi baru `ghs:komunitas:hasanah` (agen `hasanah` / `hasanah_bot`, domain `ghs`). Sub-modul Hasanah **dilarang** membaca atau menulis ke namespace `puu:*`.

### 4.3 Isolasi Perkakas (*Strict Tool Gating*)
- Agen di dalam `submodules/hasanah/graph.py` hanya pernah diinisialisasi dengan:
  - Perkakas dasar aman (`get_current_time`, `search_web`, `summarize_url`)
  - Perkakas komunitas GHS (`get_ghs_dues`, `get_ronda_schedule`, `get_ghs_announcements`, `search_ghs_rules`, serta perkakas admin RT bila pengirim adalah pengurus RT)
  - **Tidak pernah** memuat `search_mcp_knowledge`, `search_regulation_sql`, atau `legal_evaluate_doctrine_tool`.
- Sebaliknya, `submodules/satria/graph.py` bersih dari perkakas kas RT/ronda GHS (kecuali dipanggil eksplisit oleh `superadmin`).

---

## 5. Rencana Implementasi Bertahap (*Phased Implementation Plan*)

Sesuai norma kerja bertahap (`AGENTS.md` §3 #16), implementasi dibagi menjadi **4 Fase Bernomor** yang atomik dan dapat diuji di setiap akhir fase:

### Fase 1: Ekstraksi Shared Core & Isolasi Namespace MemForge
- **Target Berkas**:
  - Buat `services/ai-orchestrator/shared/__init__.py`, `shared/llm_provider.py`, dan `shared/text_utils.py`.
  - Perbarui [`services/ai-orchestrator/memory/namespace_map.py`](../../services/ai-orchestrator/memory/namespace_map.py) & [`memory/hooks.py`](../../services/ai-orchestrator/memory/hooks.py) untuk mendaftarkan agen `hasanah` (`ghs:komunitas:hasanah`) dan memetakan `tool_domain="ghs"`.
- **Verifikasi**: Unit test resolusi namespace (`is_access_allowed("hasanah", "ghs:komunitas:hasanah") == True` dan `is_access_allowed("hasanah", "puu:orchestrator:main") == False`).

### Fase 2: Pembangunan Sub-Modul `submodules/hasanah/`
- **Target Berkas**:
  - Buat `services/ai-orchestrator/submodules/hasanah/prompts.py` (memindahkan persona `ghs`, profil kontekstual Bang Wawan, dan `GHS_RULES_KEYWORDS`).
  - Buat `services/ai-orchestrator/submodules/hasanah/tools.py` (mengisolasi perkakas GHS).
  - Buat `services/ai-orchestrator/submodules/hasanah/router.py` (memindahkan dispatcher `:8088` beserta normalisasi JID `@lid` dan fallback `action == "ACK"` ke graph Hasanah).
  - Buat `services/ai-orchestrator/submodules/hasanah/graph.py` (workflow LangGraph khusus Hasanah dengan `tool_domain="ghs"`).
- **Verifikasi**: Tes simulasi pesan satpam (`!tamu`, `!hadir`, chat bebas Bang Wawan, dan pertanyaan `"aturan iuran warga"`) memastikan 0% injeksi doktrin Kemendagri dan 0% pencegatan Onboarding NIP.

### Fase 3: Pembangunan Sub-Modul `submodules/satria/`
- **Target Berkas**:
  - Buat `services/ai-orchestrator/submodules/satria/prompts.py` (memindahkan `REGULATION_KEYWORDS`, `build_regulation_injection()`, persona `superadmin`/`kantor`/`keluarga`).
  - Buat `services/ai-orchestrator/submodules/satria/tools.py` (mengisolasi perkakas regulasi, legal, dokumen, kantor).
  - Buat `services/ai-orchestrator/submodules/satria/router.py` (memindahkan Whitelist Guard, Onboarding NIP, PDF Archive Concierge, dan Legal Madya Handler).
  - Buat `services/ai-orchestrator/submodules/satria/graph.py` (workflow LangGraph khusus Satria).
- **Verifikasi**: Tes kueri regulasi/doktrin dan alur onboarding NIP pegawai baru berjalan identik tanpa regresi.

### Fase 4: Integrasi Thin Ingress `main.py`, Endpoint Terdedikasi, & Regression Gate
- **Target Berkas**:
  - Refactor [`services/ai-orchestrator/main.py`](../../services/ai-orchestrator/main.py) menjadi *Thin Ingress Dispatcher* serta tambahkan endpoint spesifik `/api/v1/satria/chat` dan `/api/v1/hasanah/chat` (selain menjaga `/api/v1/chat` tetap kompatibel).
  - Jadikan [`services/ai-orchestrator/graph.py`](../../services/ai-orchestrator/graph.py) sebagai *compatibility shim* yang mendelegasikan panggilan ke `submodules.satria` atau `submodules.hasanah`.
  - Buat suite pengujian regresi `services/ai-orchestrator/tests/test_submodule_isolation.py`.
- **Verifikasi**: Jalankan pytest suite pada `services/ai-orchestrator/tests/`, `bash scripts/ops/mcp_health_check.sh`, dan verifikasi `curl /health` `:8001` serta `:8088`.
