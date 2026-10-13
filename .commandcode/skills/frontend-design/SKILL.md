---
name: frontend-design
description: Playbook merancang & membangun frontend profesional anti-"AI slop" di workspace MCP. Wajib memakai gate `frontend_detect` (detector Impeccable, deterministik) + `browser_screenshot` sebelum menyatakan selesai. Gunakan saat "rancang frontend", "desain UI profesional", "buat dashboard/landing", "polish UI", "audit desain frontend", "hindari/coba AI slop", "review UI".
argument-hint: "[brief|build|audit|critique|polish]"
---

# Frontend Design — Anti "AI Slop"

Playbook merancang frontend profesional. Prinsip: **lihat dulu, bangun di atas design system, tulis brief.** Gate objektif: `frontend_detect`.

## Kapan dipakai

- Membangun halaman/komponen UI baru (stack default: React 19 + Vite + Tailwind v4).
- Audit "apakah ini AI slop".
- Polish UI sebelum ship.

## Akar "AI Slop" (3 penyebab)

1. **Tidak pernah melihat hasil** → wajib screenshot + `frontend_detect` sebelum selesai.
2. **Permukaan generatif terlalu lebar** → bangun di atas design system + token, komposisi bukan karangan.
3. **Tidak ada brief** → tulis `DESIGN.md` dulu.

## Alur (imperatif)

1. **Brief.** Tentukan persona pengguna, tujuan, tone, arah visual. Tulis `DESIGN.md` (token + skeleton + states). Bila perlu `PRODUCT.md`.
2. **Token.** Palet tinted (bukan abu murni), skala tipografi, ritme spacing, skala radius — konsisten dari satu sumber.
3. **Build.** React 19 + Vite + Tailwind v4. Komposisi dari primitif (bukan mengarang). Konten nyata. States: loading/empty/error + responsif mobile.
4. **Gate objektif.** Panggil tool `frontend_detect` pada output (file/dir/URL). Iterasi sampai exit `0` (atau hanya advisory). Target: 0 primary findings kategori slop.
5. **Lihat.** `browser_screenshot` desktop + mobile. Kritik rubrik: hierarki, ritme spacing, kontras WCAG, alignment, density, orisinalitas. Revisi.
6. **Selesai** hanya bila: gate `frontend_detect` lolos AND screenshot dikritik.

## Anti-Pattern Terlarang (ringkas — detail `references/anti-patterns.md`)

- Gradien ungu-indigo default (`ai-color-palette`).
- Font overused: Inter/Arial/system (`overused-font`).
- Teks abu di atas background berwarna (`gray-on-color`).
- Hitam/abu murni (selalu tint).
- Kartu bersarang (`nested-cards`).
- Bounce/elastic easing (`bounce-easing`).
- Ikon-tile rounded-square di atas heading (`icon-tile-stack`).
- Kontras < WCAG AA (`low-contrast`).
- Hero center + emoji, "3 kartu fitur" generik.

## Aturan Keputusan

- `frontend_detect` exit `2` → WAJIB revisi sebelum "selesai". exit `0` = lolos gate.
- exit `1` = target tak terbaca (operasional) → perbaiki path/URL, bukan desain.
- Detector = **bukti teknis, bukan jaminan rasa desain**. Tetap pakai screenshot + critique untuk hierarki/rasa.
- Inline waiver (bila disengaja + beri alasan): `<!-- impeccable-disable <rule>: alasan -->`.

## Model

Task frontend dirutekan ke model kuat — **bukan** `qwen2.5-coder:7b` (desain butuh penalaran).

Opsi (cloud-first, fallback on-prem GPU):
- **Cloud (primer):** Groq `gpt-oss-120b` / OpenAI gpt-4o.
- **On-prem GPU (fallback teks):** RunPod vLLM `RUNPOD_VLLM_TEXT_ENDPOINT_ID` (`m1arai9rnwwau7`, model `huihui-ai/deepseek-r1-distill-qwen-14b-abliterated`) via OpenAI-compat `/openai/v1/chat/completions`, key `RUNPOD_VLLM_API_KEY`. Catatan: model **reasoning** (R1-distill) → pakai `stream:true`/`max_tokens` kecil; **text-only**.
- **Vision (kritik visual):** **primer OpenRouter** `google/gemini-2.5-flash` (key `OPENROUTER_API_KEY`, OpenAI-compat `https://openrouter.ai/api/v1`) — murah (~$0.0008/call), no cold-start, deskripsi akurat + menangkap masalah kontras; alternatif kualitas tinggi `qwen/qwen3-vl-235b-a22b-instruct`. Fallback GPU: RunPod `RUNPOD_VLLM_VISION_ENDPOINT_ID` (`qi2tml56v6cf1p`, Qwen2.5-VL-7B, on-demand). Groq `meta-llama/llama-4-scout` (latensi rendah — pending enable di project Groq). **Wajib prompt netral** — VLM (bahkan yang kuat) andal untuk deskripsi/titik-issues TAPI bukan penilai holistik slop → detector `frontend_detect` tetap otoritatif.

Wiring router `ai-orchestrator` (`graph.py:get_llm`) agar auto-route frontend→opsi di atas = tindak lanjut (config sudah tersedia).

## Terkait

- Tool: `frontend_detect` (gate), `browser_screenshot`.
- Persona: `frontend-designer`, `frontend-critic`.
- Engine: `vendor/impeccable/bin/impeccable` (engine v4.0.0, Apache-2.0, telemetry off via `DO_NOT_TRACK=1`).
- Task: `tasks/01_active/TASK-188-frontend-agent-impeccable.md`.
