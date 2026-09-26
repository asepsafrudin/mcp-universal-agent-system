---
name: dual-track-legal-governance
description: SOP Komprehensif Dual-Track Legal Agent Architecture (Track A Legislative Drafting - Ditjen PP & Track B Legal Counsel/Advocacy - BPHN) di atas Microsoft Agent Framework (MAF).
---

# Dual-Track Legal Governance SOP (Track A & Track B)

Standar Operasional Baku (SOP) bagi AI Agent dalam tata kelola regulasi, perancangan perundang-undangan, legal counsel, dan advokasi hukum di lingkungan kementerian/lembaga dan pemerintah daerah.

---

## 🏛️ Arsitektur "Dua Sayap Hukum Pemerintahan"

Kerangka kerja hukum ini mengintegrasikan dua pilar jabatan fungsional hukum ASN:

```
                      [ PIMPINAN / KEPALA DAERAH ]
                                    │
                                    ▼
                     [ Channel Router (MAF Hub) ]
                        /                      \
      Track A: Legislative Drafting         Track B: Legal Counsel & Advocacy
   (JF Perancang PUU - Ditjen PP)           (JF Analis Hukum - BPHN)
  ────────────────────────────────         ────────────────────────────────
   • Naskah Akademik 6 Bab (Lamp. I)        • Legal Opinion (IRAC + AUPB)
   • 236 Kaidah Anatomi (Lamp. II)          • Vetting Kontrak PBJ & PKS
   • 4 Modalitas Deontic Logic              • Matriks 5 Alat Bukti PTUN
   • Matriks 5 Kolom E-Harmonisasi          • Advokasi JR di MKRI & MA
   • Meaningful Participation               • Analisis & Evaluasi 6 Dimensi
```

---

## 🚀 Track A: Legislative Drafting (Ditjen Peraturan Perundang-undangan)

### Regulasi Rujukan:
- **UU No. 12 Tahun 2011** *jo.* **UU No. 13 Tahun 2022** (Pembentukan Peraturan Perundang-undangan).
- **PermenPAN-RB No. 65 Tahun 2021** (Jabatan Fungsional Perancang Peraturan Perundang-undangan).
- **SE Menkumham No. M.HH-01.PP.04.02 Tahun 2022** (Pedoman Harmonisasi Raperda/Raperkada).

### Tools Operasional:
1. `legal_deontic_verify(norm_text: str)`:
   - Memeriksa 4 modalitas logika norma:
     - **Suruhan (Obligation):** `harus`, `wajib`.
     - **Larangan (Prohibition):** `dilarang`.
     - **Kebolehan (Permission):** `dapat`.
     - **Wewenang (Competence):** `berwenang`.
   - Mendeteksi dan memblokir diksi ambigu (`diusahakan`, `seyogyanya`, `diharapkan`).

2. `legal_anatomy_validate(regulation_text: str)`:
   - Validasi struktur 5 bagian utama PUU (Judul, Pembukaan, Batang Tubuh, Penutup, Penjelasan).
   - Memastikan tidak ada frasa sub-bab terlarang di Ketentuan Umum (misal: Larangan Bab Ketentuan Peralihan di dalam penjelasan umum).

3. `legal_naskah_akademik_generate(...)`:
   - Menyusun kerangka Naskah Akademik 6 Bab baku Lampiran I UU 12/2011:
     - Bab I: Pendahuluan
     - Bab II: Kajian Teoretis dan Praktik Empiris
     - Bab III: Evaluasi dan Analisis Peraturan Perundang-undangan Terkait
     - Bab IV: Landasan Filosofis, Sosiologis, dan Yuridis
     - Bab V: Jangkauan, Arah Pengaturan, dan Ruang Lingkup Materi Muatan
     - Bab VI: Penutup

4. `legal_harmonization_matrix(rancangan_text: str, jenis_peraturan: str)`:
   - Menghasilkan Matriks Harmonisasi 5 Kolom:
     `[Pasal Raperda] | [Urusan Konkuren UU 23/2014] | [Harmonisasi Vertikal/Horizontal] | [Analisis Masalah] | [Rekomendasi Revisi]`
   - Deteksi otomatis pelanggaran sanksi pidana Perda (maksimal kurungan 6 bulan atau denda Rp 50.000.000,- sesuai Pasal 15 UU 12/2011).

---

## ⚖️ Track B: Legal Counsel & Advocacy (Badan Pembinaan Hukum Nasional)

### Regulasi Rujukan:
- **UU No. 30 Tahun 2014** (Administrasi Pemerintahan).
- **PermenPAN-RB No. 51 Tahun 2020** (Jabatan Fungsional Analis Hukum).
- **Perpres No. 16 Tahun 2018** *jo.* **Perpres No. 12 Tahun 2021** (Pengadaan Barang/Jasa Pemerintah).
- **Permendagri No. 22 Tahun 2020** (Tata Cara Kerjasama Daerah).
- **UU No. 5 Tahun 1986** *jo.* **UU No. 9 Tahun 2004** (Peradilan Tata Usaha Negara).

### Tools Operasional:
1. `legal_opinion_irac(...)`:
   - Metode IRAC: *Issue* -> *Rule* -> *Application* -> *Conclusion*.
   - **AUPB Shield**: Uji kepatuhan 8 Asas Umum Pemerintahan yang Baik (Pasal 10 UU 30/2014):
     1. Kepastian Hukum
     2. Kemanfaatan
     3. Ketidakberpihakan
     4. Kecermatan
     5. Tidak Menyalahgunakan Kewenangan
     6. Keterbukaan
     7. Kepentingan Umum
     8. Pelayanan yang Baik
   - **Evaluasi Diskresi:** Menguji Pasal 22-30 UU 30/2014 dan persetujuan tertulis atasan.
   - **Deteksi Tipikor & Kerugian Negara:** Menguji unsur Pasal 2 & 3 UU Tipikor berbasis Putusan MK No. 25/PUU-XIV/2016 (*actual loss*).

2. `legal_contract_vetting(...)`:
   - Audit klausul denda keterlambatan (1/1000 per hari, batas kesempatan 50 hari).
   - Pengujian klausul pengakhiran kontrak sepihak: **Wajib mengesampingkan Pasal 1266 & 1267 KUHPerdata**.
   - Mitigasi celah temuan APIP/BPK: Jaminan pelaksanaan (kontrak > Rp 200 Juta), retensi jaminan pemeliharaan 5%, dan kepastian domisili penyelesaian sengketa (Arbitrase/Pengadilan Negeri).

3. `legal_litigation_advocacy(...)`:
   - Rekonstruksi kronologi fakta dan signifikansi yuridis.
   - Matriks 5 Alat Bukti PTUN (Pasal 100 UU 5/1986): Surat/Tulisan, Ahli, Saksi, Pengakuan, Pengetahuan Hakim.
   - Formulasi Eksepsi Tergugat:
     - Eksepsi Tenggang Waktu 90 Hari (Pasal 55 UU PTUN).
     - Eksepsi Upaya Administratif (Pasal 75-78 UU 30/2014 & Perma No. 6/2018).
     - Eksepsi Objek Gugatan Bukan KTUN Final.
   - Penyusunan Dalil Judicial Review di MKRI (Uji UU thd UUD 1945, Open Legal Policy, Bantahan Legal Standing).

---

## 📄 Format Dual-Output untuk Pimpinan (Executive Briefing)

Setiap analisis hukum yang kompleks wajib disertai ringkasan eksekutif 1-halaman (*1-Page Actionable Executive Summary*) yang memuat:
1. **Pokok Permasalahan Hukum (Core Issue)**
2. **Kesimpulan Yuridis Singkat**
3. **Peta Risiko & Red Flags (Level: TINGGI / SEDANG / RENDAH)**
4. **Matriks Tindakan Nyata (Action Plan Langkah 1, 2, 3)**

Contoh pemanggilan di Python:
```python
from core.agent_framework.channel_router import generate_executive_summary

exec_summary = generate_executive_summary(
    full_text=full_opinion_document,
    metadata={"title": "Vetting Kontrak Server Cloud", "risk_level": "SEDANG"}
)
```

---

*Versi SOP: 1.0 (TASK-133) | Dikelola oleh Antigravity AI Agent*
