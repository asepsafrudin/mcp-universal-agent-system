# TASK-215 Status

**Task:** [TASK-215: Cabang Desain "Arah Pindah" — Enum `RELOKASI` + Field `pindah_ke` (Bahan Putusan + Implementasi Bergerbang)](../04_backlog/TASK-215-arah-pindah-enum-relokasi.md)  
**Last Updated:** 2026-10-17 15:31  
**Updated By:** agent

---

## Current Status: BACKLOG

Desain sudah disepakati (Q1/Q2/Q3); menunggu **bahan putusan + go-ahead pemilik** untuk implementasi.

## Progress Checklist
- [x] Persiapan: task `04_backlog/TASK-215-…` + status report; inventaris read-only siap
- [ ] Fase A — Bahan putusan `docs/pertimbangan-arah-pindah.md` (read-only)
- [ ] Fase B — Keputusan pemilik (enum + field)
- [ ] Fase C — Implementasi skema+data + guard (setelah go-ahead)

## Bukti awal (read-only)
- `scripts/audit_arah_pindah.py` → `storage/reports/audit_arah_pindah.{md,json}`: **A=5 · B=26 · D=6 · C=3 = 40 kandidat**.
- Contoh: `SARM-KL-09-001` (kini `PENGHAPUSAN`) sebenarnya **relokasi** (Pasal 12 ayat (2)`c` → ayat (1)`g`).
- Keputusan disepakati: Q1 datar/terstruktur dalam ruang UU 23 (`pindah_ke`); Q2 hanya UU 23 (instrumen luar → `keterangan`); Q3 inventaris dulu (selesai).

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ⏳ | Belum diimplementasi (`ENUM_TIPE`/skema) |
| Data | ⏳ | Belum ada relabel (menunggu keputusan) |
| Docs | ⏳ | Bahan putusan belum ditulis |

## Blockers
Menunggu **keputusan pemilik** (enum `RELOKASI` + nama/format `pindah_ke` + pola guard) — bukan blocker teknis.

## Next Steps
1. Fase A: tulis `docs/pertimbangan-arah-pindah.md` (inventaris + opsi + rekomendasi + checklist keputusan).
2. Fase C (setelah go-ahead): `RELOKASI` + `pindah_ke`; relabel tier A/D; guard fail-fast; lint hijau.
3. **Urutkan setelah TASK-212** (dedup) bila sama-sama menyentuh record KL-17/26.
