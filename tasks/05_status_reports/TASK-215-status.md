# TASK-215 Status

**Task:** [TASK-215: Cabang Desain "Arah Pindah" — Enum `RELOKASI` + Field `pindah_ke`](../02_completed/TASK-215-arah-pindah-enum-relokasi.md)  
**Last Updated:** 2026-10-17  
**Updated By:** agent

---

## Current Status: COMPLETED

## Progress Checklist
- [x] Fase A — Bahan putusan `docs/pertimbangan-arah-pindah.md` (read-only)
- [x] Fase B — Keputusan pemilik (D1–D6 disetujui)
- [x] Fase C — Implementasi skema + data + guard

## Implementasi

| Komponen | Perubahan |
| :--- | :--- |
| Skema | enum `RELOKASI` + properti `pindah_ke` (`string\|null`, ≤200, prefiks alamat). Dua salinan identik: `config/schemas` & `inputs/schema` (sha `6a881ee2…`) |
| Linter | `ALLOWED_TIPES += RELOKASI` + 4 guard `_arah_pindah_messages()` |
| Enricher | `scripts/enrich_arah_pindah.py` — dry-run default, `--apply`, `.bak`, idempoten, patch master **+** blok `clean.md` |
| Pipeline | `compile_master_dataset.py --apply` memanggil enricher; INDEX diregenerasi dari master final |

## Bukti

| Item | Hasil |
| :--- | :--- |
| Record direlabel | **11** (tier A=5, D=6) |
| Diff master | `added=0`, `removed=0`, `changed=11`; field hanya `tipe_perubahan` + `pindah_ke` |
| Agregat | master tetap **825**; distribusi `RELOKASI` **11 (1.3%)** |
| Guard | 5 fixture: tanpa `pindah_ke` → gagal; instrumen luar → gagal; field nyasar → gagal; `Pasal`/`Sub Urusan` valid → lolos |
| Container | 6 `clean.md` diselaraskan (label + baris `Arah Pindah`) |
| Publik | `GET :8085/dokumen/SARM_KL_09_Bapanas.html` memuat `RELOKASI` + arah |
| Lint | **825 LOLOS** |
| PG | **492 · 164/164/164** |
| Determinisme | `compile --apply` ulang → master **byte-identik** |
| Keputusan | `docs/keputusan.md` **#28** |

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | `lint_sarmak_atomik.py`, `enrich_arah_pindah.py`, `compile_master_dataset.py`, `atomize_saran_kl_squad2.py` — `ruff` bersih |
| Data | ✅ | Diff terbatas; tier B/C tidak disentuh |
| Tests | ✅ | Guard 5/5 sesuai harapan; gate repo hijau |

## Blockers
None. Tier B (24 unik) tetap menunggu tinjauan manual terpisah.
