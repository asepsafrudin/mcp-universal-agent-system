# Rencana Remediasi PII — Namespace `organisasi_bangda` (pgvector)

- Tanggal analisis: 29 Desember 2026
- Status: **DRY-RUN READ-ONLY — belum ada perubahan data**
- Alat: `remediate_organisasi_bangda_dryrun.py` (SELECT saja) -> `remediasi_organisasi_bangda_plan.json`
- Tabel: `mcp_knowledge.public.knowledge_documents`; namespace: `organisasi_bangda`

## 1. Snapshot temuan (dari dry-run)

| Metrik | Nilai |
|---|---:|
| Total baris namespace `organisasi_bangda` | **368** |
| Baris dengan id prefix `tim_kerja_2026_` | 368 |
| Metadata berisi kunci `nip` | **368** |
| Metadata berisi kunci `nama_pegawai` | **368** |
| Konten mengandung NIP 18 digit (regex) | **361** (7 tidak) |
| NIP unik di metadata | 367 (1 duplikat -> perlu koreksi data, bukan sekadar PII) |
| Konten mengandung telepon/email nyata | **0** (54 hit awal = false positive potongan NIP) |
| Dimensi embedding | 768 |
| Konten NULL | 0 |
| Ollama + `nomic-embed-text` | aktif |
| `PII_HASH_PEPPER` di env | **belum diset** (prasyarat opsi A) |

**Risiko:** NIP (18 digit) dan nama pegawai ada di `content` dan `metadata` 368 chunk, dan id `tim_kerja_2026_<nip>` juga memuat NIP. Ini data personal ASN; sebaiknya diremediasi (minimisasi data).

## 2. Opsi

### Opsi A — Redaksi + re-embed (DISARANKAN)
- Ganti id berbasis NIP menjadi `tjar_2026_<sha256(nip + PII_HASH_PEPPER)[:16]>`.
- Buang kunci `nama_pegawai` dan `nip` dari metadata; tulis ulang content tanpa nama/NIP (placeholder).
- Pertahankan: unit_kerja, sub_unit, tim_kerja, peran, pangkat_golongan, jabatan, status_asn, sk_nomor, sk_tanggal, source_file.
- Re-embed 368 content dengan `nomic-embed-text` (768-dim).
- Kelebihan: PII hilang, kegunaan RAG tetap. Kekurangan: perlu re-embed 368 baris + pepper + backup.

### Opsi B — Hapus seluruh 368 chunk namespace
- Bila data master sudah tersedia di tabel relasional `master_tim_kerja_bangda_2026`.
- Kelebihan: paling bersih/cepat. Kekurangan: RAG kehilangan konteks tim kerja (tidak reversibel tanpa backup).

### Opsi C — ACL/namespace terbatas saja (TIDAK disarankan)
- Pindah namespace / RLS tanpa redaksi -> PII tetap tersimpan di DB.

## 3. Rencana eksekusi Opsi A (setelah persetujuan)
1. **Backup** 368 baris (id, namespace, content, metadata, embedding) ke `storage/backups/remediasi-organisasi_bangda-<ts>.jsonl` (chmod 600) + dump; catat checksum.
2. Set `PII_HASH_PEPPER` di env (jangan hardcode); verifikasi Ollama `nomic-embed-text` aktif.
3. Mulai transaksi: hitung checksum sebelum; lakukan UPDATE id/content/metadata per baris; re-embed content baru; periodik verifikasi.
4. Verifikasi: count = 368; metadata tidak memuat `nama_pegawai` & `nip`; regex NIP/telepon/email = 0; `knowledge_search` sanity test pada namespace `organisasi_bangda`.
5. COMMIT. Rollback: restore dari backup JSONL bila ada kegagalan.

## 4. Prasyarat & gate
- Wajib **persetujuan eksplisit pengguna** sebelum UPDATE/DELETE (invariant DB destruktif dua langkah: dry-run -> tampilkan dampak -> konfirmasi).
- Backup wajib selesai dan terverifikasi sebelum perubahan.
- Jangan jalankan remediasi bersamaan dengan penulisan ingest paket telaah (`tbs_20261229_`).

## 5. Keputusan yang diperlukan
1. Pilih opsi: **A** (rekomendasi), **B**, atau **C**.
2. Setujui penentuan nilai `PII_HASH_PEPPER` (di env) untuk skema id hash.
3. Setujui lokasi/nama berkas backup.
4. Konfirmasi eksekusi (baru setelah 1-3 beres).

## 6. Catatan tambahan
- Dry-run tidak mengubah data apa pun; skrip hanya melakukan SELECT (koneksi read-only).
- Temuan nomor SK master data: seluruh 381 baris `master_tim_kerja_bangda_2026` memakai `800.1.3.1/2026/Bangda`, berbeda dari `800.1.3.1/2737/Bangda` di master struktur PUU -> perlu koreksi terpisah.
