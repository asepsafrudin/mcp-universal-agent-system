# Arsitektur 5 Lapisan (L0–L4): Sistem Data NSPK Berporos UU 23/2014

Modul **`nspk-registry`** dibangun berdasarkan prinsip **Hub-and-Spoke Governance Data Model**, di mana **UU Nomor 23 Tahun 2014 tentang Pemerintahan Daerah** berfungsi sebagai **jangkar sentral (*Central Anchor*)** untuk mengkaji dan mengukur derajat keselarasan, gesekan, atau kekosongan seluruh regulasi sektoral di Indonesia.

---

## 1. Prinsip Pokok Tata Kelola Data

1. **Jangkar Pembagian Urusan, Bukan Vonis**: Hasil sistem adalah *evidence pack* (paket bukti telaah) untuk bahan advokasi dan harmonisasi Kemendagri, bukan klaim sepihak.
2. **Pemisahan Tingkat Otoritas**: Fakta mentah (L1) dipisahkan secara tegas dari relasi penilaian (L2) dan indikator terhitung (L3).
3. **Keterlacakan Total (*Full Traceability*)**: Setiap angka indikator dapat ditelusuri (*drill-down*) hingga ke nomor pasal, ayat, dan tautan berkas PDF resmi ber-hash SHA-256.
4. **Temporalitas Data**: Data berlaku per tanggal pengundangan dan per versi perubahan (`valid_from` / `valid_to`).
5. **Dua Gerbang Validasi (Two-Gate System)**:
   - **Gerbang G1 (Algoritmik)**: Pemerintahan deterministik, integrasi parser Lightpanda, dan skor keyakinan NLP.
   - **Gerbang G2 (Human-in-the-Loop)**: Verifikasi analis hukum Kemendagri dengan prinsip pemisahan tugas (*four-eyes principle*).
6. **Rilis Bertanggal (*Release-Bound*)**: Kajian dan rekomendasi pimpinan selalu mengutip nomor rilis dataset resmi (misal: `RELEASE-2026.11-V1`).

---

## 2. Struktur Lima Lapisan Data

```mermaid
graph TD
    subgraph L0 ["L0. Master Data Jangkar (Anchor)"]
        L0_Bidang[static.uu23_lampiran_bidang<br/>32 Bidang Urusan A s.d. FF]
        L0_Kewenangan[uu23_lampiran_kewenangan<br/>Kewenangan Pusat, Prov, Kab-Kota]
    end

    subgraph L1 ["L1. Registri Regulasi & Klausul (Fakta)"]
        L1_Master[nspk_regulasi_master<br/>Metadata, Status Berlaku, SHA-256]
        L1_Klausul[nspk_klausul_pasal<br/>Unit Atomik Pasal, Ayat, Butir]
        L1_Tabel[nspk_lampiran_tabel<br/>Matriks SPM & Standar Teknis JSONB]
    end

    subgraph L2 ["L2. Relasi, Beban & Penilaian (Edges)"]
        L2_Edges[nspk_edge_relasi<br/>Tipe: SEJALAN, MENGGESER, MEMBEBANI, MENGAMANATKAN<br/>Status: DRAF_MESIN, LOLOS_G1, DIVALIDASI_G2, DITETAPKAN]
    end

    subgraph L3 ["L3. Indikator Kuantitatif Terukur (Derived Views)"]
        L3_Indikator[vw_nspk_indikator_urusan<br/>Alignment Index AI, Autonomy Erosion AES]
        L3_Kuadran[vw_nspk_kuadran_derived<br/>Status K-1 Aligned s.d. K-4 Orthogonal]
    end

    subgraph L4 ["L4. Output & Evidence Pack (Consumers)"]
        L4_Brief[Executive Brief Satu Halaman]
        L4_API[REST API /api/uu23/nspk-inventory]
        L4_Eval[workspace/evaluasi-uu23-2014 Enricher]
    end

    L0 --> L2
    L1 --> L2
    L2 --> L3
    L3 --> L4
```

---

## 3. Rincian Teknis per Lapisan

### Lapisan L0: Master Data Jangkar Kanonik
- **Sumber Otoritatif**: Salinan resmi Lampiran UU 23/2014 (32 Urusan Pemerintahan Konkuren).
- **Tabel Basis Data**: `static.uu23_lampiran_bidang` dan `uu23_lampiran_kewenangan`.
- **Karakteristik**: Read-only, dikunci manual, berversi kanonik (`A` s.d. `FF`).

### Lapisan L1: Registri Regulasi & Klausul Atomik
- **Sumber Otoritatif**: JDIH BPK RI (`peraturan.bpk.go.id`) dan Peraturan.go.id via **Lightpanda Engine**.
- **Tabel Basis Data**: 
  - `nspk_regulasi_master`: Menyimpan identitas regulasi, tanggal pengundangan, status keberlakuan hukum, dan direct download link PDF.
  - `nspk_klausul_pasal`: Menyimpan seluruh klausul pasal demi pasal yang diekstrak secara otomatis oleh PyMuPDF digital parser.
  - `nspk_lampiran_tabel`: Menyimpan tabel-tabel matriks indikator SPM dalam format JSONB.

### Lapisan L2: Relasi & Penilaian (Graph Edges)
- **Tabel Basis Data**: `nspk_edge_relasi`.
- **Tipe Relasi (Edge Types)**:
  - `SEJALAN`: Melaksanakan dan menghormati pembagian urusan Lampiran UU 23.
  - `MENGGESER_FORMAL`: Regulasi sektoral secara eksplisit mencabut/menarik kewenangan daerah ke kementerian pusat.
  - `MENGGESER_FUNGSIONAL`: Izin di atas kertas tetap di daerah, namun alur proses, formula, dan akun sistem 100% dipusatkan (contoh: OSS/SIMBG).
  - `MEMBEBANI`: Menimbulkan kewajiban baru bagi daerah (Subtipe: `FINANSIAL_APBD`, `KELEMBAGAAN_UPTD`, `KINERJA_SPM`, `SANKSI_ADMINISTRATIF`).
  - `MENGAMANATKAN`: Mandat pembentukan aturan turunan (PP/Permen).

### Lapisan L3: Indikator & Metrik Terukur
- **Karakteristik**: Tidak diinput manual, melainkan dihitung (*computed*) melalui view SQL deterministik (`vw_nspk_indikator_urusan` dan `vw_nspk_kuadran_derived`).
- **Kuadran Diturunkan (*Derived*)**: Kuadran K-1 hingga K-4 tidak disimpan sebagai kolom statis, melainkan dihasilkan secara cerdas dari ada/tidaknya edge `MENGGESER` atau `SEJALAN`.

### Lapisan L4: Paket Bukti (*Evidence Pack*) & Integrasi Eksternal
- **Konsumen Data**:
  - `workspace/evaluasi-uu23-2014`: Pengaya analisis sarmak daerah dan telaah redline UU 23.
  - `workspace/korespondensi-server`: API publik untuk dashboard frontend `NspkPage.tsx`.
  - Pimpinan Kemendagri: Executive Brief 1-halaman terstandarisasi.

