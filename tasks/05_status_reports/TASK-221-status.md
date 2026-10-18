# TASK-221 Status

**Task:** [TASK-221: Atomisasi Hulu Gap Lampiran UU 23/2014](../04_backlog/TASK-221-atomisasi-hulu-gap-lampiran-uu23.md)
**Last Updated:** 2026-10-18
**Updated By:** Command Code Agent

---

## Current Status: BACKLOG

Task dibuat dari rekomendasi TASK-220. Belum ada eksekusi; tidak ada mutasi.

## Progress Checklist
- [ ] Fase 0 — Skema staging + validator
- [ ] Fase 1 — C + I (13 sub)
- [ ] Fase 2 — N + H + R (14 sub)
- [ ] Fase 3 — X/F/B/O/W/AA/V/E/Q (14 sub)
- [ ] Fase 4 — Paket intake + dry-run
- [ ] Fase 5 — Apply setelah persetujuan

## Basis data

- 41 sub `ADA_MASUKAN` dengan bukti hulu: `storage/reports/status_sub_urusan_uu23.json`
- Detail bukti: `storage/reports/gap_lampiran_uu23_bukti_hulu.json`
- Katalog: `storage/reports/katalog_usulan_lampiran_uu23.json`

## Guardrail

- Fase 0–4 read-only.
- Fase 5 wajib backup + `--apply` + persetujuan eksplisit.
- Tidak menyentuh `BATANG_TUBUH`/`KAJIAN_NARATIF`.

## Next Steps

1. Mulai Fase 0: tetapkan skema staging dan validator.
2. Atomisasi C + I sebagai pilot.
3. Laporkan coverage 41/41 sebelum paket intake.

## Blockers

Tidak ada. Menunggu sesi eksekusi.
