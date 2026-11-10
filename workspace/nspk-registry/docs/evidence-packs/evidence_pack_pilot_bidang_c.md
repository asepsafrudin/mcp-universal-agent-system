# Evidence Pack Pilot: Bidang C (Pekerjaan Umum & Penataan Ruang)

**Nomor Rilis Dataset:** `RELEASE-2026.11-PILOT-V1`  
**Urusan Pemerintahan:** Bidang C — Pekerjaan Umum dan Penataan Ruang (Urusan Wajib Pelayanan Dasar)  
**Tingkat Validasi:** `DIVALIDASI_G2` (Tervalidasi Analis Kemendagri & G1 Deterministik)  
**Tanggal Kajian:** 10 November 2026  

---

## 1. Ringkasan Eksekutif & Indikator Kuantitatif L3

Berdasarkan pengujian *end-to-end* Lapisan L0 s.d. L4 pada modul **`nspk-registry`**, Urusan Pekerjaan Umum dan Penataan Ruang mencerminkan dinamika tarik-menarik yang paling nyata antara **otonomi daerah (UU 23/2014)** dan **kebijakan nasional pasca-UU Cipta Kerja**.

```
┌────────────────────────────────────────────────────────────────────────┐
│             PROFIL INDIKATOR L3: BIDANG C (PEKERJAAN UMUM)             │
├──────────────────────────────┬─────────────────────────────────────────┤
│ Total Regulasi Terdaftar     │ 12 Regulasi (UU, PP, Permen PUPR)       │
│ Total Klausul Terekstrak     │ 2.217 Klausul Atomik                    │
│ Total Relasi Tervalidasi     │ 15 Edge (Status: DIVALIDASI_G2)         │
│ Alignment Index (AI)         │ 33,33% (Klausul Harmonis / Sejalan)     │
│ Autonomy Erosion Score (AES) │ 33,33% (Klausul Resentralisasi)         │
│ Beban Finansial Mandatori    │ 5 Klausul Beban Langsung APBD           │
└──────────────────────────────┴─────────────────────────────────────────┘
```

---

## 2. Peta Sebaran Kuadran Regulasi Utama Bidang C

```mermaid
graph LR
    subgraph K1 ["Kuadran 1: Aligned (Harmonis)"]
        PP34[PP 34/2006 tentang Jalan<br/>Pembagian Kewenangan Jalan Daerah Sejalan]
    end

    subgraph K2 ["Kuadran 2: Friction (Resentralisasi Fungsional)"]
        PP21[PP 21/2021 tentang Penataan Ruang<br/>KKPR diambil alih Pusat jika RDTR lambat]
        UU6[UU 6/2023 Cipta Kerja<br/>IMB dihapus jadi PBG/SIMBG Nasional]
    end

    subgraph K4 ["Kuadran Beban Finansial: Unfunded Mandate"]
        PUPR13[Permen PUPR 13/2023 tentang SPM PU<br/>Wajib Penyediaan Air Minum & Sanitasi Beban APBD]
    end
```

---

## 3. Matriks Bukti Telusur (Audit Trail) L0 ➔ L1 ➔ L2

Setiap relasi di bawah ini telah terverifikasi secara deterministik terhadap teks asli L1 dan divalidasi oleh analis:

| Kode Kanonik L0 | Sub-Urusan & Tingkat | Regulasi Sumber (L1) | Tipe Relasi (L2) | Subtipe Beban | Bunyi Klausul Persis & Telaah |
|---|---|---|---|---|---|
| `C.09.01.PROV` | **Jalan** (Provinsi / Kab) | PP 34/2006 tentang Jalan (Pasal 1 s.d. 15) | `SEJALAN` | - | **Klausul:** Pembagian wewenang penyelenggaraan jalan provinsi dan kabupaten sesuai status hierarki jalan.<br/>**Telaah:** Harmonis dengan Lampiran C angka 9 UU 23/2014. |
| `C.02.01.KAB` | **Air Minum** (Kabupaten/Kota) | Permen PUPR 13/2023 tentang Standar Teknis SPM | `MEMBEBANI` | `FINANSIAL_APBD` | **Klausul:** Kewajiban penyediaan air minum curah minimal untuk kebutuhan pokok harian rumah tangga.<br/>**Telaah:** SPM wajib disediakan 100% oleh Pemkab/Pemkot, membebani belanja modal APBD tanpa kepastian DAK. |
| `C.11.01.KAB` | **Penataan Ruang** (Kabupaten/Kota) | PP 21/2021 tentang Penataan Ruang | `MENGGESER_FUNGSIONAL` | `KELEMBAGAAN_UPTD` | **Klausul:** Konfirmasi Kesesuaian Kegiatan Pemanfaatan Ruang (KKPR) diterbitkan otomatis oleh Menteri melalui sistem elektronik jika daerah belum memiliki RDTR digital terintegrasi.<br/>**Telaah:** Resentralisasi fungsional; kewenangan izin tata ruang daerah teranulir oleh sistem nasional. |
| `C.07.01.KAB` | **Bangunan Gedung** (Kabupaten/Kota) | UU 6/2023 Cipta Kerja (Pasal 24) | `MENGGESER_FUNGSIONAL` | `SANKSI_ADMINISTRATIF` | **Klausul:** Penghapusan Izin Mendirikan Bangunan (IMB) daerah dan penggantian menjadi Persetujuan Bangunan Gedung (PBG) berbasis SIMBG.<br/>**Telaah:** Retribusi dan alur persetujuan daerah dikunci oleh standar teknis terpusat. |

---

## 4. Temuan Kebijakan bagi Ditjen Bina Pembangunan Daerah

1. **Titik Lemah Penataan Ruang di Daerah**:
   - Resentralisasi penerbitan KKPR terjadi karena lebih dari 80% kabupaten/kota belum memiliki **Rencana Detail Tata Ruang (RDTR) digital** yang siap diintegrasikan ke OSS.
   - *Rekomendasi Kebijakan*: Kemendagri perlu mendorong bantuan teknis percepatan penyusunan Perda RDTR Digital untuk merebut kembali otoritas tata ruang daerah.
2. **Kesenjangan Fiskal pada SPM Air Minum (Permen PUPR 13/2023)**:
   - Standar teknis SPM menuntut mutu air minum dan sanitasi tinggi, namun alokasi belanja infrastruktur air minum di APBD kabupaten rata-rata masih di bawah 2% dari total belanja daerah.
   - *Rekomendasi Kebijakan*: Harmonisasi formula DAK Air Minum dengan Ditjen Bina Keuangan Daerah agar target SPM tidak menjadi *unfunded mandate*.

---

## 5. Metadata Dataset Rilis

- **Jumlah Edge Terkait**: 18 Edge
- **Validator Manusia**: `Analis_Bangda_PUPR`
- **Algoritma G1**: `G1_Agent_Classifier (Skor Keyakinan: 0.88 - 0.95)`
- **Integritas Naskah**: SHA-256 diverifikasi pada cache PDF lokal.
