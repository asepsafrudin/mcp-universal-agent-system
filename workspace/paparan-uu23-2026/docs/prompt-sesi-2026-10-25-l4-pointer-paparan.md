# Prompt Sesi Baru — L4 Pointer Paparan (TASK-277)

Dibuat: 2026-10-25
Status: **SELESAI** — dijalankan 2026-10-25 (F0–F4); B1 tetap terbuka
Task: `tasks/02_completed/TASK-277-pointer-paparan-l4-uu23.md` (selesai 2026-10-25)
Proyek: `/home/aseps/MCP/workspace/paparan-uu23-2026`

## 0. Baca hanya ini (hemat konteks)

1. `tasks/02_completed/TASK-277-pointer-paparan-l4-uu23.md` — rencana kanonik, AC, fase, risiko.
2. Dokumen ini — konteks ringkas + prompt siap tempel.
3. `workspace/paparan-uu23-2026/storage/reports/keputusan-angka-l3.md` §6 — baseline angka.
4. `workspace/paparan-uu23-2026/AGENTS.md` — batas direktori, perintah kanonik, larangan `sudo`.
5. Opsional: `tasks/01_active/TASK-276-mekanisme-validasi-rujukan-uu23.md` — mesin rujukan.

Jangan memuat ulang percakapan lama; semua angka baseline ada di §1.

## 1. Baseline (2026-10-25)

- L0: **17/17 PASS**; `python scripts/verify_output.py` → “17 dokumen, manifest, INDEX,
  dan verdict konsisten”.
- L3: **231/231 kartu**, **0 ERROR**, **151 temuan** (57 WARNING, 94 INFO);
  **164 `terverifikasi` / 67 `draft`**.
- Dari 67 draft: **52** hanya karena kutipan dipindah ke parafrase (INFO), **15** karena WARNING.
- 15 kartu WARNING: 10 kartu berisi WARNING angka (8 halaman bergambar/L0_GAP,
  `pengantar` 5 `TIDAK_LITERAL`, `share-bappenas` 9 label sumbu) dan 5 kartu berisi WARNING
  rujukan hukum (3 di antaranya kandidat FP bentuk “Nomor” vs “No.”).
- `pytest tests -q` proyek: **263 passed**; `ruff check` bersih.
- L4 belum punya spesifikasi selain nama “pointer paparan” (TASK-274/275).

## 2. Tujuan sesi

Membangun **L4 pointer paparan**: tautan deterministik dari butir kartu L3 ke bukti
halaman/region/kutipan L0 (dan status rujukan hukum), tanpa mengubah L0–L3.

## 3. Batas yang tidak boleh dilanggar

- `storage/extracted/`, `storage/normalized/`, `storage/semantic/` **beku**; jangan
  mengoreksi kartu/L0 di sesi ini.
- Tidak ada `sudo`; interpreter `/home/aseps/MCP/.venv/bin/python`.
- Artefak hanya di `storage/`; jangan menulis ke `scripts/`, `tests/`, `inputs/`, atau folder sumber.
- `--dry-run` default; tulis hanya dengan `--apply` setelah owner menyetujui.
- Jangan mengarang kutipan/pointer. Nilai yang hanya ada di citra harus berstatus
  `L0_GAP`/`HUMAN_VERIFIED`, bukan dipaksakan cocok.
- Jangan menyentuh `task-manager.py`, manifest task, atau task board lain tanpa perlu.

## 4. Urutan kerja & gate

| Fase | Isi | Gate |
| :-- | :-- | :-- |
| **F0** | Inventaris read-only, kontrak skema, sampel 10 kartu, bahan keputusan D1–D5 | laporan inventaris + `storage/pointers/schema.json`; 0 mutasi; `git status` bersih untuk storage bawah |
| **F1** | Resolver `scripts/build_pointers.py` untuk 1 dokumen/10 halaman | 10/10 halaman; pointer resolve atau residual berlabel; tes unit |
| **F2** | Kebijakan residual & gap B1 | semua butir berstatus; 0 hilang diam-diam; residual = baseline |
| **F3** | Produksi penuh 231 kartu + laporan + HTML opsional | 231/231; sha256 identik dua kali; `verify_output.py`; `pytest` |
| **F4** | Integrasi & penutupan | README/AGENTS; `make -C /home/aseps/MCP tasks-check`; task selesai |

**Berhenti setelah F0** dan ajukan D1–D5 kepada owner. Jangan implementasikan F1 sebelum
keputusan dijawab.

## 5. Keputusan owner yang harus dijawab (D1–D5)

| Kode | Pertanyaan | Rekomendasi |
| :-- | :-- | :-- |
| D1 | Definisi L4: (A) pointer bukti halaman/region/kutipan + status hukum; (B) pointer hukum saja; (C) pointer halaman saja | **A** |
| D2 | Granularitas: (A) per butir `data`/`kutipan`; (B) per kartu | **A** |
| D3 | Residual: (A) klasifikasi eksplisit tanpa pointer karangan; (B) buang butir yang tidak resolve | **A** |
| D4 | Format: (A) JSONL + Markdown + HTML opsional; (B) JSON tunggal | **A** |
| D5 | Impor hukum tertunda: (A) tunda, tandai `TIDAK_TERDAFTAR`; (B) impor dulu sebelum F3 | **A** |

## 6. Perintah kanonik

```bash
V=/home/aseps/MCP/.venv/bin/python
cd /home/aseps/MCP/workspace/paparan-uu23-2026
$V -m pytest tests -q
$V scripts/verify_output.py
make -C /home/aseps/MCP tasks-check
```

## 7. Prompt siap tempel

> Lanjutkan inisiatif Pipeline Paparan UU 23/2014 fase **L4 pointer paparan**
> (TASK-277) di `/home/aseps/MCP/workspace/paparan-uu23-2026`.
>
> Baca dulu, hanya ini: `tasks/02_completed/TASK-277-pointer-paparan-l4-uu23.md`,
> `workspace/paparan-uu23-2026/docs/prompt-sesi-2026-10-25-l4-pointer-paparan.md`,
> `workspace/paparan-uu23-2026/storage/reports/keputusan-angka-l3.md` §6, dan
> `workspace/paparan-uu23-2026/AGENTS.md`. Jangan muat ulang percakapan lama.
>
> Mulai dengan **F0 read-only**: inventaris butir kartu L3 yang dapat ditautkan, usulkan
> kontrak skema pointer, uji sampel 10 kartu lintas arketipe, dan susun bahan keputusan
> D1–D5 beserta rekomendasi. Jangan mengubah `storage/extracted/`, `storage/normalized/`,
> `storage/semantic/`, kartu, atau engine. Jangan implementasikan F1 sebelum saya menjawab
> D1–D5.
>
> Guardrail: tanpa `sudo`; interpreter `/home/aseps/MCP/.venv/bin/python`; artefak hanya di
> `storage/`; `--dry-run` default, tulis hanya dengan `--apply` setelah persetujuan; jangan
> mengarang kutipan/pointer. Akhiri F0 dengan: (a) tabel inventaris, (b) skema usulan,
> (c) D1–D5 dengan opsi + rekomendasi, (d) bukti 0 mutasi, dan (e) gate yang sudah dijalankan.
