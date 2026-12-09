# TASK-356: Lokal AI Router (Ollama) — Naikkan Porsi Lokal Tanpa Membebani PC

**Dibuat:** 2026-12-09
**Status:** FASE 1–3 SELESAI; aktivasi router lokal **DITUNDA** (menunggu profil `linux_native` + model ≥3B)
**Priority:** MEDIUM
**Assignee:** aseps / Cline
**Terkait:** TASK-355 (guard biaya MAF), `llm_provider.py` (ai-orchestrator), `config/env/.env.ai`

---

## 1. Latar

Tujuan: memaksimalkan porsi tugas yang diproses **lokal (Ollama)** tanpa membebani PC.
Kendala: host 16 GB, **WSL2 dibatasi 8 GB** (insiden panic saat 12 GB), **tanpa GPU**,
`MemAvailable` ±3,4 GB. Strategi: bagi tugas cloud (berat) vs lokal (ringan).
Embedding sudah 100% lokal. Eksperimen ini fokus menaikkan porsi Ollama pada **router intent**.

## 2. Yang dikerjakan

### Fase 1 — Readiness (lokal, non-sudo)
- [x] `ollama pull qwen2.5:0.5b` (397 MB) — load 2,3 dtk, ±106 tok/s, RAM +0,5 GB (aman)
- [x] Uji OpenAI-compat `/v1/chat/completions` → OK
- [x] Knob env di `.env.ai`: `LOCAL_AI_PROFILE=wsl_tiny`, `LOCAL_ROUTER_ENABLED=0` (OFF),
      `OLLAMA_CHAT_MODEL=qwen2.5:0.5b`, `OLLAMA_CHAT_BASE_URL=http://localhost:11434/v1`
- [x] Laporan: `storage/reports/OLLAMA-LOKAL-FASE1-20261209.md`
- [ ] (butuh sudo — untuk pemilik) override systemd ollama `MAX_LOADED_MODELS=1`/`NUM_PARALLEL=1`

### Fase 2 — Integrasi kode (tercommit)
- [x] `_ollama_candidate()` di `services/ai-orchestrator/shared/llm_provider.py`
- [x] Prepend kandidat **khusus `role="router"`** gated `LOCAL_ROUTER_ENABLED=1`
- [x] Fallback otomatis ke cloud (urutan kandidat: ollama → groq → openrouter → deepseek)
- [x] Tes: `tests/test_llm_provider_local_router.py` (5 tes) — `8 passed`
- [x] `make gate` hijau; commit `53c47013`

### Fase 3 — Benchmark & keputusan (tercommit + laporan)
- [x] Harness reusable `scripts/ops/bench_router_local_vs_cloud.py` (commit `e668d80c`)
- [x] Benchmark 44 pesan (22 COMPLEX + 22 GENERAL), prompt/parsing identik produksi
- [x] Hasil: **0.5b = 56,8%** | **1.5b = 59,1%** | **Groq = 100%**
- [x] Kesimpulan: model kecil **tidak layak** (bias berlawangen: 0.5b over-route, 1.5b under-route)
- [x] Laporan: `storage/reports/ROUTER-BENCHMARK-20261209.md` + `.json`

## 3. Acceptance Criteria

- [x] Kandidat Ollama dapat disuntik tanpa mengubah perilaku default (flag OFF).
- [x] Fallback cloud tetap berfungsi bila Ollama gagal/timeout.
- [x] Harness benchmark reusable + terdokumentasi.
- [ ] Router lokal diaktifkan **hanya** bila model ≥3B lolos benchmark (rekomendasi F1 ≥ 0,9).

## 4. Subtasks sisa (pasca `linux_native`)

- [ ] Boot Linux native (RAM penuh ±16 GB, 10 core/16 thread) — di luar repo
- [ ] `ollama pull qwen2.5:3b` (lalu opsional `qwen2.5:7b`)
- [ ] Set `LOCAL_AI_PROFILE=linux_native` di `.env.ai`
- [ ] Re-benchmark `python scripts/ops/bench_router_local_vs_cloud.py --only ollama --ollama-model qwen2.5:3b`
- [ ] Bila F1 ≥ 0,9 → `LOCAL_ROUTER_ENABLED=1` + `sudo systemctl restart mcp-ai-orchestrator` + pantau `free -h`

## 5. Bukti (terukur)

- Fase 1: first-load 0.5b 2,32 dtk; 7 token / 66 ms; RAM `used` 4,3 → 4,8 Gi; avail 3,0 Gi.
- Fase 2: 8 tes lolos; `ruff` bersih; smoke end-to-end menampilkan urutan kandidat
  `('ollama','qwen2.5:0.5b'), ('groq',…), ('openrouter',…), ('deepseek',…)` + JSON intent valid.
- `make gate` OK (lint + 1259 test hub + mypy + satria-mcp 32 + satria-bot + pii/secret scan).
- Fase 3: lihat tabel di `storage/reports/ROUTER-BENCHMARK-20261209.md`.

## 6. Keputusan

- **Router intent tetap cloud (Groq `gpt-oss-120b`, 100%).** Kecepatan lokal tidak menebus akurasi ~acak.
- **Embedding & RAG tetap lokal** (sudah optimal, porsi Ollama terbesar & termurah).

## 7. Risiko & mitigasi

| Risiko | Mitigasi |
|---|---|
| Model kecil bias arah tak menentu (0.5b over-route, 1.5b under-route) | Tidak diaktifkan; gate benchmark F1 ≥ 0,9 sebelum enable |
| RAM WSL 8 GB (insiden panic saat 12 GB) | Jangan naikkan `memory=`; model besar menunggu `linux_native` |
| `OLLAMA_NUM_THREAD` bukan env valid | Kontrol thread via `num_thread` request / `OLLAMA_SCHED_SPREAD` |

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-09 | FASE 1–3 SELESAI | Cline | Lokal AI Router: readiness (pull 0.5b, knob env OFF, uji memori/latensi), integrasi `_ollama_candidate()` gated role=router (commit `53c47013`), benchmark 0.5b/1.5b vs Groq (commit harness `e668d80c`). Hasil tegas: model kecil 56–59% vs cloud 100% → router tetap cloud; aktivasi ditunda ke `linux_native` + model ≥3B. |