# TASK-139: Sandbox untuk Tool yang Menerima Path Absolut Bebas

**Dibuat:** 2026-09-28
**Status:** BACKLOG
**Priority:** HIGH
**Assignee:** Cline IDE Agent

---

## Deskripsi

Lima tool MCP menerima path dari klien tanpa melalui `SafePath`, sehingga dapat membaca berkas di luar `ALLOWED_DIRECTORIES`. Dua di antaranya juga **mengirim isi berkas ke layanan eksternal**, sehingga jalur ini berfungsi sebagai kanal eksfiltrasi data.

| Tool | Berkas | Dampak |
|---|---|---|
| `knowledge_index(project, root)` | `servers/knowledge/server.py:29-43` | mengindeks konten path arbitrer ke `knowledge_v2.db` + mengirim ke Ollama |
| `skill_load_registry(registry_dir)` | `servers/skills/server.py:131-140` | membaca YAML/JSON arbitrer |
| `document_extract_text(file_path)` | `servers/document/server.py:28-62` | membaca PDF arbitrer |
| `document_view_page(file_path, page)` | `servers/document/server.py:65-100` | membaca + mengembalikan base64 PDF arbitrer |
| `vision_ocr(image_path)` | `servers/bridge/vision_server.py:77-122` | membaca gambar + **mengunggahnya ke Google Cloud Vision** (fallback ke Ollama) |

Catatan penemu: harvester juga tidak menyaring berkas kredensial — `config/credentials/*.json` lolos filter (`_should_skip` hanya memblokir nama `.env`/lockfile), padahal `.json` ada di `TEXT_EXTENSIONS`. Kombinasi keduanya membuat kredensial dapat berakhir di basis pengetahuan.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi berkas kode >100 baris.
- [ ] Kelima tool menolak path di luar `ALLOWED_DIRECTORIES` dengan pesan error yang jelas (memakai helper TASK-138).
- [ ] `knowledge_index` dengan `root` di luar allowed ditolak **sebelum** proses harvesting dimulai.
- [ ] Harvester melewati berkas kredensial: `*credential*`, `*secret*`, `*token*`, `*.pem`, `*.key`, `service-account*`, `config/credentials/`.
- [ ] Test regresi membuktikan penolakan path di luar allowed pada kelima tool.
- [ ] Basis pengetahuan yang mungkin sudah tercemar diidentifikasi (`SELECT file_path FROM knowledge_chunks WHERE file_path ILIKE '%credential%' OR file_path ILIKE '%token%'`) dan dibersihkan bila perlu.
- [ ] Hasil verifikasi dilaporkan di `tasks/05_status_reports/TASK-139-status.md`.

## Subtasks

- [ ] 139-A: Tambahkan helper validasi path terpusat pada `shared/security.py` dan pakai di `knowledge/server.py`.
- [ ] 139-B: Terapkan validasi pada `skills/server.py` (`skill_load_registry`) dan `document/server.py` (kedua tool).
- [ ] 139-C: Terapkan validasi pada `bridge/vision_server.py` **sebelum** `read_bytes()` dan sebelum pemanggilan API eksternal.
- [ ] 139-D: Perluas `IGNORED_FILES`/pola skip pada `servers/knowledge/harvester.py` untuk berkas kredensial; tambahkan unit test untuk `_should_skip`.
- [ ] 139-E: Audit isi `knowledge_v2.db` untuk `file_path` yang mengandung indikator kredensial dan hapus bila ada.

## Dependensi

- Depends on: TASK-138 (helper validasi path yang benar)
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Pembatasan path memutus alur harvesting lintas-proyek yang sah | Tambahkan `WORKSPACE_ROOT` sebagai allowed dir eksplisit dan dokumentasikan cara menambah allowed dir |
| Menghapus chunk di basis pengetahuan berisiko menghapus data sah | Jalankan query audit lebih dulu, tinjau hasilnya sebelum penghapusan bertarget |
| `vision_ocr` dipakai alur produksi (arsip surat) | Uji dengan berkas contoh di `allowed_dir` sebelum mengaktifkan batasan |

## Catatan

`SafePath` sudah tersedia dan terbukti dipakai dengan benar di `servers/core/filesystem.py`; pekerjaan ini pada dasarnya adalah memperluas pemakaian helper tersebut ke seluruh tool yang menyentuh berkas, bukan menulis mekanisme baru.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-09-28 | BACKLOG | Cline IDE Agent | Task dibuat dari review lineage (TASK-135) |
