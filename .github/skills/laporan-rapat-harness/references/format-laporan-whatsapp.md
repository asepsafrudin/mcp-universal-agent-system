# Format Laporan WhatsApp (Formal dan Efektif)

Dipakai untuk laporan singkat kepada atasan atau tim setelah rapat, dengan dokumen
lengkap sebagai lampiran. Bukan pengganti Nota Dinas.

## Kapan Dipakai

- Atasan meminta ringkasan cepat melalui WhatsApp.
- Perlu menyertakan PDF laporan tanpa membuka surel.
- Pesan pengantar untuk dokumen yang baru diserahkan.

Jangan pakai untuk: laporan panjang, data pribadi, daftar hadir, NIP, atau broadcast
grup tanpa instruksi eksplisit.

## Struktur Pesan

1. **Sapaan jabatan** — `Yth. Ibu <nama>, <gelar>` atau `Yth. Bapak <jabatan>`.
2. **Judul tebal** satu baris — `*Laporan Rapat …*`.
3. **Konteks** satu baris — hari/tanggal, waktu, media.
4. **Pokok hasil** — 3–5 butir bernomor, satu angka kunci per butir.
5. **Catatan/tindak lanjut** — satu kalimat.
6. **Rekomendasi** — satu kalimat tindak lanjut (opsional, tidak mengulang catatan).
7. **Penutup** — `Laporan lengkap terlampir. Mohon arahan.`
8. **Tanda tangan** — unit/jabatan, bukan nama pribadi berulang.
9. **Lampiran** — nama berkas PDF.

## Batas dan Format

| Butir | Aturan |
|---|---|
| Panjang ideal | ≤ 1.200 karakter |
| Batas keras teks | 4.096 karakter |
| Penebalan | hanya judul dan label, `*teks*` |
| Daftar | `1.`, `2.`, `3.` atau `•` |
| Emoji | tidak dipakai |
| Huruf kapital | hanya singkatan resmi |
| Baris kosong | satu baris antarblok |
| Angka | `Rp9,02 T`, `Rp454,96 M`; jelaskan T/M bila perlu |
| Elipsis | `…` (U+2026), bukan `...` |

Jika isi melebihi 1.200 karakter, ringkas menjadi 3–5 butir dan lampirkan PDF.
Jangan memecah laporan menjadi banyak pesan berurutan.

## Nada

- Formal, ringkas, pasif-formal.
- Tidak menggurui: hindari “mohon dipelajari”, “perlu diingat”, “berikut penjelasan”.
- Gunakan “kami sampaikan”, “terdapat temuan”, “hasil evaluasi menunjukkan”.
- Penutup meminta arahan, bukan menginstruksikan atasan.

## Sumber Kebenaran Templat

`assets/template-whatsapp.json` adalah sumber kebenaran; `assets/template-whatsapp.txt`
hanya keluaran `build_whatsapp_report.py --out`. Menyunting TXT secara manual akan
memicu kegagalan tes kesetaraan. Field opsional: `sapaan`, `konteks`, `catatan`,
`rekomendasi`, `lampiran`.

## Validasi Sebelum Kirim

`send_whatsapp.py` memanggil validator yang sama dengan komposer:

| Temuan | Perlakuan |
|---|---|
| > 4.096 karakter, placeholder `TODO/TBD/XXX/Lorem`, `...` | **error** — proses berhenti |
| Lampiran bukan PDF, atau dokumen tanpa caption | **error** — proses berhenti |
| Emoji, NIP, nomor telepon, > 1.200 karakter, > 5 butir | **peringatan** — memblokir `--send` sampai `--allow-warnings` |
| Gateway `reachable = false` | **error** saat `--send` |

Dry-run selalu diizinkan agar pesan dapat ditinjau; pengiriman tidak pernah otomatis.

## PDP dan Keamanan

1. Jangan menulis NIP, nomor telepon peserta, atau daftar hadir.
2. Jangan mengirim bahan mentah (PDF paparan/undangan) tanpa izin.
3. Kirim hanya hasil kerja (PDF laporan/brief), bukan DOCX antara atau spesifikasi JSON.
4. Masking penerima pada log: `62812…889`.
5. Kirim ke grup hanya bila diminta eksplisit; sertakan `sender_id` bila perlu mention.
6. Secret gateway hanya dari env; jangan ditulis di pesan atau skrip.

## Lampiran: PDF vs HTML

| Format | Kapan dipakai | Aturan |
|---|---|---|
| **PDF** (kanonik) | naskah dinas, tanda tangan, arsip resmi | bawaan; tanpa flag tambahan |
| **HTML** (interaktif) | laporan internal yang butuh tab/grafik dan data lengkap | wajib `--allow-html`; berkas harus *self-contained* |

Guard `send_whatsapp.py --allow-html` menolak HTML yang memuat `http://`/`https://`,
`<script src`, atau `<iframe`, serta berkas > 2 MB. Naskah dinas tetap PDF; HTML hanya
pelengkap agar seluruh data terbaca di peramban (tidak semua ponsel punya preview HTML).

## Pengiriman

Gateway Baileys: `http://127.0.0.1:3001` (port registry `whatsapp-bot-ai`).
Endpoint pesan: `POST /webhook/whatsapp`. Secret: `X-Webhook-Secret` dari env
`WHATSAPP_WEBHOOK_SECRET` / `WEBHOOK_SECRET` / `MCP_WEBHOOK_SECRET`.

Alur aman:
1. Susun pesan dengan `build_whatsapp_report.py`.
2. Periksa panjang dan pratinjau.
3. Kirim dengan `send_whatsapp.py` **tanpa** `--send` untuk dry-run.
4. Setelah pengguna menyetujui, jalankan dengan `--send`.
5. Verifikasi `success: true` dan `message_id`.

## Kegagalan Umum

| Respons | Arti | Tindakan |
|---|---|---|
| `403 Invalid Webhook Secret` | secret salah/kosong | muat env, jangan hardcode |
| `403 Localhost only` | memanggil endpoint lokal dari non-loopback | jalankan dari host yang sama |
| `503 WhatsApp socket belum siap` | sesi Baileys belum terhubung | tunggu, cek `/health`, jangan spam |
| `504`/timeout | gateway lambat | ulangi sekali dengan `request_id` sama |
| Berkas tidak terkirim | path lampiran salah | gunakan path absolut |

## Contoh Pesan

Lihat [`assets/template-whatsapp.txt`](../assets/template-whatsapp.txt) dan
[`assets/template-whatsapp.json`](../assets/template-whatsapp.json).
