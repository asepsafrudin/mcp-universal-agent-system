# AGENTS.md — Evaluasi UU 23 2014 (aturan lokal proyek)

> Pelengkap, bukan pengganti, aturan root `/home/aseps/MCP/AGENTS.md` (16 protokol).
> Bila bertentangan, aturan root yang menang.

## Identitas

- **Nama:** Evaluasi UU 23 2014 · **slug:** `evaluasi-uu23-2014`
- **Tujuan:** triase format, verifikasi manual (HITL), dan evaluasi saran/masukan revisi UU 23/2014.
- **Sifat:** melengkapi router HITL kanonik di `workspace/korespondensi-server` — **jangan** menyalin ulang.

## Aturan wajib

1. **`inputs/` adalah beku.** Jangan menyunting berkas di dalamnya. Bahan diambil ulang lewat
   `scripts/stage_inputs.py`. Bila butuh bahan baru, tambahkan ke daftar di skrip itu agar
   `SOURCES.json` ikut mencatatnya.
2. **Storage isolation.** Hasil kerja (atestasi, laporan, ekspor) -> `storage/`.
   Dilarang menulis keluaran data ke `scripts/`, `review/`, atau `tools/`.
3. **Mutasi data wajib bergerbang.** Setiap perubahan dataset/skema/DB: backup `.bak`
   + dry-run sebagai default + flag `--apply` + **persetujuan eksplisit pemilik** sebelum dijalankan.
4. **Dilarang `sudo`** di dalam `/home/aseps/MCP`.
5. **Port:** konsultasi `config/port-registry.json` sebelum membuka layanan; daftarkan alokasi baru.
6. **Namespace LTM:** gunakan `puu:regulasi:pencari`, `puu:legal:analyst`, atau `shared_legal`.
   `default` dilarang. (`evaluasi_uu23` di SOP doc 10 belum selaras taksonomi — jangan dipakai
   sampai diperbaiki.)
7. **Kode bersama jangan difork.** Resolver `generate_matriks_komparasi_redline_v4.py` dan
   router `evaluasi_uu23.py` tetap otoritatif di lokasi asalnya; proyek ini hanya merujuk.
8. **Interpreter:** `/home/aseps/MCP/.venv/bin/python` (tanpa sudo).
9. **Skill:** alur berulang dibakukan sebagai Agent Skill; perluas `daerah-revision-extractor` /
   `kl-revision-extractor` yang sudah ada, jangan membuat skema taksonomi kelima.
10. **Kanal baca statis (`serve/`).** Server `serve/serve_reports.py` (port **8085**, terdaftar) hanya
   **menyajikan HTML turunan** (read-only) dan **wajib menyajikan konten teredaksi PII**. Bukan
   pengganti portal kanonik `/api/uu23`; perubahan data tetap lewat jalur dataset yang bergerbang.

## Definisi "selesai" per dokumen (HITL)

Sebuah dokumen dianggap selesai bila **ketiganya** terpenuhi:

1. **Triase:** `status_triase` di `manifests/dokumen_sumber.json` bernilai `TERVERIFIKASI`.
   Status ini **diturunkan** oleh `scripts/build_doc_manifest.py` dari atestasi aktif —
   bukan diisi manual.
2. **Verifikasi field:** setiap **field non-null** pada setiap record memiliki atestasi
   (`SETUJU`/`KOREKSI`/`KOSONGKAN`) dengan `sha256_master` dan `sha256_sumber` yang cocok.
   Field bernilai `null`/kosong **dikecualikan** (null-exempt) dan tidak memerlukan baris
   atestasi (lihat `review/README.md`).
3. **Nol menggantung:** tidak ada verdict `FLAG` yang belum diselesaikan.

## Gerbang sebelum menyatakan selesai

- `scripts/lint_sarmak_atomik.py` **hijau** atas dataset kanonik (master + tiap batch). Linter ini
  menegakkan `config/schemas/sarmak_atomik.schema.json`; klaim "lint hijau" tidak sah bila linter
  berjalan dalam mode legacy (skema tak termuat) — lihat `README.md` §6.4.
- `scripts/build_doc_manifest.py` jalan tanpa error.
- Skema atestasi tervalidasi untuk seluruh berkas di `storage/attestations/`.
- Bukti eksekusi disertakan dalam laporan.
