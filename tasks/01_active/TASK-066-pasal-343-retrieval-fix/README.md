# TASK-066: Investigasi & Fix Missing Pasal 343 di KB PUU

**Dibuat:** 2026-07-09
**Status:** 🟢 COMPLETED
**Priority:** HIGH (bug retrieval, lanjutan TASK-064)
**Assignee:** 🤖 Cline Agent (Cline IDE)

---

## 🔍 Root Cause

Pasal 343 **ADA** di database (`uu_23_2014_pasal_343`, sim=0.7605 untuk query "UU 23 Pasal 343 tentang BUMD").

Masalah: pgvector `ORDER BY embedding <=> ... LIMIT N` **tidak stabil** saat banyak row punya similarity score berdekatan. Dengan `LIMIT 20`, Pasal 343 kadang tidak masuk candidate pool meski sim-nya tinggi.

Bukti:
- `LIMIT 20` → 15 rows, Pasal 343 **tidak** muncul
- `LIMIT 30` → Pasal 343 rank 1 (sim=0.7605)
- Direct filter `metadata->>'pasal' = '343'` → sim=0.7605 (di atas threshold 0.6)

## 🔧 Solusi (2 lapis)

### 1. Pasal-aware re-ranking
- `_extract_pasal_numbers(query)` via regex `\b[Pp]asal\s+(\d+...)`
- `_boost_pasal_matches(rows, pasal_numbers)` — naikkan dokumen dengan pasal cocok ke top
- Candidate pool di-fetch dulu, baru re-rank, baru slice top 5

### 2. Naikkan candidate pool LIMIT 20 → 50
- Memberi ruang lebih besar agar pasal target masuk pool sebelum boost

## ✅ Verifikasi

```
Query: "UU 23 Pasal 343 tentang BUMD" (namespace=legal_regulations)
→ Dokumen 1: Pasal 343 | sim=0.7605
→ Isi: Pengelolaan BUMD paling sedikit harus memenuhi unsur: a. tata cara penyertaan modal; ...
→ Has pasal 343? True
```

## 📂 File

| File | Status |
|------|--------|
| `services/ai-orchestrator/mcp_tools.py` | MODIFIED (+pasal helpers, LIMIT 50, boost) |

---

*Status: 🟢 COMPLETED — Pasal 343 retrieval fixed*
