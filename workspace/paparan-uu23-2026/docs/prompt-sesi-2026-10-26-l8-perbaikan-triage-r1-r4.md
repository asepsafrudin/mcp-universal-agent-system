# Brief Sesi L8 — Perbaikan Triage Defect (TASK-281, R1–R4)

**Tanggal:** 2026-10-26
**Task:** [`TASK-281`](../../../tasks/04_backlog/TASK-281-perbaikan-triage-r1-r4.md)
**Status report:** [`TASK-281-status.md`](../../../tasks/05_status_reports/TASK-281-status.md)
**Status awal:** BACKLOG — belum ada mutasi kanonik; D1–D4 OPEN
**Prasyarat:** TASK-280 selesai, tetapi laporan triage-nya telah diaudit dan ditemukan cacat.

> **Jangan memuat ulang percakapan lama.** Semua angka, temuan, dan path bukti yang
> dibutuhkan ada di brief ini dan di task file. Baca hanya berkas pada §1.

---

## 1. Baca dulu (maksimal 5 berkas)

1. `tasks/04_backlog/TASK-281-perbaikan-triage-r1-r4.md`
2. `tasks/05_status_reports/TASK-281-status.md`
3. `workspace/paparan-uu23-2026/scripts/build_diff_triage.py`
4. `workspace/paparan-uu23-2026/tests/test_diff_triage.py`
5. `workspace/paparan-uu23-2026/storage/reports/diff-triage.md` (§1–§3 cukup)

Jangan membaca seluruh `diff-triage.json` (525 KB) secara manual; gunakan kueri Python.

## 2. Konteks singkat

TASK-280 menghasilkan `diff-triage.{json,md}` dengan 1.063 item dan 6 kode. Audit 2026-10-26
menemukan empat cacat yang harus diperbaiki sebelum triage dipakai untuk prioritas repair:

- **K1** — 557 `NO_REGION` dilabeli konstan `AMBIGUOUS_SHORT_NUMBER`, termasuk kalimat
  panjang, nomor putusan, rujukan UU, nomor telepon, dan tanggal.
  Bukti: `build_diff_triage.py:232-245`; `diff-triage.md:169-209`.
- **K2** — ID duplikat: `[SRC-007 · hlm 7 · kutipan[0]]` muncul dua kali
  (`NO_DEFECT` + `POLICY_OR_LEGAL_LABEL`). Bukti: `diff-triage.json:3633-3656`.
- **K3** — AC triage (`23+49+64+4+266 = 406`) tidak sama dengan output
  (`994+64+4+1 = 1.063`); unit butir/halaman dicampur.
  Bukti: `docs/prompt-sesi-2026-10-25-l7-diff-l0-l4-dan-triage-defect.md:180`;
  `tasks/02_completed/TASK-280-diff-review-l0-l4-dan-triage-defect.md:123-124`.
- **K4** — Tidak ada field `catatan`; 266 catatan audit (155 token angka + 54 footer +
  57 ganda) tidak dapat diaudit dari output.
  Bukti: `tasks/05_status_reports/TASK-277-status.md:78`.

## 3. Baseline yang harus direproduksi di F0 (read-only)

| Metrik | Nilai |
| :-- | --: |
| Pointer L4 | 994 (`OK` 414 · `NO_REGION` 557 · residual 23) |
| Catatan audit | 266 = 155 token angka + 54 footer + 57 ganda |
| Konflik urutan baca | 64 halaman |
| Weak coverage | 4 halaman |
| Item triage lama | 1.063 = 994 + 64 + 4 + 1 policy |
| ID duplikat | 1 pasang |
| `slide_id` null | 7 item |

Gate F0: angka di atas cocok dengan sumber, dan `git status` pada enam direktori kanonik kosong.

## 4. Gate 0 — Keputusan Owner (WAJIB sebelum F1)

| Kode | Opsi | Rekomendasi |
| :-- | :-- | :-- |
| **D1** | **A** `NO_UNIQUE_REGION` + `subcode` (`SHORT_NUMBER`/`DUPLICATE_OCCURRENCE`/`PAGE_FOOTER`/`UNCLASSIFIED`), tetap 6 kode · **B** nama lama + `subcode` · **C** pecah 4 kode | **A** |
| **D2** | **A** satu item per `(doc,page,card_path)`, `code` primer, label hukum di `labels[]` · **B** satu baris per kode, `item_id` menyertakan kode | **A** |
| **D3** | **A** field `catatan` pada `storage/pointers/*.jsonl` · **B** berkas lain yang owner tunjuk | **A** |
| **D4** | **A** total terpisah per `unit` (`butir`/`halaman`) · **B** total datar + field `unit` | **A** |

Balasan owner cukup: `D1=A, D2=A, D3=A, D4=A` atau `pakai rekomendasi`.
F0 boleh dimulai sebelum jawaban; **F1–F4 diblokir** sampai Gate 0 dijawab.

## 5. Fase & gate

| Fase | Pekerjaan | Gate |
| :-- | :-- | :-- |
| **F0** | Recon read-only: reproduksi baseline, inventaris konsumen `diff-triage`, petakan `catatan` → subkode | Angka §3 cocok; 0 mutasi; daftar konsumen kosong selain docs |
| **F1** | **R4+R2:** field `catatan`/`konteks`/`rujukan_hukum`; merge policy ke `labels[]`; `item_id` unik; `schema_version` 1.1.0 | `--dry-run`; tes keunikan ID + field audit; diff < 300 baris |
| **F2** | **R1:** `NO_UNIQUE_REGION` + subkode berbasis `catatan`; `UNCLASSIFIED` eksplisit; hapus alasan fallback | 0 item `SHORT_NUMBER` tanpa bukti angka; distribusi subkode terekap |
| **F3** | **R3:** `unit`, total per unit, `coverage.population`; regenerasi `--apply` | Dua `--apply` sha256 identik; total per unit konsisten; `pytest` hijau |
| **F4** | Dokumentasi & penutupan: README §L7, anotasi AC TASK-280, status report, manifest, pindah task | `pytest`, `verify_output.py`, `tasks-check` hijau dengan log; `git status` kanonik kosong |

## 6. Perintah kanonik

```bash
V=/home/aseps/MCP/.venv/bin/python
cd /home/aseps/MCP/workspace/paparan-uu23-2026

# F0 — reproduksi baseline (read-only)
$V - <<'PY'
import json, glob, collections
p=[json.loads(l) for f in glob.glob('storage/pointers/*.jsonl') for l in open(f,encoding='utf-8') if l.strip()]
print('pointers', len(p), collections.Counter(x['status'] for x in p))
print('catatan', sum(1 for x in p if x.get('catatan')))
print('catatan jenis', collections.Counter(
    'ganda' if 'ganda' in (x.get('catatan') or '') else
    'angka' if 'angka' in (x.get('catatan') or '') else
    'footer' if ('halaman' in (x.get('catatan') or '') or 'kaki' in (x.get('catatan') or '')) else
    'lain'
    for x in p if x.get('catatan')))
d=json.load(open('storage/reports/diff-triage.json'))
ids=[f"{i['source_id']}·{i['page']}·{i['card_path']}" for i in d['items']]
print('items', len(ids), 'duplikat', len(ids)-len(set(ids)))
PY

# F1–F3
$V scripts/build_diff_triage.py --dry-run
$V scripts/build_diff_triage.py --apply
sha256sum storage/reports/diff-triage.json storage/reports/diff-triage.md
$V scripts/build_diff_triage.py --apply
sha256sum storage/reports/diff-triage.json storage/reports/diff-triage.md

# F4 — gate akhir
$V -m pytest tests -q
$V scripts/verify_output.py
make -C /home/aseps/MCP tasks-check
git status --porcelain -- storage/extracted storage/normalized storage/semantic storage/pointers storage/geometry storage/layout
```

## 7. Guardrail

- **Dilarang `sudo`.** Interpreter `/home/aseps/MCP/.venv/bin/python`.
- **Zero canon mutation:** hanya `storage/reports/` yang boleh ditulis.
- **Jangan repair L0/L3.** Semua usulan tetap di `repair_scope`; Jalur C ditunda.
- **Jangan mengubah viewer** `storage/diff/*.html`.
- **`--dry-run` default; `--apply`** hanya setelah gate fase dan persetujuan owner.
- **Diff per fase < 300 baris**; jika melebihi, pecah sub-fase.
- **Jangan mengulang audit dari nol**; gunakan baseline §3 dan bukti path di §2.

## 8. Definition of Done

- Semua AC TASK-281 §7 tercentang dengan bukti yang dapat dijalankan ulang.
- `diff-triage.{json,md}` deterministik; 0 ID duplikat; 266 catatan audit terverifikasi.
- README §L7 dikoreksi; AC TASK-280 dianotasi; status report TASK-281 terisi.
- Task dipindah ke `tasks/02_completed/`; manifest tersinkron; gate penuh hijau.
- 0 mutasi kanonik dibuktikan dengan `git status` + sha256.

---

## 9. Prompt siap tempel untuk sesi baru

> Lanjutkan **TASK-281 (Perbaikan Triage Defect R1–R4)**. Mulai dari read-only.
> Baca lima berkas ini saja: `tasks/04_backlog/TASK-281-perbaikan-triage-r1-r4.md`,
> `tasks/05_status_reports/TASK-281-status.md`,
> `workspace/paparan-uu23-2026/scripts/build_diff_triage.py`,
> `workspace/paparan-uu23-2026/tests/test_diff_triage.py`,
> `workspace/paparan-uu23-2026/storage/reports/diff-triage.md` (§1–§3).
> Jangan memuat ulang percakapan lama.
>
> Jalankan **F0 read-only**: reproduksi 994 pointer (414 `OK`, 557 `NO_REGION`, 23 residual),
> 266 catatan audit (155 angka + 54 footer + 57 ganda), 64 konflik, 4 weak, 1 ID duplikat,
> 7 `slide_id` null; pastikan `git status` pada `storage/{extracted,normalized,semantic,pointers,geometry,layout}` kosong.
>
> Lalu tanyakan Gate 0 dengan rekomendasi: **D1=A** (`NO_UNIQUE_REGION` + subkode),
> **D2=A** (satu item per butir + `labels[]`), **D3=A** (catatan dari pointer JSONL),
> **D4=A** (total per unit). Tunggu jawaban owner sebelum F1.
>
> Setelah dijawab, kerjakan F1→F4 sesuai gate di task file: F1 field audit + ID unik,
> F2 taksonomi `NO_UNIQUE_REGION`, F3 unit/populasi + regenerasi deterministik,
> F4 dokumentasi + gate penuh + pindah task ke `02_completed`. Laporkan bukti per gate
> (angka, sha256, exit code) dan jangan menyentuh data kanonik.
