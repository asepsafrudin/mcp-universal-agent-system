# Investigasi Record Ganda Dataset Atomik SARM (TASK-212 Fase A)

> **Sifat:** read-only — tidak ada record/dataset yang diubah. Dibuat: **2026-10-17**.
> **Kesimpulan singkat:** duplikat **bukan** akibat eksekusi ganda antar-agen. Cacat **deterministik**
> di `build()` atomizer: fallback memproses berkas yang sama **dua kali** karena berkas itu ada di
> `atomize` **dan** `narrative`. Terdampak: **KL-17 (11 duplikat)** dan **KL-26 (3 duplikat)**.

## 1. Alat & cara reproduksi

```bash
cd /home/aseps/MCP/workspace/evaluasi-uu23-2014
/home/aseps/MCP/.venv/bin/python scripts/audit_record_ganda.py   # exit 1 selama temuan ada
```

Auditor membandingkan **seluruh field** master (union semua kunci, kecuali `id_usulan`) dan
memetakan risiko laten di seluruh konfigurasi `OUTPUTS` atomizer. Bukti pendukung:

```bash
/home/aseps/MCP/.venv/bin/python - <<'PY'
import importlib.util
spec = importlib.util.spec_from_file_location("a", "scripts/atomize_saran_kl_squad2.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
m.SRC = m.BASE / "storage/reports/saran_masukan_kl_extracted"
for squad, no in [("4", "17"), ("3", "26")]:
    cfg = next(c for c in m.OUTPUTS[squad][0] if c["no"] == no)
    print(no, len(m.build(cfg)["records"]))
PY
# -> 17 22 ; 26 6   (dua eksekusi berturut-turut menghasilkan angka sama)
```

## 2. A.1 — Mekanisme di atomizer (`scripts/atomize_saran_kl_squad2.py`)

1. `build()` menjalankan extractor primer untuk tiap berkas di `atomize`: tabel atomizable
   (`atomize_range`) lalu heading `#### N.` (`atomize_numbered`) — baris 528–538.
2. Jika **belum ada** record, dua fallback dijalankan berurutan:
   - `atomize_narrative_numbered` (baris 540–544), lalu
   - `atomize_sections` untuk heading `## N.` (baris 545–549).
3. Kedua fallback mengiterasi **`out["atomize"] + out["narrative"]` tanpa deduplikasi**. Untuk
   `KL-17` dan `KL-26`, berkas yang sama terdaftar di kedua daftar:

   | Dokumen | `atomize` | `narrative` | Overlap |
   | :--- | :--- | :--- | :--- |
   | `KL-17` | `17_Bappenas_…` | `17_Bappenas_…` | ya |
   | `KL-26` | `26_Kemenekraf_…` | `26_Kemenekraf_…` | ya |

4. `seq` berlanjut lintas pass, sehingga pass kedua menerbitkan **ID baru** untuk isi yang sama:
   `KL-17-001…011` lalu `KL-17-012…022`; `KL-26-001…003` lalu `KL-26-004…006`.
   Inilah sebab duplikat tampak sebagai record sah (ID unik) di seluruh turunan.

**Perbaikan yang disarankan (Fase B, belum dijalankan):** dedup daftar fallback sekali, mis.
`fallback_files = list(dict.fromkeys(out["atomize"] + out["narrative"]))`, lalu pakai di kedua loop.
Tidak perlu mengubah extractor primer maupun skema.

## 3. A.2 — Artefak batch & dugaan eksekusi ganda (tidak terbukti)

- Penulisan batch memakai mode **`"w"`** (`main()` baris 666) — **overwrite**, bukan append.
  Eksekusi berulang menghasilkan isi yang sama (idempoten), bukan akumulasi.
- Mtime seluruh `batch_kl_squad{2,3,4}.jsonl` **identik** (`Oct 16 22:47`) dan
  `batch_daerah_squad5.jsonl` juga `22:47` — konsisten dengan satu regenerasi, bukan tulis berselang.
- Tidak ditemukan `*.bak`/log eksekusi tambahan di `storage/processed/saran_masukan_atomik/`.
- Eksekusi ulang `build()` dewasa ini **mereproduksi** 22/6 record tanpa perlu dua agen.

⇒ Hipotesis "dua eksekutor menulis hasil yang sama / append" **tidak diperlukan dan tidak didukung
bukti**. Cacat sepenuhnya dapat dijelaskan oleh kode generator.

## 4. A.3 — Pembeda dokumen terduplikasi vs aman

Seluruh dokumen berikut punya irisan `atomize ∩ narrative`, tetapi hanya dua yang terduplikasi:

| Dokumen | Tabel atomizable | `#### N.` | `## N.` | Fallback dipakai? | Record | Duplikat |
| :--- | ---: | ---: | ---: | :---: | ---: | ---: |
| `KL-17` | 0 | 0 | 11 | **ya** | 22 | **11** |
| `KL-26` | 0 | 0 | 0 | **ya** | 6 | **3** |
| `KL-09` | 2 | 0 | 0 | tidak | 5 | 0 |
| `KL-19` | 3 | 0 | 0 | tidak | 3 | 0 |
| `KL-31` | 3 | 0 | 0 | tidak | 9 | 0 |
| `KL-35` | 3 | 0 | 0 | tidak | 9 | 0 |
| `KL-28` | 24 + 1 | 0 | 0 | tidak | 30 | 0 |
| `KL-06` | 5 + 4 | 0 | 0 | tidak | 125 | 0 |
| `KL-16` | 3 | 0 | 0 | tidak | 22 | 0 |

**Pembeda yang menentukan:** extractor primer menghasilkan record. Bila tabel atomizable (atau
`#### N.`) ada, `records` tidak kosong → fallback tidak pernah dijalankan → irisan daftar tidak
berdampak. `KL-17` hanya punya `## N.` dan `KL-26` hanya punya daftar bernomor `1. **…**`; keduanya
baru tertangkap di fallback, sehingga irisan daftar menggandakan hasil.

## 5. A.4 — Pemetaan seluruh kandidat (bukan hanya 14)

**Duplikat penuh (semua field minus `id_usulan`): 14 grup = 14 record berlebih.**

| Dokumen | Record | Duplikat | Unik | Pola ID |
| :--- | ---: | ---: | ---: | :--- |
| `SARM-KL-17` | 22 | 11 | 11 | `001≡012`, `002≡013`, …, `011≡022` |
| `SARM-KL-26` | 6 | 3 | 3 | `001≡004`, `002≡005`, `003≡006` |

**Tidak ada tabrakan ID lintas batch:** 808 record batch + 31 record `pilot_sarmak_atomik.jsonl`
= 839 record master, seluruh `id_usulan` unik.

**Duplikat parsial yang diperiksa dan ditolak (bukan fantom):**

| Pasangan | Beda field | Kesimpulan |
| :--- | :--- | :--- |
| `DAERAH-08-089` / `090` | `sub_bidang_urusan` (Kesehatan Hewan vs Pengendalian Bencana Pertanian) | record berbeda; teks rekomendasi kebetulan sama |
| `KL-13-006` / `007` | `halaman_sumber` 5 vs 6; `keterangan` = lanjutan butir 6 | record berbeda (sambungan halaman) |
| `KL-24-007` / `008` | `sub_bidang_urusan`, `kolom_tambahan`, `kelas_lampiran` | dua sub-bidang berbeda |
| `DAERAH-19-001` / `009` | `keterangan` & `kolom_tambahan` berbeda (Pasal 13A vs BAB XVIA) | **bukan duplikat** — lihat §6 |

Hasil pemetaan risiko laten seluruh `OUTPUTS`: **hanya `KL-17` dan `KL-26`**. Dokumen lain aman
selama extractor primernya menghasilkan record (lihat §4).

## 6. Temuan samping (di luar lingkup dedup) — pemetaan kolom `DAERAH-19`

Header tabel Natuna: `No | Ketentuan UU No. 23/2014 | Rumusan Eksisting UU 23/2014 | Rumusan Usulan
Perubahan | Dasar Pertimbangan & Urgensi | Tujuan & Manfaat`. `roles()` memetakan **`EKSISTING`** dan
**`RUMUSAN`** ke indeks kolom yang sama (kolom 2), sehingga `pokok_masalah` dan
`bunyi_rekomendasi_saran` keduanya berisi `"Belum diatur."` untuk baris yang kolom eksisting-nya
kosong. Isi usulan yang sebenarnya terselamatkan di `kolom_tambahan` dan `keterangan` (verbatim),
jadi **record-nya tidak boleh dihapus** — yang perlu diperbaiki adalah pemetaan kolom (kandidat task
terpisah, di luar TASK-212).

## 7. Rencana Fase B (menunggu go-ahead pemilik — **belum dijalankan**)

1. **Perbaiki generator** (`dedup` daftar fallback) → `build()` menghasilkan `KL-17=11`, `KL-26=3`.
2. **Regenerasi deterministik** `clean.md` `KL_17`/`KL_26` + `batch_kl_squad3/4.jsonl`; kontrol
   determinisme: jalankan dua kali, diff hanya pada 14 record berlebih.
3. **Re-baseline master** dengan gerbang mutasi: `.bak` → dry-run → `--apply` → verifikasi diff
   (`removed = 14 record duplikat`, `added = {}`, `changed existing = 0`), target **839 → 825**.
4. **Gerbang turunan:** `audit_record_ganda.py` exit **0**, lint kanonik hijau, baseline PG
   `492 · 164/164/164` terjaga, `stage_inputs.py`, manifest 44 dok / 825 record, snapshot &
   kanal publik disegarkan.
5. **Catat keputusan** di `docs/keputusan.md` + arsipkan TASK-212 setelah gate hijau.

**Guardrail:** langkah 1–5 adalah mutasi dataset dan **tidak boleh** dijalankan tanpa go-ahead eksplisit.

## 8. Hasil Fase B (dieksekusi 2026-10-17, keputusan #27)

| Item | Hasil |
| :--- | :--- |
| Fix | `fallback_files = list(dict.fromkeys(out["atomize"] + out["narrative"]))` untuk kedua fallback |
| Kontrol determinisme | squad2/5 identik · squad3 **−3** · squad4 **−11** · **0 added/changed** |
| Container berubah | hanya `SARM_KL_17_Bappenas_clean.md` & `SARM_KL_26_Kemenekraf_clean.md` |
| Master | **839 → 825** (`added=0`, `removed=14`, `changed existing=0`) |
| Target | **445 BATANG_TUBUH · 297 LAMPIRAN_URUSAN · 83 KAJIAN_NARATIF** |
| Auditor | `audit_record_ganda.py` → **0 grup · 0 risiko laten · exit 0** |
| Lint | **825 LOLOS** |
| Baseline PG | **492 · 164/164/164** |
| Manifest | **44 dok · 825 rec · 297 lampiran** |
| Kanal publik | redline **825 butir** · arsip :8085 · 43 halaman dokumen (KL-17=11, KL-26=3) |

Berkas rollback `.pre-task212.bak` dihapus setelah seluruh gate hijau.
