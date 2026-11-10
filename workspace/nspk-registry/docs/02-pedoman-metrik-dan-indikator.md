# Pedoman Metrik & Indikator Kuantitatif NSPK (Lapisan L3)

Dokumen ini mendefinisikan formula matematis, batasan operasional, dan metodologi interpretasi indeks yang dihitung pada **Lapisan L3** Sistem Data NSPK.

---

## 1. Prinsip Perhitungan Indikator

1. **Penyebut Tertarget (*Targeted Denominator*)**: Perhitungan indeks tidak mencampuradukkan pasal administratif umum (ketentuan umum, pidana, penutup). Penyebut hanya menghitung **klausul yang secara langsung menyentuh substansi urusan konkuren**.
2. **Keterbukaan Derajat Validasi**: Setiap angka indikator **wajib** mencantumkan persentase klausul yang telah divalidasi oleh manusia (`DIVALIDASI_G2` / `DITETAPKAN`) vs draf mesin (`DRAF_MESIN` / `LOLOS_G1`).
3. **Bahasa Netral**: Angka disajikan sebagai spektrum persentase dan derajat keselarasan, bukan dakwaan kesalahan K/L.

---

## 2. Definisi Matematis Indikator Utama

### A. Indeks Penyelarasan (*Alignment Index - $AI$*)
Mengukur seberapa besar porsi regulasi teknis kementerian yang sejalan dan menguatkan kapasitas daerah sesuai Lampiran UU 23/2014:

$$AI = \frac{\sum \text{Edge } [SEJALAN]}{\sum \text{Total Edge Aktif pada Urusan Terkait}} \times 100\%$$

- **Interpretasi**:
  - $AI \ge 75\%$: Sektor memiliki harmoni regulasi tinggi dengan UU 23/2014 (misal: Standar Pelayanan Minimal Kesehatan & Pendidikan).
  - $AI < 50\%$: Sektor rawan gesekan regulasi dan memerlukan koordinasi harmonisasi antar-kementerian.

---

### B. Indeks Erosi Otonomi Daerah (*Autonomy Erosion Score - $AES$*)
Mengukur intensitas pergeseran atau penarikan kewenangan daerah oleh instrumen hukum sektoral atau undang-undang omnibus:

$$AES = \frac{\sum \text{Edge } [MENGGESER\_FORMAL] + \sum \text{Edge } [MENGGESER\_FUNGSIONAL]}{\sum \text{Total Edge Aktif pada Urusan Terkait}} \times 100\%$$

- **Pembedaan Komponen**:
  - **Erosi Formal**: Penarikan izin dari Bupati/Gubernur langsung ke Menteri (contoh: Izin Pertambangan Batuan/Galian C pasca UU Minerba).
  - **Erosi Fungsional**: Pengalihan otoritas verifikasi teknis ke platform sistem informasi nasional terpusat tanpa ruang diskresi daerah (contoh: KKPR/GISTaru dan PBG/SIMBG).

---

### C. Rasio Beban Tanpa Dana (*Unfunded Mandate Ratio - $UMR$*)
Mengukur perbandingan antara klausul yang mewajibkan penyediaan layanan baru oleh daerah terhadap ketiadaan kepastian sumber dana dari pusat:

$$UMR = \frac{\sum \text{Edge } [MEMBEBANI]}{\sum \text{Total Edge Aktif pada Urusan Terkait}} \times 100\%$$

- **Sifat Keseimbangan Tri-Fold**:
  $$\text{AI} + \text{AES} + \text{UMR} = 100\% \text{ dari total relasi terevaluasi}$$
  - $AI$: Porsi klausul harmonis / sejalan.
  - $AES$: Porsi klausul penarikan/pergeseran kewenangan.
  - $UMR$: Porsi klausul beban mandatori APBD (SPM & teknis).
- **Kegunaan Kebijakan**:
  - Menjadi dasar telaah bagi Ditjen Bina Keuangan Daerah dan Ditjen Bina Bangda dalam perumusan pagu indikatif Dana Alokasi Khusus (DAK) atau Dana Alokasi Umum (DAU) *earmarked*.

---

### D. Rasio Kekosongan Hukum (*Regulatory Vacuum Ratio - $RVR$*)
Mengukur persentase sub-urusan konkuren di Lampiran UU 23/2014 yang belum memiliki regulasi NSPK operasional aktif selama lebih dari batas toleransi ($N = 730$ hari / 2 tahun sejak UU diundangkan):

$$RVR = \frac{\text{Jumlah Sub-Urusan Konkuren Tanpa NSPK Aktif}}{\text{Total Sub-Urusan pada Bidang Tersebut}} \times 100\%$$

- **Kriteria Status Node Sub-Urusan**:
  - `TERCAKUP`: Memiliki minimal satu PP/Permen aktif yang memenuhi kriteria NSPK.
  - `KOSONG`: Belum ada instrumen hukum aktif yang mengatur standar operasional.
  - `USANG`: Regulasi yang ada masih mengacu pada UU 32/2004 atau telah dinyatakan tidak sesuai dengan perkembangan regulasi nasional terkini.

---

## 3. Implementasi SQL View di Database

Seluruh indikator di atas dihitung secara *real-time* melalui View PostgreSQL:
```sql
SELECT 
    bidang_kode,
    nama_bidang,
    total_regulasi_terdaftar,
    total_edges_tervalidasi,
    alignment_index_pct,
    autonomy_erosion_score_pct,
    unfunded_mandate_ratio_pct,
    count_beban_apbd
FROM vw_nspk_indikator_urusan;
```
    count_beban_apbd
FROM vw_nspk_indikator_urusan;
```
Tampilan ini dapat difilter berdasarkan `nomor_rilis_dataset` untuk memastikan kajian komparatif lintas periode waktu tetap konsisten.

