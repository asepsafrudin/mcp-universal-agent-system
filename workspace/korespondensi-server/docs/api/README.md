# Referensi API — Korespondensi Hub

> **Base URL (Lokal):** `http://127.0.0.1:8082`  
> **Entrypoint FastAPI:** [src/web_app.py](../../src/web_app.py)  
> **Terakhir Diperbarui:** 2026-12-21

Dokumen ini merangkum seluruh endpoint aktif yang terdaftar pada `src/web_app.py` (9 router modular, health check, dan static mounts).

---

## 1. Health & Static Mounts

| Method | Path | Deskripsi |
|---|---|---|
| `GET` | `/api/health` | Pemeriksaan status layanan (`{"status": "online"}`). |
| `GET` | `/static/*` | Aset statis backend (`static/`). |
| `GET` | `/public/*` | Kanal publik *read-only* (`MCP_PUBLIC_DIR`, default `/home/aseps/MCP/public`). |

---

## 2. Dashboard (`src/routers/dashboard.py` — prefix `/api/dashboard`)

| Method | Path | Deskripsi |
|---|---|---|
| `GET` | `/api/dashboard/summary` | Ringkasan data *live* dari database untuk halaman utama dashboard. |
| `GET` | `/api/dashboard/metrics` | Agregat metrik global korespondensi. |

---

## 3. Surat Masuk & Personel (`src/routers/surat.py` — prefix `/api`)

| Method | Path | Deskripsi |
|---|---|---|
| `GET` | `/api/surat-eksternal` | Daftar surat masuk dari luar Ditjen Bina Bangda. |
| `POST` | `/api/surat-eksternal/{letter_id}/process-pdf` | Memicu pemrosesan PDF/OCR untuk surat eksternal tertentu. |
| `PATCH` | `/api/surat-eksternal/{letter_id}/terima-puu` | Menandai status penerimaan surat eksternal di Substansi PUU. |
| `GET` | `/api/surat-eksternal/{letter_id}/distributions` | Riwayat distribusi disposisi surat eksternal. |
| `GET` | `/api/surat-internal` | Daftar surat masuk internal. |
| `GET` | `/api/internal/search` | Pencarian surat masuk internal. |
| `PATCH` | `/api/surat-internal/{letter_id}/terima-puu` | Menandai status penerimaan surat internal di PUU. |
| `PATCH` | `/api/surat-internal/{letter_id}/update` | Pembaruan metadata surat internal. |
| `GET` | `/api/personnel/search` | Pencarian data personel/pegawai. |
| `POST` | `/api/internal/{unique_id}/pic` | Penetapan PIC pada surat internal. |
| `POST` | `/api/sync/internal` | Sinkronisasi data surat internal. |
| `POST` | `/api/internal/{unique_id}/notes` | Penambahan catatan pada surat internal. |
| `GET` | `/api/internal/{unique_id}/timeline` | Timeline pergerakan posisi surat internal. |
| `POST` | `/api/disposisi/generate/{unique_id}` | Generate lembar disposisi DOCX berbasis `unique_id`. |
| `GET` | `/api/disposisi/download/{unique_id}` | Unduh lembar disposisi DOCX hasil generate. |

---

## 4. Lembar Disposisi (`src/routers/disposisi.py` — prefix `/api/disposisi`)

| Method | Path | Deskripsi |
|---|---|---|
| `GET` | `/api/disposisi/options` | Opsi pegawai/unit dari `v_master_puu_organisasi`. |
| `GET` | `/api/disposisi/master/organisasi` | Data master surat tugas, tim kerja, dan organisasi PUU. |
| `GET` | `/api/disposisi` | Daftar `lembar_disposisi` dengan paginasi & filter. |
| `GET` | `/api/disposisi/{disposisi_id}` | Detail satu lembar disposisi. |
| `PUT` | `/api/disposisi/{disposisi_id}` | Pembaruan disposisi beserta sinkronisasi PIC ke tabel surat asal. |
| `GET` | `/api/disposisi/{disposisi_id}/download` | Unduh dokumen DOCX lembar disposisi berdasarkan `disposisi_id`. |
| `POST` | `/api/disposisi/sync` | Sinkronisasi dua arah antara `lembar_disposisi` dan tabel surat masuk internal/eksternal. |

---

## 5. Arsip & Vault PUU (`src/routers/arsip.py` — prefix `/api/arsip`)

| Method | Path | Query Params | Deskripsi |
|---|---|---|---|
| `GET` | `/api/arsip/surat-keluar-puu` | `q` (opsional) | Surat keluar khusus Substansi PUU (`nomor_nd` berakhiran `/PUU`). |
| `GET` | `/api/arsip/puu-vault` | `q` (opsional) | Alias untuk `/api/arsip/surat-keluar-puu`. |
| `GET` | `/api/arsip/{category}` | `q` (opsional) | Eksplorasi arsip berdasarkan kategori (`puu`, `sekretaris`, dll.). |

---

## 6. Legal Clusters Intelligence (`src/routers/clusters.py` — prefix `/api/clusters`)

| Method | Path | Query Params | Deskripsi |
|---|---|---|---|
| `GET` | `/api/clusters/overview` | — | Ringkasan klaster kebijakan hukum, pilar makro, dan radar urgensi. |
| `GET` | `/api/clusters/{cluster_id}/letters` | `limit` (1–100, default 20), `offset` (≥0) | Daftar surat masuk eksternal pada klaster tertentu. |
| `POST` | `/api/clusters/classify-all` | — | Menjalankan klasifikasi ulang seluruh surat ke klaster dinamis. |

---

## 7. Master Istilah (`src/routers/master_istilah.py` — prefix `/api/master/istilah`)

| Method | Path | Deskripsi |
|---|---|---|
| `GET` | `/api/master/istilah` | Daftar seluruh istilah pada tabel `master_istilah`. |
| `POST` | `/api/master/istilah` | Menambahkan entri istilah baru (`kategori`, `kode`, `label`, `aktif`). |
| `PUT` | `/api/master/istilah/{id}` | Memperbarui entri istilah berdasarkan `id`. |
| `DELETE` | `/api/master/istilah/{id}` | Menghapus entri istilah berdasarkan `id`. |

---

## 8. Integrasi SRIKANDI (`src/routers/srikandi.py` — prefix `/api/srikandi`)

> Membaca database SQLite *read-only* `storage/admin_data/srikandi_korespondensi.db` (`srikandi_surat`, `srikandi_lampiran`, `srikandi_vector_index`).

| Method | Path | Deskripsi |
|---|---|---|
| `GET` | `/api/srikandi/stats` | Statistik ringkas naskah, status disposisi, lampiran, dan vector index. |
| `GET` | `/api/srikandi/surat` | Daftar naskah SRIKANDI dengan filter dan paginasi. |
| `GET` | `/api/srikandi/surat/{surat_id}` | Detail naskah SRIKANDI beserta daftar lampirannya. |
| `GET` | `/api/srikandi/lampiran/{lampiran_id}/download` | Unduh berkas naskah atau lampiran lokal. |
| `POST` | `/api/srikandi/sync` | Memicu sinkronisasi data SRIKANDI. |

---

## 9. Administrasi & Kepegawaian PUU (`src/routers/admin.py` — prefix `/api/admin`)

| Method | Path | Deskripsi |
|---|---|---|
| `GET` | `/api/admin/logs` | Membaca log sistem terbaru. |
| `GET` | `/api/admin/scripts/registry` | Daftar skrip operasional yang terdaftar. |
| `POST` | `/api/admin/full-sync` | Menjalankan sinkronisasi penuh. |
| `POST` | `/api/admin/auto-registry-audit` | Menjalankan audit otomatis registry. |
| `GET` | `/api/admin/puu/pegawai` | Daftar pegawai PUU (`master_puu_pegawai`). |
| `POST` | `/api/admin/puu/pegawai` | Tambah data pegawai PUU. |
| `PUT` | `/api/admin/puu/pegawai/{pegawai_id}` | Perbarui data pegawai PUU. |
| `DELETE` | `/api/admin/puu/pegawai/{pegawai_id}` | Hapus data pegawai PUU. |
| `GET` | `/api/admin/puu/tim` | Daftar tim kerja PUU. |
| `GET` | `/api/admin/puu/surat-tugas` | Daftar surat tugas PUU. |
| `PUT` | `/api/admin/puu/surat-tugas/{id}` | Perbarui surat tugas PUU. |

---

## 10. Webhook (`src/routers/webhook.py` — prefix `/api/webhook`)

| Method | Path | Deskripsi |
|---|---|---|
| `GET` | `/api/webhook/status` | Status aktif/nonaktif webhook dan histori log. |
| `POST` | `/api/webhook/toggle` | Mengaktifkan atau menonaktifkan pemrosesan webhook. |
| `POST` | `/api/webhook/sheets-sync` | Menerima payload pembaruan dari Google Apps Script (memerlukan token). |

---

## Catatan Dokumen Legacy (`docs/api/`)

Berkas lain di direktori ini merupakan dokumentasi endpoint lama (April 2026) yang saat ini **sudah tidak dimount** pada `src/web_app.py`:
- [anomaly-report-service.md](anomaly-report-service.md) (`/api/anomaly-reports/*`)
- [posisi-knowledge-bridge.md](posisi-knowledge-bridge.md) (`/api/knowledge/posisi/unique`)
- [posisi-knowledge-by-sheet.md](posisi-knowledge-by-sheet.md) (`/api/knowledge/posisi/by-sheet`)
- [posisi-knowledge-terms.md](posisi-knowledge-terms.md) (`/api/knowledge/posisi/terms`)
