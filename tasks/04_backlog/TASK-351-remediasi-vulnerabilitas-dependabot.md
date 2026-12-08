# TASK-351: Remediasi Kerentanan Dependabot (Repo Privat, Tanpa Biaya)

**Dibuat:** 2026-12-08
**Status:** BACKLOG — hasil sampingan pengaktifan Dependabot (TASK-350, Opsi C)
**Priority:** HIGH (3 kritis, 35 tinggi) — namun tidak memblokir merge
**Terkait:** TASK-350 (pengaman mode privat), TASK-347 (lingkup CI), `requirements-ci.txt`

---

## 1. Latar

Saat mengeraskan repositori (TASK-350, Opsi C) Dependabot **vulnerability alerts**
diaktifkan (gratis, tanpa GitHub Pro):

```
PUT /repos/asepsafrudin/mcp-universal-agent-system/vulnerability-alerts  → HTTP 204
```

Begitu aktif, GitHub melaporkan pada branch `main`:

> **90 vulnerabilities** — 3 critical · 35 high · 47 moderate · 5 low

Angka ini **belum ditriase**: bisa jadi sebagian berasal dari manifest yang tidak
dipakai produksi (mis. dependensi `workspace/*` eksperimental) dan sebagian nyata
pada jalur yang berjalan (server MCP, runner CI).

## 2. Yang TIDAK boleh dilakukan

- Jangan menaikkan versi massal tanpa menjalankan `make gate` (risiko regresi besar).
- Jangan menonaktifkan alerts agar laporan "bersih" — itu menyembunyikan risiko.
- Jangan menyalin token/DSN ke tempat baru saat memperbaiki konfigurasi.

## 3. Langkah kerja (usulan)

1. **Triase** (read-only):
   ```bash
   gh api repos/asepsafrudin/mcp-universal-agent-system/dependabot/alerts \
     -f state=open -f severity=critical --paginate \
     --jq '.[] | "\(.dependency.package.name) \(.security_advisory.severity) \(.dependency.manifest_path)"'
   ```
   Ulangi untuk `high`. Kelompokkan per `manifest_path`.
2. **Pisahkan** manifest produksi (server/runner) vs eksperimental (`workspace/*`,
   `archive/*`). Prioritas: produksi + severity critical/high.
3. **Perbaiki bertahap** per manifest, satu commit per kelompok; setiap langkah
   diakhiri `make gate` (dan `make test-ci` bila menyentuh dependensi CI).
4. Perbarui `requirements-ci.txt` hanya bila parity dibutuhkan
   (`make requirements-check` menjadi gerbangnya).
5. Catat pengecualian yang disengaja (mis. dependensi dev yang tidak dapat naik)
   beserta alasan + tanggal tinjau ulang.

## 4. Acceptance Criteria

- [ ] (Wajib) Daftar alert critical/high pada **manifest produksi** = 0.
- [ ] (Wajib) Setiap perubahan dependensi melewati `make gate` (exit 0).
- [ ] (Wajib) `make requirements-check` hijau (parity CI ↔ lokal).
- [ ] (Boleh) Alert pada manifest eksperimental/arsip didokumentasikan sebagai
      utang dengan alasan, bukan dibiarkan tanpa catatan.

## 5. Risiko & mitigasi

| Risiko | Mitigasi |
|---|---|
| Upgrade memutus server MCP | Satu kelompok per commit + `make gate` + `make contract-check` |
| Waktu habis pada 90 alert | Fokus critical/high pada manifest produksi lebih dulu |
| Dependabot PR membanjiri repo | Aktifkan per manifest setelah triase, bukan semuanya sekaligus |

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-12-08 | BACKLOG | Cline | Dibuat setelah alert Dependabot aktif (TASK-350): 90 kerentanan (3 critical, 35 high, 47 moderate, 5 low) pada `main`; belum ditriase |
