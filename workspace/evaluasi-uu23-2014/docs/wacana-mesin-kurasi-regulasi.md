# Wacana — Mesin Kurasi Regulasi (Bukan Sekadar Aplikasi UU 23)

**Status:** WACANA / BAHAN DISKUSI — belum keputusan, tidak mengubah dataset
**Tanggal:** 2026-10-23
**Konteks:** tindak lanjut diskusi arah pengembangan setelah rantai build UU 23
dinyatakan konsisten. Dokumen ini **tidak** mengubah prioritas deploy
(TASK-265 … TASK-270).

---

## 1. Posisi yang diusulkan

Produk ini diposisikan sebagai **mesin kurasi bukti legislasi**, bukan aplikasi
untuk satu undang-undang:

```
bahan masuk → kandidat → kanonik → terverifikasi → tayang
```

Yang ditawarkan bukan kemampuan mengumpulkan sebanyak mungkin bahan, melainkan
kemampuan menghasilkan laporan yang **dapat ditelusuri dan lolos audit**.

## 2. Prinsip yang dijaga

1. **Kurasi di atas koleksi.** Bahan masuk bukan record; record bukan otomatis
   tayang.
2. **Provenans wajib.** Setiap record punya kutipan verbatim, dokumen, halaman,
   dan hash.
3. **Promosi satu arah.** Tidak boleh melompat tahap; setiap promosi tercatat.
4. **HITL menentukan.** Mesin menyajikan dan menghitung; keputusan substansi
   tetap pada manusia.
5. **Netral vendor.** Metode yang dipromosikan, bukan merek alat/model.
6. **Data tidak keluar institusi.** Mode on-prem/offline adalah kekuatan, bukan
   kekurangan.

## 3. Corong intake

```
banyak bahan → intake ledger → kandidat → kanonik → tayang
              (hash+status)   (atomisasi)  (HITL)   (redaksi)
```

Empat angka dipisahkan agar volume tidak disalahartikan sebagai kebenaran:

`bahan masuk` · `record kandidat` · `record aktif` · `record terverifikasi` · `record tayang`

## 4. Engine vs project pack

```
engine/                 # regulation-agnostic
  intake/  extract/  atomize/  validate/
  reconcile/  render/  publish/  audit/
projects/
  uu23-2014/            # dataset + konfigurasi yang sekarang
  <slug-regulasi>/      # paket proyek baru
```

Kontrak stabil yang perlu disepakati lebih dulu:

- JSONL kanonik per proyek.
- CLI seragam: `init · ingest · atomize · validate · reconcile · build · publish · verify · audit`.
- Konfigurasi proyek: taksonomi, ekstensi skema, pola ID, templat render,
  aturan publikasi/redaksi.
- Isolasi data per proyek/institusi.

## 5. Jenis bahan dan perlakuannya

| Bahan | Peran | Batasan |
|---|---|---|
| Usulan resmi (Pemda/K/L) | record usulan | butuh ID dan provenans |
| Kajian pakar/akademik | bukti/K1, boleh usul norma | tidak otomatis dihitung sebagai usulan |
| Kuesioner | agregat persepsi | respons mentah tidak dipublikasikan (PDP) |
| Laporan rapat | arahan/catatan keputusan | butuh penanggung jawab |
| Surat telaah hukum | K1/K3, koreksi norma | bisa bersifat terbatas/privileged |

Preseden: kajian akademik BKKBN 230 halaman (keputusan #26) diperlakukan sebagai
narrative, bukan record usulan.

## 6. Yang belum diputuskan

- Apakah kategori sumber baru (`PRAKTISI`, `AKADEMISI`) dimasukkan ke skema.
- Siapa yang berwenang menerima/menolak bahan.
- Batas publikasi: mentah vs turunan; mana yang `INTERNAL`, `TERBATAS`, `PUBLIK`.
- SLA dan rubrik triase HITL.
- Model deployment multi-institusi (on-prem, satu instans per institusi, atau
  layanan bersama).

## 7. Risiko bila dibuka terlalu cepat

- Spam, duplikat, dan pencampuran tingkat otoritas.
- Angka “usulan” menggelembung dan kehilangan makna.
- Kebocoran PII/kerahasiaan telaah hukum.
- Beban verifikasi manusia jauh melampaui kapasitas (saat ini 1/44 dokumen).
- Jejak audit melemah karena belum ada append-only log dan retensi backup.

## 8. Tahapan yang diusulkan (belum dieksekusi)

1. **Fase 1:** intake ledger saja; master dan angka 769 tidak berubah.
2. **Fase 2:** skema v2 (`jenis_bahan`, `otoritas`, `status_intake`) + kanal
   kajian terpisah.
3. **Fase 3:** metadata intake ke PostgreSQL hub + auth/kuota/audit; kanal baca
   publik tetap terisolasi.
4. **Fase 4:** workflow HITL, SLA, dan gerbang publikasi.

## 9. Hubungan dengan prioritas sekarang

Wacana ini **tidak** mengubah urutan deploy. Blocker yang tetap harus selesai
lebih dulu: TASK-265 (pemisahan rute), TASK-266 (systemd + TLS), TASK-267
(hardening), TASK-270 (runbook take-down), dan keputusan D1–D5.
