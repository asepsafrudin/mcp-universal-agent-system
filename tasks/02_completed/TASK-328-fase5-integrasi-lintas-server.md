# TASK-328: Fase 5 — Tes Integrasi Lintas-Server (Orchestrator → Decision → Domain)

**Dibuat:** 2026-11-26
**Status:** COMPLETED 2026-11-26 — 6 tes wire-level GREEN; drift `_DEFAULTS` orchestrator ditemukan & diperbaiki
**Priority:** HIGH
**Assignee:** Cline
**Terkait:** Fase 5 (kriteria "tes integrasi lintas-server"), TASK-327 (gate), TASK-325 (kontrak)

---

## 1. Tujuan

Membuktikan jalur utama `orchestrator → decision → server domain` berjalan melalui **kode klien
asli** (URL, header, JSON, normalisasi envelope, metadata idempotensi), bukan hanya dengan fungsi
klien yang di-`patch`.

Pendekatan: `httpx.get/post` diganti router lokal (`servers/orchestrator/tests/test_cross_server_wire.py`),
sehingga tidak ada port yang dibuka, tidak ada kredensial, dan tidak ada layanan eksternal.

## 2. Gap nyata yang ditemukan

`servers/orchestrator/config._DEFAULTS` hanya memuat **7 server** (core…decision). Server resmi
`office`, `ula`, `legal`, dan `orchestrator` tidak terdaftar, sehingga `call_tool("office", …)`
mengembalikan `server_not_configured` — routing lintas-server gagal dengan alasan yang menyesatkan.

Perbaikan: `_DEFAULTS` dilengkapi ke 11 server dengan port sesuai manifest, **ditambah drift test**
`tests/test_docs_manifest_drift.py::test_registry_url_orchestrator_mencakup_semua_server_manifest`
agar kejadian ini tidak terulang.

## 3. Cakupan tes

| Tes | Yang dibuktikan |
|---|---|
| `test_jalur_penuh_decision_lalu_office_tanpa_layanan_nyata` | `route_task` memanggil `decision_classify` di `:8009`, hasilnya dipakai `executor.execute_step` untuk memanggil `office` di `:8017`; `ok=true`, tanpa fallback |
| `test_request_id_dipropagasikan_ke_kedua_server` | header `X-Request-ID` disiapkan klien untuk panggilan downstream |
| `test_metadata_idempotensi_dibaca_dari_endpoint_tools` | `GET /tools/<tool>` dipakai untuk metadata idempotensi (bukan asumsi) |
| `test_server_tidak_dikonfigurasi_gagal_cepat` | server asing → `server_not_configured` (fail-fast) |
| `test_server_mati_tidak_menghasilkan_sukses_palsu` | `ConnectError` → `network_error`, bukan `ok=true` |
| `test_daftar_url_berasal_dari_registry_konfigurasi` | `_DEFAULTS` memetakan `decision:8009`, `office:8017` |

## 4. Bukti

| Perintah | Hasil |
|---|---|
| `pytest servers/orchestrator/tests/test_cross_server_wire.py -q` | 6 passed |
| `pytest servers/orchestrator/tests -q` | 32 passed (regresi Fase 3 aman) |
| `pytest tests/test_docs_manifest_drift.py -q` | 5 passed (termasuk drift URL) |
| `pytest shared/tests -q` | 28 passed |

## 5. Catatan

- Tes ini menguji **kontrak wire** dengan double lokal, bukan integrasi jaringan nyata; uji jaringan
  nyata tetap menjadi wewenang `make health`/`mcp_servers.py status` pada mesin berjalan.
- Penambahan 4 URL ke `_DEFAULTS` memperluas `known_servers()`; `/health` orchestrator kini juga
  melaporkan status server domain tersebut bila dipanggil.
