# TASK-366 Status

**Task:** [TASK-366: Fase A Proposal 42 — Pengukuran Baseline Token Skema MCP Lokal](../02_completed/TASK-366-fase-a-pengukuran-token-skema-mcp-lokal.md)
**Last Updated:** 2026-12-30
**Updated By:** Zed Agent

---

## Current Status: ✅ COMPLETED

## Ringkasan Hasil

| Skenario | Server | Tool | Token skema |
|---|---:|---:|---:|
| Semua 11 server modular | 11 | 146 | 21.838 |
| Klien aktif Zed (`core` + `memory`) | 2 | 34 | 3.431 |
| `.mcp.json` (11 terukur; 3 entri tanpa baseline) | 11 | 146 | 21.838 |

- Coverage `cli-anything`: 56 tool / 4.857 token tercakup; 90 tool / 17.094 token di luar cakupan.
- Proyeksi hemat (semua server dimuat): CLI shell 15,1% / facade 14,8% per sesi 6 tugas (21,2% / 20,9% per request) — di bawah target ≥30%.
- **G1 TIDAK LULUS** (klien aktif 3.431 token < ambang stop 5.000) → Fase C `cli-anything` dihentikan.
- **Snapshot ulang 2026-12-30 pasca-`fs` (TASK-367):** 12 server / 154 tool = 22.820 token; Zed aktif 42 tool = 4.413 token; coverage 64 tool / 5.844 token vs 90 / 17.094; proyeksi facade 18,4% / 24,3%; G1 tetap tidak lulus.

## Progress Checklist
- [x] 366-A: Inventaris konfigurasi klien aktif
- [x] 366-B: Skrip pengukur `scripts/ops/measure_mcp_schema_tokens.py`
- [x] 366-C: Proyeksi skenario hemat
- [x] 366-D: Hasil & keputusan G1 di Proposal 42

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | `scripts/ops/measure_mcp_schema_tokens.py` (read-only) |
| Tests | ✅ | `pytest tests/test_measure_mcp_schema_tokens.py -q` → 2 passed |
| Docs | ✅ | Proposal 42 §4.2/§6/§7/§8 diperbarui; laporan di `storage/reports/mcp-schema-token-baseline-2026-12-30.{json,md}` |

## Blockers
None.

## Next Steps
1. Lanjut ke **TASK-367** (Fase B — integrasi `octofs` sebagai modul `fs`).
2. Fase C (`cli-anything`) tidak dijalankan; dievaluasi ulang hanya bila profil klien berubah (mis. memuat seluruh server) dan namespace tambahan disiapkan.
