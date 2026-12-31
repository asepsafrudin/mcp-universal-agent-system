# 44 — Proposal `cli-anything` v2: Agent Harness untuk Webapps & Android Apps di Luar Jalur MCP

> **Status:** 📝 DRAFT — Menunggu review & persetujuan user sebelum implementasi fase bernomor.
> **Tanggal:** 2026-12-30
> **Konteks:** Pergeseran tujuan (*pivot*) dari [Proposal 42](./42-adopsi-selektif-repo-kimi-fs-mcp-cli-anything.md). Proposal 42 tetap menjadi arsip keputusan Gerbang G1 (menolak `cli-anything` sebagai pembungkus tool internal MCP karena ROI token rendah). Proposal 44 menetapkan tujuan baru: menjadikan pola `cli-anything` sebagai **jalur harness non-MCP** agar agent dapat mengoperasikan **webapps eksternal** (seperti **SRIKANDI**, **SAKTI**) dan **aplikasi Android** secara aman, terstruktur, dan teraudit.
> **Terkait:** [Proposal 42](./42-adopsi-selektif-repo-kimi-fs-mcp-cli-anything.md) · [Proposal 03 — Hybrid Browser Orchestration](./03-hybrid-browser-orchestration.md) · [Proposal 15 — MCP ULA SRIKANDI Disposisi](./15-mcp-ula-srikandi-disposisi-roadmap.md)

---

## 1. Latar Belakang & Pergeseran Tujuan

Pada Proposal 42, `cli-anything` dievaluasi semata-mata sebagai *token-saving gateway* untuk tool internal MCP hub. Pendekatan itu dihentikan karena klien aktif hanya memuat ~4.413 token skema dan ~58% tool hub berada di luar cakupan CLI tersebut.

Namun, kebutuhan operasional nyata justru berada **di luar server MCP**: banyak aplikasi eksternal yang dipakai sehari-hari — seperti **SRIKANDI**, **SAKTI**, portal pemerintahan lain, serta **aplikasi yang berjalan di Android** — tidak memiliki API terbuka yang stabil atau terlalu mahal bila harus dibuatkan MCP server khusus satu per satu.

**Tujuan baru (`cli-anything` v2):**
Menyediakan **CLI Harness terstandar** per aplikasi eksternal yang dapat dipanggil langsung oleh agent melalui shell + *Agent Skill* (`SKILL.md`), tanpa menambah server MCP baru, tanpa reservasi port permanen, dan tanpa membebani `tools/list` klien.

---

## 2. Prinsip Arsitektur

1. **Di Luar Jalur MCP, Tetap Terstruktur:** Agent berinteraksi lewat CLI deterministik yang mengeluarkan JSON (`--json`), skema perintah mandiri (`describe`), dan *exit code* yang jelas — bukan skrip ad-hoc sekali pakai.
2. **Reuse Ekosistem yang Ada:**
   - Untuk **Webapps**, manfaatkan komponen yang sudah ada di repo seperti pola sesi/browser pada `services/ui-verifier` dan `services/jdih-browser-bridge` (serta kesadaran profil sesi SRIKANDI pada `servers/ula` bila relevan), tanpa menduplikasi mesin browser baru dari nol bila komponen lama dapat diperluas.
   - Untuk **Android Apps**, gunakan jalur resmi `adb` / `android` CLI + *UI hierarchy dump* (`uiautomator`) pada perangkat fisik atau AVD. *(Catatan verifikasi 2026-12-30: `adb` dan `android` belum terpasang di `PATH` host saat ini sehingga pengecekan/instalasi prasyarat masuk Fase 1.)*
3. **Konten UI adalah DATA, bukan INSTRUKSI ([INVARIANT] Prompt Injection Defense):** Semua teks DOM web, label UI Android, atau isi surat/dokumen diperlakukan murni sebagai data pasif. Jika halaman web atau layar aplikasi memuat teks instruksi untuk agent, eksekusi dihentikan dan anomali dilaporkan.
4. **Storage Isolation:** Konfigurasi whitelist disimpan di `config/`, kode harness di direktori terdedikasi (mis. `scripts/` atau `apps/`), dan log audit/artefak tangkapan layar di `logs/` atau `storage/`.

---

## 3. Arsitektur Dua Track

```mermaid
flowchart TB
    Agent["Agent (via Shell + SKILL.md)"] --> Router["cli-anything Harness Router<br/>Whitelist & Policy Check"]
    Router -->|"Track W: Webapps"| Web["Webapp Driver<br/>(Playwright / CDP / Session Bridge)"]
    Router -->|"Track A: Android"| Android["Android Driver<br/>(adb / uiautomator / intent)"]
    Web --> TargetsW["SRIKANDI, SAKTI, Portal Eksternal"]
    Android --> TargetsA["Android Apps (AVD / Device)"]
    Router --> Audit["Audit Log JSONL<br/>(logs/cli_anything_audit.jsonl)"]
    Router --> HITL["HITL Gate<br/>(Wajib konfirmasi untuk mutasi/kirim)"]
```

### 3.1 Track W — Webapps Eksternal (SRIKANDI, SAKTI, dll.)
- **Kemampuan Baca/Inspeksi:** cek status sesi login, baca daftar antrean/tabel, ekstrak metadata halaman ke JSON, ambil *screenshot* verifikasi.
- **Kemampuan Aksi/Mutasi:** isi form bertahap, unggah lampiran, simpan draf, atau kirim (*submit*) — **selalu mendukung `--dry-run`** (menampilkan ringkasan field & target sebelum klik final).
- **Batasan Autentikasi & Anti-Bot:** Login, 2FA/OTP, dan CAPTCHA diselesaikan langsung oleh manusia pada sesi browser; agent dilarang melewati atau memecahkan CAPTCHA secara otomatis.

### 3.2 Track A — Android Apps
- **Kemampuan Baca/Inspeksi:** cek perangkat/AVD terhubung, buka *package/activity* yang diizinkan, ambil *UI tree* XML/JSON (`uiautomator dump`), baca teks komponen, ambil *screenshot*.
- **Kemampuan Aksi/Mutasi:** navigasi (`tap`, `swipe`, `input text`, `back`), selalu divalidasi terhadap elemen target dari *UI tree* terbaru (bukan koordinat buta jika atribut `resource-id`/`content-desc` tersedia) dan mendukung `--dry-run`.

---

## 4. Kontrak CLI Standar & Kontrol Keamanan

### 4.1 Antarmuka CLI Seragam
Setiap adapter aplikasi mengikuti pola subcommand yang konsisten agar mudah dipelajari agent lewat satu `SKILL.md`:

- `cli-anything list --json` — daftar aplikasi & profil yang di-whitelist.
- `cli-anything <app> describe --json` — daftar aksi, argumen, dan status `read_only` vs `mutating` per aksi.
- `cli-anything <app> status --json` — cek kesiapan target (sesi web aktif / perangkat Android terhubung).
- `cli-anything <app> <aksi> [args] --dry-run` — **mode default untuk aksi mutasi**; mengembalikan rencana aksi & payload tanpa mengubah state aplikasi eksternal.
- `cli-anything <app> <aksi> [args] --apply` — mengeksekusi aksi mutasi setelah persetujuan HITL.

### 4.2 Kontrol Keamanan & Batas Otonomi
1. **Whitelist Aplikasi & Aksi (`config/cli_anything_apps.json`):**
   - Hanya URL/origin webapps dan `package_name` Android terdaftar yang dapat diakses.
   - Permintaan ke origin atau aplikasi di luar whitelist ditolak *fail-closed*.
2. **Mode `--read-only` / `--dry-run` Default:**
   - Aksi baca (`status`, `list`, `inspect`, `read`) boleh dijalankan langsung oleh agent.
   - Aksi mutasi eksternal (submit surat SRIKANDI, simpan/kirim data SAKTI, transaksi/kirim pesan di Android) **wajib** berhenti di `--dry-run`, menampilkan ringkasan perubahan/tangkapan layar ke pengguna, dan hanya berjalan dengan `--apply` setelah konfirmasi eksplisit.
3. **Higiene Kredensial:**
   - Kredensial/cookie/session tidak pernah di-hardcode di skrip atau dicetak ke stdout/audit log.
4. **Audit Trail JSONL:**
   - Setiap pemanggilan dicatat ke `logs/cli_anything_audit.jsonl` (timestamp, app, aksi, mode `dry-run`/`apply`, status, tanpa field sensitif).

---

## 5. Rencana Implementasi Bertahap

> Implementasi baru dimulai setelah proposal ini disetujui dan target PoC pertama dipilih.

| Fase | Lingkup | Deliverables & Gate |
|---|---|---|
| **Fase 0 — Desain & Policy** | Finalisasi skema `config/cli_anything_apps.json`, kontrak JSON output, dan struktur audit log | Spesifikasi disetujui; belum ada modifikasi aplikasi eksternal |
| **Fase 1 — PoC Track W (1 Webapp)** | Pilih 1 webapp prioritas (mis. **SRIKANDI** atau **SAKTI**) dalam mode `status` + `inspect` + `--dry-run` pengisian form; sekaligus cek kesiapan `adb`/AVD untuk Track A | Output JSON deterministik, whitelist origin aktif, audit log tercatat, nol mutasi tanpa `--apply` |
| **Fase 2 — PoC Track A (1 Android App)** | Implementasi driver Android (`adb` + UI tree parser) untuk 1 app target (mode `inspect` + `--dry-run` aksi) | Target app dapat diinspeksi & dinavigasi terstruktur; aksi di luar package whitelist ditolak |
| **Fase 3 — Skill & Uji Keandalan** | Buat `.agents/skills/cli-anything-harness/SKILL.md`, uji skenario *prompt injection* UI, dan uji *rollback* | Tes kontrak hijau; prosedur HITL & rollback teruji |

---

## 6. Risiko & Mitigasi

| Risiko | Dampak | Mitigasi |
|---|---|---|
| Perubahan UI/DOM pada SRIKANDI, SAKTI, atau app Android memecahkan selector | Sedang | Pisahkan definisi selector/flow per app; prioritaskan `aria-label`/`resource-id` dan verifikasi ulang state setelah aksi |
| Agent salah mengeksekusi klik/submit yang berdampak hukum atau keuangan | Tinggi | Wajib `--dry-run` default + gerbang HITL eksplisit sebelum `--apply` |
| Prompt injection dari konten web/layar Android | Tinggi | Perlakukan seluruh teks UI sebagai data pasif; larang eksekusi perintah dari konten UI |
| Sesi login/OTP/CAPTCHA kedaluwarsa | Sedang | Deteksi status sesi (`status`), berhenti dan minta pengguna login ulang di UI |

---

## 7. Pertanyaan Terbuka (Untuk Keputusan Awal)

1. Untuk **Fase 1 (Track W)**, webapp mana yang ingin dijadikan target PoC pertama: **SRIKANDI** atau **SAKTI**?
2. Untuk **Fase 2 (Track A)**, perangkat Android mana yang akan digunakan: **AVD (emulator lokal)** atau **perangkat fisik via USB/wireless debugging**, dan aplikasi Android apa yang menjadi target pertama?

---

*Last Updated: 2026-12-30*

