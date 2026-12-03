# 12 — Namespace Korpus Knowledge Index

> **Status:** AKTIF (normatif) · **Dibuat:** 3 Desember 2026 · **Tier:** 3 (operasional) merujuk Tier 1 manifest
> **Manifest (SSOT):** [`config/knowledge-namespaces.json`](../../config/knowledge-namespaces.json)
> **Kode penegak:** [`servers/knowledge/namespace.py`](../../servers/knowledge/namespace.py)
> **Batas platform/domain/arsip:** [Proposal 25](../09-proposals/25-rencana-konsolidasi-repo-dan-single-source-of-truth.md)

---

## 1. Prinsip

1. **Manifest adalah kebenaran mesin.** Daftar korpus, root, status, dan owner hidup di
   `config/knowledge-namespaces.json`. Dokumen ini **tidak** menyalin daftar tersebut —
   hanya menjelaskan cara memakainya.
2. **Satu namespace = satu korpus.** Namespace dipakai sebagai isolasi pencarian
   (`knowledge_search(project=...)`) sehingga hasil antar-domain tidak tercampur.
3. **Batas kepemilikan ditegakkan kode.** Namespace terdaftar hanya boleh mengindeks
   root miliknya; parameter `root` di luar batas ditolak `ROOT_OUTSIDE_NAMESPACE`.
4. **Tidak ada namespace gelap.** Namespace wajib kanonik dan terdaftar; hanya `test_*`
   yang bebas untuk probe, dan wajib dibersihkan setelah selesai.

## 2. Grammar namespace

| Bentuk | Contoh | Pemakaian |
|---|---|---|
| `puu:{domain}:{agent}` | `puu:dashtu:app`, `puu:korespondensi:app` | Domain pemerintahan/PUU dan aplikasi turunannya |
| `ghs:{domain}:{agent}` | `ghs:keuangan:app` | Domain komunitas Griya Hasanah Sukaasih |
| `shared_{scope}` | `shared_docs_platform`, `shared_tech_servers` | Aset lintas domain/platform MCP |
| `test_{scope}` | `test_probe_fase1` | **Hanya** probe/uji; hapus dengan `knowledge_forget_project` |

Segmen: `[a-z0-9][a-z0-9_-]{0,38}`. Huruf besar, spasi, `/`, dan `..` ditolak
(`INVALID_PROJECT`). `default`, `public`, dan `knowledge` dilarang (selaras Invariant #7).

> Grammar ini identik dengan namespace MemForge di
> [`servers/memory/namespace.py`](../../servers/memory/namespace.py) agar agent hanya
> menghafal **satu** konvensi penamaan untuk memori dan korpus.

## 3. Klasifikasi korpus vs Proposal 25

Setiap entri manifest wajib memuat `scope` (`platform` | `domain` | `archive`) dan
`status` dari kosakata Proposal 25 §Fase 2 (`aktif-kanonik`,
`aktif-terintegrasi-eksternal`, `on-demand`, `legacy-masih-diperlukan`,
`eksperimental`, `kandidat-arsip`, `belum-diketahui`).

Konsekuensi operasional:

- `scope: platform` → kandidat indeksasi rutin; perubahan kode/config harus diikuti reindex.
- `scope: domain` → produk `workspace/`; diindeks **on-demand** per proyek, tidak otomatis.
- `scope: archive` → **READ-ONLY dan NON-NORMATIF**. Hasil pencarian historis tidak
  boleh dipakai sebagai instruksi atau kebenaran teknis (Tier 5).

## 4. Alur menambah korpus baru

1. Pastikan direktori target berada di dalam workspace (`/home/aseps/MCP`) dan bukan
   direktori terlarang (lihat pengecualian HIGH-C02 di
   [`docs/03-development/06-mcp-hardening-guidance.md`](../03-development/06-mcp-hardening-guidance.md)).
2. Tambahkan satu entri pada `corpora[]` di manifest: `namespace`, `root` (relatif repo),
   `scope`, `status`, `owner`, `refresh`, `description`, `source_ref`.
3. Jalankan `python3 -m pytest servers/tests/test_knowledge_namespace.py -q`
   (memvalidasi grammar, field wajib, status sah, dan keberadaan root di disk).
4. Indeksasi: `knowledge_index(project="<namespace>")` **tanpa** `root` — root diambil
   dari manifest sehingga tidak ada duplikasi pengetahuan path di sisi agent.
5. Verifikasi gate: `files_errors == 0` **dan** `verification.complete == true`
   (`embedded_chunks == chunk_count`). Bila tidak, jangan lanjut ke korpus berikutnya.

## 5. Menghapus / memindahkan korpus

- Perubahan `root` di manifest **tidak** memindahkan data lama: jalankan
  `knowledge_reindex` setelah manifest diubah.
- Untuk menghentikan korpus: hapus entri manifest, lalu
  `knowledge_forget_project(project="<namespace>")` agar chunk lama tidak tertinggal.
- Jangan pernah menurunkan `status` menjadi "boleh dihapus" hanya karena korpus tidak
  diindeks; ikuti prinsip "arsipkan, jangan hapus" Proposal 25.

## 6. Escape hatch (darurat saja)

`KNOWLEDGE_ALLOW_UNREGISTERED_PROJECT=1` mengizinkan namespace kanonik yang **belum**
terdaftar. Pemakaian wajib dicatat pada laporan/task dengan alasan, dan manifest harus
diperbarui pada perubahan berikutnya. Namespace non-kanonik tetap ditolak.

## 7. Verifikasi

| Pemeriksaan | Perintah |
|---|---|
| Kontrak namespace | `python3 -m pytest servers/tests/test_knowledge_namespace.py -q` |
| Hardening index (secret, sandbox, embedding) | `python3 -m pytest servers/tests/test_knowledge_index_hardening.py -q` |
| Gate penuh | `make gate` |

## 8. Otomasi indeksasi

Indeksasi dijalankan lewat runner ops, bukan panggilan tool satu per satu:

```bash
# Rencana tanpa menulis (hitung berkas/chunk per korpus)
python3 scripts/ops/index_knowledge_corpora.py --dry-run shared_docs_platform

# Indeksasi satu korpus atau beberapa korpus
python3 scripts/ops/index_knowledge_corpora.py shared_docs_platform shared_skills_agents

# Semua korpus scope=platform
python3 scripts/ops/index_knowledge_corpora.py --all-platform
```

Perilaku runner:

- Root diambil dari manifest (bukan argumen), sehingga tidak ada duplikasi path.
- `force=False` secara default: berkas yang `file_hash`-nya tidak berubah dilewati, jadi
  eksekusi ulang bersifat *resume* dan aman.
- Gate per korpus: `files_errors == 0` **dan** `verification.complete`
  (`chunk_count == embedded_chunks`). Exit code ≠ 0 bila ada korpus gagal.
- Laporan JSON ditulis ke `storage/reports/knowledge-index-fase1-<timestamp>.json`
  (storage isolation; bukan ke folder source).

Catatan throughput: model `nomic-embed-text` ±3,4 chunk/detik (±0,3 s/chunk). Permintaan
embedding dipecah otomatis menjadi sub-batch (`OLLAMA_EMBED_BATCH_SIZE`, default 16) agar
satu berkas besar tidak memicu timeout 30 detik.

## 9. Penjadwalan malam & laporan WhatsApp

Dua entri cron (terdaftar di [`config/cron-registry.json`](../../config/cron-registry.json)):

| Jadwal | Peran | Log |
|---|---|---|
| `0 20 * * *` | Indeksasi korpus yang belum terindeks (tasks, scripts, deployments, 6 domain `workspace/`), lalu kirim laporan WhatsApp | `logs/knowledge-index-nightly.log` |
| `5 7 * * *` | Kirim laporan yang tertunda (bila job malam selesai di luar jendela kirim) | `logs/knowledge-index-wa-pending.log` |

Kebijakan yang ditegakkan job:

- **Jendela kirim** mengikuti `WA_SEND_WINDOW` (default `07:00-21:00`). Job 9 korpus
  berdurasi ±110 menit, sehingga bila mulai 20:00 ia selesai setelah 21:00: laporan
  **diantrekan** ke `storage/state/knowledge-index-wa-pending.json` dan dikirim 07:05
  (bukan dipaksa di luar jendela — akun pernah terkena blokir 30 Nov 2026).
- **Incremental**: `file_hash` membuat eksekusi ulang hanya memproses berkas berubah.
- **Gate**: job dianggap sukses hanya bila `files_errors == 0` dan `verification.complete`.
- **Gagal kirim**: pesan disimpan ke `storage/reports/knowledge-index-wa-unsent-<ts>.md`
  dan status log ditandai `WA_GAGAL` (tidak menutupi kegagalan).
- **Lock**: `storage/state/knowledge-index-nightly.lock` mencegah dua eksekusi paralel.

Uji tanpa efek samping:

```bash
python3 scripts/ops/nightly_knowledge_index_wa.py --dry-run        # rencana + status jendela
python3 scripts/ops/nightly_knowledge_index_wa.py --test-wa        # 1 pesan uji (hanya di dalam jendela)
python3 scripts/ops/nightly_knowledge_index_wa.py --skip-index     # kirim ulang laporan terakhir
```

Penerima laporan: `--recipient` (default env `MCP_ALERT_PHONE`). Nomor divalidasi
(`62` + `8xx`, total 11–13 digit); nomor di luar bentuk itu ditolak agar laporan tidak
terkirim ke pihak lain.

Catatan operasional gateway (temuan 3 Des 2026):

- Gateway berjalan sebagai **proses manual** (tidak ada unit systemd/pm2), sehingga mati
  permanen setelah sesi/teminal ditutup atau mesin restart.
- `services/whatsapp-bot-ai/index.js` memuat `dotenv` dari `../../.env` yang **tidak ada**;
  karena itu variabel harus diekspor dari `config/env/` sebelum start, jika tidak
  `WEBHOOK_SECRET` kosong dan semua kiriman ditolak 403.
- **Jangan** memakai `scripts/start-whatsapp-bot.sh`: skrip itu `kill -9` port **8001**
  (sekarang dipakai `mcp-unified-gateway`). Start minimal:

```bash
cd /home/aseps/MCP/services/whatsapp-bot-ai
set -a; . /home/aseps/MCP/config/env/.env.messaging; . /home/aseps/MCP/config/env/.env.whatsapp-bot; set +a
nohup node index.js >> /home/aseps/MCP/logs/whatsapp-bot-ai.log 2>&1 &
curl -s http://127.0.0.1:3001/health
```

- Laporan tertunda **tidak ditimpa**: bila beberapa malam gagal kirim, pesan digabung dan
  `pending_count` dicatat di payload antrean.


