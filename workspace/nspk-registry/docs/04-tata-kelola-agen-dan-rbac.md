# Tata Kelola Keagenan AI & RBAC (Role-Based Access Control)

Dokumen ini mendefinisikan batas kewenangan, prinsip rancangan, dan tata kelola operasional bagi **Agen AI** yang beroperasi di dalam ekosistem **`nspk-registry`**.

---

## 1. Prinsip Utama Keterlibatan Agen

> [!IMPORTANT]
> **Prinsip Dasar: "Agen adalah Pekerja Berwenang Terbatas, Bukan Pengambil Keputusan"**  
> Alur status hukum `draf_mesin ➔ lolos_g1 ➔ divalidasi_g2 ➔ ditetapkan` dikendalikan secara mutlak oleh **kode (*state machine*)**, bukan oleh LLM.

1. **Agen adalah Subjek RBAC**: Agen memiliki identitas unik (`user_id: model/versi_prompt`) dan hak akses terbatas. Agen **hanya diizinkan** menulis status `DRAF_MESIN` atau `LOLOS_G1`. Status `DIVALIDASI_G2` dan `DITETAPKAN` terkunci secara mutlak hanya untuk verifikator manusia.
2. **Satu Gerbang Tulis Tunggal (*Single Write-Gate*)**: Seluruh agen dilarang melakukan mutasi database langsung (`INSERT`/`UPDATE` DML mentah). Semua penulisan wajib melalui `NspkWriteGate` (`nspk_core/gatekeeper/write_gate.py`) yang menegakkan validasi RBAC dan audit trail.
3. **Kode Dulu, LLM Belakangan**: Parsing teks, pencocokan ID kanonik, penentuan masa berlaku, dan kalkulasi rumus indeks L3 (AI, AES, RVR) 100% dikerjakan oleh kode deterministik. LLM hanya digunakan untuk penalaran bahasa kontekstual (klasifikasi tipe relasi dan perumusan telaah).
4. **Verifikasi Kutipan Anti-Halusinasi (*Exact Citation Matching*)**: Setiap kutipan pasal yang diajukan agen diverifikasi secara deterministik terhadap teks sumber di L1 (`nspk_klausul_pasal`). Jika tidak cocok secara karakter, penulisan otomatis **ditolak oleh gerbang**.
5. **Hak untuk Abstain**: Agen diizinkan mengembalikan status `TIDAK_YAKIN`, yang secara otomatis memicu eskalasi ke antrean peninjauan manusia, bukan memaksakan tebakan label.
6. **Isolasi Teks Regulasi (*Prompt Injection Guardrail*)**: Teks regulasi luar diperlakukan murni sebagai data pasif, bukan instruksi prompt yang dapat mengubah perilaku agen.

---

## 2. Matriks Peran Agen & RBAC

| Peran Agen | Lapisan | Tugas Operasional | Batas Kewenangan Tulis (RBAC) |
|---|---|---|---|
| **Pemantau Regulasi** | L1 | Memindai berkala pembaruan di JDIH BPK via Lightpanda; mendeteksi regulasi dicabut/mengubah. | Hanya menulis metadata L1 & menandai klausul terdampak menjadi `PERLU_TINJAU`. |
| **Pengurai & Segmentasi** | L1 | Mengunduh PDF resmi dan membedah pasal/ayat/butir (PyMuPDF parser). | Menulis ke `nspk_regulasi_master`, `nspk_klausul_pasal`, `nspk_lampiran_tabel`. |
| **Penaut Lampiran (Linker)** | L2 | Mengusulkan mapping antara nomor pasal dengan kode butir Lampiran L0 (misal: `C.01.02.KAB`). | Maksimal status `DRAF_MESIN`. Wajib menyertakan skor keyakinan. |
| **Pengklasifikasi (Dual-Annotator)**| L2/G1 | Menganalisis tipe relasi (`SEJALAN`, `MENGGESER`, `MEMBEBANI`). Menggunakan dua prompt/model independen. | Maksimal status `LOLOS_G1` jika kedua model sepakat. |
| **Pemeriksa (Deterministic Auditor)**| G1 | Memeriksa integritas formal: teks kutipan ada di L1, ID kanonik sah, tanggal berlaku sinkron. | Murni kode logika; berhak membatalkan draf agen. |
| **Penyusun Evidence Pack** | L4 | Menghasilkan ringkasan telaah eksekutif dari klausul yang **sudah berstatus `DIVALIDASI_G2` atau `DITETAPKAN`**. | Read-only; tidak dapat mengubah data L1/L2. |
| **Agen Penanya (Front-Office Bot)**| L4 | Menjawab pertanyaan pegawai daerah/Kemendagri berbasis basis data rilis bertanggal. | Read-only; dilarang mengutip data yang masih berstatus `DRAF_MESIN`. |

---

## 3. Matriks Transisi Mesin Status (State Transition Table)

```mermaid
stateDiagram-v2
    [*] --> DRAF_MESIN: Agen (Penaut L2)
    DRAF_MESIN --> LOLOS_G1: Pemeriksa G1 (Kutipan Cocok & Skor >= 0.80)
    DRAF_MESIN --> PERLU_TINJAU: Gerbang G1 (Ketidaksepakatan / Dampak Tinggi)
    LOLOS_G1 --> PERLU_TINJAU: Analis Daerah (Memberi Catatan / Flagging)
    LOLOS_G1 --> DIVALIDASI_G2: Analis Kemendagri (Verifikasi Substansi)
    PERLU_TINJAU --> DIVALIDASI_G2: Analis Kemendagri (Verifikasi Substansi)
    PERLU_TINJAU --> DITOLAK: Analis Kemendagri
    DIVALIDASI_G2 --> DITETAPKAN: Approver Pimpinan (Rilis Dataset Resmi)
    DIVALIDASI_G2 --> DITOLAK: Approver Pimpinan
```

- **Peran `AGENT`**: Hanya berhak memicu transisi `[*] ➔ DRAF_MESIN` dan `DRAF_MESIN ➔ LOLOS_G1 / PERLU_TINJAU`.
- **Peran `ANALIS_DAERAH`**: Hanya berhak memicu `➔ PERLU_TINJAU` (jalur keberatan / *flagging*).
- **Peran `ANALIS_KEMENDAGRI`**: Berhak memicu `➔ DIVALIDASI_G2` atau `➔ DITOLAK`.
- **Peran `APPROVER_PIMPINAN`**: Satu-satunya yang berhak memicu `➔ DITETAPKAN` untuk masuk ke nomor rilis dataset resmi.

---

## 4. Jawaban atas Batas Desain: Back-Office vs Front-Office

Pertanyaan mendasar: *Apakah agen hanya bekerja di belakang layar (Back-Office) atau berhadapan langsung dengan pengguna luar (Front-Office)?*

### Rekomendasi Bertahap (*Staged Deployment Strategy*):
1. **Fase Pilot & Stabilisasi (Back-Office Only)**:
   - Agen murni bekerja di belakang layar sebagai pekerja pemroses data (harvester, parser, segmenter, draf relasi L2).
   - Seluruh keluaran harus melalui tinjauan manusia (G2). Hal ini mencegah risiko disinformasi hukum atau halusinasi pada masa awal pembentukan korpus.
2. **Fase Pasca-Rilis (Controlled Front-Office Q&A)**:
   - Agen penanya (*Inquiry Agent*) baru dibuka setelah terdapat minimal satu dataset resmi yang **berstatus `DITETAPKAN`**.
   - **Guardrail Keras**: Agen penanya hanya boleh mencari dan menjawab dari naskah berstatus `DITETAPKAN`, dengan pembatasan *temperature = 0.0*, kewajiban menyertakan kutipan nomor pasal, dan pencatatan riwayat percakapan (*audit trail*) untuk mendeteksi anomali.

