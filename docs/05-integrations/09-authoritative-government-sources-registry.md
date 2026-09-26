# 09-authoritative-government-sources-registry — Standarisasi Sumber Data Resmi Pemerintah (G2G & G2C)

**Last Updated:** 2026-09-02  
**Status:** ACTIVE  
**Audience:** AI Agents, Legal Agent Suite, Orchestrators, Data Engineers  

---

## 🎯 Tujuan & Prinsip Dasar

Untuk memastikan seluruh penalaran yuridis, evaluasi doktrin 6-dimensi, perancangan kebijakan, dan audit kepatuhan (*Policy-as-Code*) berlandaskan pada **kebenaran tunggal dan otoritatif (*Authoritative Single Source of Truth*)**, seluruh AI Agent dalam ekosistem MCP Universal Agent System **WAJIB** merujuk pada 5 klaster situs resmi pemerintah Indonesia berikut.

---

## 🏛️ 5 Klaster Sumber Data Resmi Pemerintah

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│              5 KLASTER SUMBER DATA RESMI PEMERINTAH (AUTHORITATIVE BENCHMARK)           │
└────────────────────────────────────────────┬────────────────────────────────────────────┘
                                             │
      ┌──────────────────┬───────────────────┼───────────────────┬──────────────────┐
      ▼                  ▼                   ▼                   ▼                  ▼
┌───────────────┐  ┌───────────────┐   ┌───────────────┐   ┌───────────────┐  ┌───────────────┐
│ 1. PERADILAN  │  │ 2. REGULASI   │   │ 3. AUDIT &    │   │ 4. PELAYANAN  │  │ 5. DATA       │
│ & JUDICIAL    │  │ & HARMONISASI │   │    PENGAWASAN │   │    & ASN      │  │    EMPIRIS    │
│ • MKRI        │  │ • Kemenkum/   │   │ • BPK RI      │   │ • Ombudsman RI│  │ • BPS RI      │
│ • MA RI (HUM) │  │   BPHN/JDIHN  │   │ • BPKP        │   │ • KemenPANRB/ │  │ • BIG (Peta/  │
│               │  │ • JDIH BPK    │   │ • KPK (JAGA)  │   │   BKN         │  │   Batas Wil)  │
│               │  │ • Kemendagri  │   │               │   │ • Bappenas RIA│  │ • Satu Data   │
└───────────────┘  └───────────────┘   └───────────────┘   └───────────────┘  └───────────────┘
```

---

### ⚖️ Klaster 1: Pengujian Hukum & Yurisprudensi Yudisial (*Judicial Review*)

| Lembaga | Domain Resmi | Ruang Lingkup Data | Pemanfaatan Utama oleh AI Agent |
|---|---|---|---|
| **Mahkamah Konstitusi RI** | [`mkri.id`](https://www.mkri.id) | Putusan Uji Materiil UU (PUU), Sengketa Kewenangan Lembaga Negara | Mengawal *Pass 2 (Uji Konstitusionalitas / Precedent Memory)* dan mendeteksi norma UU induk yang dibatalkan/dimaknai bersyarat. |
| **Mahkamah Agung RI** | [`putusan3.mahkamahagung.go.id`](https://putusan3.mahkamahagung.go.id) | Putusan Hak Uji Materiil (HUM) Perda/Perbup/Permen terhadap UU, sengketa TUN | Memeriksa apakah norma Perda serupa pernah dibatalkan MA karena melampaui wewenang (*ultra vires*). |

---

### 📜 Klaster 2: Pengesahan, Harmonisasi & Repositori Regulasi (*Statutory Corpus*)

| Lembaga | Domain Resmi | Ruang Lingkup Data | Pemanfaatan Utama oleh AI Agent |
|---|---|---|---|
| **Kementerian Hukum RI & BPHN** | [`kemenkum.go.id`](https://kemenkum.go.id)<br>[`bphn.go.id`](https://bphn.go.id)<br>[`peraturan.go.id`](https://peraturan.go.id) | Pedoman 6 Dimensi BPHN, Kepmen Harmonisasi Raperda (M.HH-01/2023), JDIHN | Standar baku analisis doktrin 6-dimensi dan validasi formil penyusunan draf regulasi. |
| **JDIH BPK RI** | [`peraturan.bpk.go.id`](https://peraturan.bpk.go.id) | Peraturan Daerah (Perda/Perbup/Perwali) se-Indonesia beserta riwayat status | Pelacakan *lifecycle* regulasi (*Mengubah, Dicabut oleh, Diubah oleh*) dan RAG *Statutory Cross-Referencing*. |
| **Kemendagri & Kemenkeu** | [`jdih.kemendagri.go.id`](https://jdih.kemendagri.go.id)<br>[`jdih.kemenkeu.go.id`](https://jdih.kemenkeu.go.id) | Permendagri APBD/Kelembagaan, PMK Transfer ke Daerah (TKD), Dana Desa | Verifikasi keselarasan kebijakan otonomi daerah, alokasi dana transfer, dan Standar Biaya Masukan (SBM). |

---

### 🔍 Klaster 3: Pengawasan Keuangan & Anti-Korupsi (*Financial & Integrity Audit*)

| Lembaga | Domain Resmi | Ruang Lingkup Data | Pemanfaatan Utama oleh AI Agent |
|---|---|---|---|
| **Badan Pemeriksa Keuangan (BPK)** | [`bpk.go.id`](https://www.bpk.go.id) | Ikhtisar Hasil Pemeriksaan Semester (IHPS), LHP LKPD | Pendeteksian dini celah regulasi yang berpotensi memicu temuan kerugian daerah berulang. |
| **KPK RI (JAGA.ID)** | [`jaga.id`](https://jaga.id) | Indeks Monitoring Center for Prevention (MCP KPK) 8 Area Intervensi | Pengecekan tata kelola pencegahan korupsi pada perizinan, pengadaan barang/jasa, dan dana desa. |
| **BPKP** | [`bpkp.go.id`](https://www.bpkp.go.id) | Pedoman SPIP, Evaluasi SPM, Tata Kelola BUMD | Penilaian kesiapan kelembagaan, manajemen risiko, dan efektivitas belanja daerah. |

---

### 👥 Klaster 4: Pelayanan Publik & Manajemen ASN

| Lembaga | Domain Resmi | Ruang Lingkup Data | Pemanfaatan Utama oleh AI Agent |
|---|---|---|---|
| **Ombudsman RI** | [`ombudsman.go.id`](https://ombudsman.go.id) | Laporan Hasil Pemeriksaan (LHP) Maladministrasi, Kepatuhan Standar Layanan | Pengujian Dimensi Sosiologis dan pencegahan maladministrasi keterlambatan penerbitan Perbup. |
| **KemenPANRB & BKN** | [`menpan.go.id`](https://www.menpan.go.id)<br>[`bkn.go.id`](https://www.bkn.go.id) | Kebijakan Penataan ASN/PPPK, Evaluasi Kelembagaan | Penyelarasan draf regulasi kepegawaian daerah dan kepatuhan larangan pengangkatan honorer baru. |
| **Bappenas RI** | [`bappenas.go.id`](https://www.bappenas.go.id) | Pedoman Regulatory Impact Assessment (RIA) Inpres 7/2017 | Evaluasi Dimensi 6 (Cost-Benefit Analysis) untuk regulasi berdampak luas. |

---

### 📊 Klaster 5: Data Statistik & Geospasial Empiris

| Lembaga | Domain Resmi | Ruang Lingkup Data | Pemanfaatan Utama oleh AI Agent |
|---|---|---|---|
| **BPS RI & Satu Data Indonesia** | [`bps.go.id`](https://www.bps.go.id)<br>[`data.go.id`](https://data.go.id) | Indeks Kesulitan Geografis (IKG), Angka Kemiskinan, PDRB, Kependudukan | Input parameter faktual pada *Policy-as-Code* (rumus ADDM/ADDP dan bagi hasil pajak). |
| **Badan Informasi Geospasial (BIG)** | [`tanahair.indonesia.go.id`](https://tanahair.indonesia.go.id) | Peta Batas Wilayah Administrasi Desa/Kabupaten, RTRW/RDTR Geospasial | Verifikasi batas wilayah yurisdiksi dan pencegahan konflik tata ruang daerah. |

---

## ⚙️ Integrasi Teknis pada Ekosistem MCP

Konfigurasi mesin terdaftar secara terpusat pada file:  
📄 [`config/government-source-registry.json`](file:///home/aseps/MCP/config/government-source-registry.json)

Setiap modul *research / web scraper / RAG ingestor* wajib memfilter kueri pencarian hukum dengan membatasi domain ke daftar putih (*whitelist*) klaster resmi di atas guna mencegah pencemaran data dari blog non-resmi atau opini sekunder.
