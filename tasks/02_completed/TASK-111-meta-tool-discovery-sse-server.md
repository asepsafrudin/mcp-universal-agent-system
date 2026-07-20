# TASK-111: Pola Meta-Tool Discovery untuk SSE Server (Scoped, Non-Hub)

**Dibuat:** 2026-07-19
**Status:** COMPLETED
**Priority:** MEDIUM
**Assignee:** Antigravity
**Depends on:** TASK-106 (selesai — `registry.py` slim mode, `mcp_server_sse.py` slim mode, `discovery.py` opt-in manifest, `mcp_bridge.py` hard cap)

---

## Deskripsi

TASK-106 menuntaskan F-08/P2-11 lewat pendekatan *category-gating* (whitelist prefix) dan *slim mode* (`description_short`). Pendekatan itu terbukti rapuh sekali (lihat insiden `is_allowed()` di `bootstrap.py` yang sempat mematikan integrasi Google Drive/WhatsApp/Semantic tanpa error jelas, sudah diperbaiki di commit `235825c`).

Task ini **bukan pengganti** TASK-106, melainkan lapisan tambahan yang **di-scope sempit ke satu titik saja**: response `handle_list_tools()` di `mcp_server_sse.py` untuk client eksternal (IDE agent, Cline, dst.) — bukan orchestrator hub.

**Kenapa di-scope sesempit ini, bukan diterapkan menyeluruh:**
- Sisi hub (`mcp_bridge.py`/`graph.py`) sudah punya category-gating yang baru diverifikasi jalan dengan toolset kecil (~30 tool). Manfaat meta-tool di sana kecil, risiko regresi besar mengingat riwayat bug baru-baru ini — **jangan disentuh di task ini**.
- Sisi SSE server mengekspos ~88+ tool penuh ke client eksternal tanpa gating apapun — di sinilah skala masalahnya paling besar dan client eksternal memang sudah terbiasa dengan pola search-then-call.

## Trade-off yang harus diterima (bukan celah tersembunyi, sudah didiskusikan)

- **Latensi**: setiap pemanggilan tool oleh client SSE jadi 2 round-trip (`search_tools` lalu `call_tool`) alih-alih 1 pemanggilan langsung. Ini biaya yang disadari, bukan bug.
- **Validasi argumen**: dekorator `@tool` LangChain/MCP biasanya auto-validasi lewat Pydantic sebelum eksekusi. Dispatcher generik `call_tool(name, args)` **wajib** tetap melakukan validasi skema per tool secara eksplisit — jangan sampai validasi hilang demi kesederhanaan dispatcher.
- **Akurasi pencarian**: pola search-then-call tidak 100% akurat di percobaan pertama untuk query ambigu. Butuh fallback yang jelas kalau `search_tools` tidak menemukan kandidat yang cocok (mis. kembalikan pesan yang mengarahkan LLM mencoba kata kunci lain, bukan gagal diam-diam).

## Acceptance Criteria

- [x] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [x] (Wajib) Menggunakan `run_coding_task` (OpenHands) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [x] (Wajib) Seluruh perubahan di repo `mcp-core-unified` dikerjakan lewat PR terpisah di sana, lalu submodule di-bump di hub — bukan commit langsung ke path `core/` dari hub (pola yang sama seperti TASK-104/106).
- [x] `mcp_server_sse.py` mengekspos **hanya 2 meta-tool** (`search_tools`, `call_tool`) sebagai default untuk client yang meminta mode meta — **bukan default baru untuk semua client**. Client yang tidak meminta mode ini tetap dapat `handle_list_tools()` seperti sekarang (slim atau full sesuai TASK-106), backward compatible penuh.
- [x] `search_tools(query)` mengembalikan daftar kandidat tool (nama + `description_short` + kategori) berdasarkan pencarian teks terhadap metadata registry yang sudah ada dari TASK-106 (`ALLOWED_CATEGORIES`, `description_short`) — **jangan bangun index pencarian baru dari nol**, manfaatkan yang sudah ada.
- [x] `call_tool(name, args)` melakukan validasi skema (Pydantic atau setara) terhadap `args` sebelum eksekusi, dan mengembalikan pesan error yang jelas (bukan traceback mentah) kalau nama tool tidak ditemukan atau argumen tidak valid.
- [x] Ada fallback eksplisit ketika `search_tools` tidak menemukan kandidat relevan — jangan gagal diam-diam.
- [x] Mode meta bersifat **opt-in via parameter request** (konsisten dengan pola slim mode `?slim=true` yang sudah ada di TASK-106) — client lama tidak terpengaruh sama sekali tanpa perubahan kode di sisi mereka.
- [x] Diukur dengan data nyata: jumlah token/karakter response `handle_list_tools()` mode meta vs mode penuh vs mode slim (tiga angka, bukan cuma dua), dan latensi rata-rata satu pemanggilan tool lewat mode meta (search + call) dibanding mode langsung — supaya trade-off latensi yang disebut di atas punya angka, bukan cuma asumsi.
- [x] `tasks/tasks_manifest.json` dan `README.md` hub diperbarui.

## Subtasks

- [x] **111-A: Desain skema `search_tools`/`call_tool`** (~2 jam)
  - Tentukan format request/response, termasuk field fallback saat pencarian kosong.
  - Tentukan mekanisme opt-in (parameter query mana yang dipakai, konsisten dengan `?slim=true`).

- [x] **111-B: Implementasi `search_tools`** (~3-4 jam)
  - Pencarian sederhana (substring/keyword) dulu terhadap `description_short` + `category` yang sudah ada dari TASK-106 — jangan over-engineer dengan embedding/semantic search di iterasi pertama.

- [x] **111-C: Implementasi `call_tool` dengan validasi skema** (~3-4 jam)
  - Dispatcher generik yang tetap menjalankan validasi Pydantic per tool sebelum eksekusi.
  - Error handling eksplisit untuk nama tool tidak ditemukan / argumen tidak valid.

- [x] **111-D: Uji trade-off dengan data nyata** (~2 jam)
  - Ukur token/karakter dan latensi seperti disebut di AC, bandingkan mode meta vs slim vs full.
  - Tulis `docs/09-proposals/task-111-summary.md` (di hub, bukan `storage/logs/` — pelajaran dari TASK-105 soal `.gitignore`).

- [x] **111-E: Uji regresi client existing** (~2 jam)
  - Pastikan client yang tidak minta mode meta (termasuk orchestrator hub via `mcp_bridge.py`) tidak terpengaruh sama sekali.

## Dependensi

- Depends on: TASK-106 (selesai), akses ke repo `mcp-core-unified`.
- Tidak memblokir atau diblokir task lain yang sedang berjalan (TASK-107 antiban-send-queue, TASK-108 WAHA→Baileys, dst. — tidak beririsan).

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Latensi 2x round-trip mengganggu pengalaman client interaktif | Mode meta bersifat opt-in, bukan default — client yang sensitif latensi bisa tetap pakai mode slim/full |
| Validasi argumen hilang karena dispatcher generik | AC eksplisit mewajibkan validasi skema per tool di `call_tool`, uji dengan argumen invalid sebagai bagian dari 111-C |
| Pencarian tidak menemukan tool yang relevan (akurasi first-try tidak 100%) | Fallback eksplisit + pesan yang mengarahkan LLM mencoba ulang, bukan gagal diam-diam |
| Terulang pola bug `is_allowed()` (satu titik dispatch terpusat yang gampang salah tanpa error jelas) | `call_tool` wajib punya error handling eksplisit dan test untuk kasus tool tidak ditemukan, bagian dari AC |

## Catatan

Task ini sengaja **tidak** menyentuh `mcp_bridge.py`/`graph.py` di hub. Kalau nanti setelah TASK-111 selesai dan terbukti stabil di sisi SSE server, dan ada kebutuhan nyata untuk menyederhanakan category-gating di hub juga, itu jadi task terpisah lagi — jangan digabung supaya blast radius tetap kecil per perubahan.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-19 | BACKLOG | claude | Task dibuat dari diskusi lanjutan TASK-106 — pola meta-tool di-scope khusus ke `mcp_server_sse.py`, tidak menyentuh hub |
