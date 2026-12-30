# Arsitektur Sistem MCP Modular

Dokumen ini menggambarkan suite MCP kanonik di [`servers/`](../../servers/), bukan monolit legacy `core/mcp-unified`.

## Status dan profil operasi

- [`config/modular-servers.json`](../../config/modular-servers.json) adalah sumber kebenaran identitas server, port, dependensi, dan jumlah tool.
- Workspace IDE menghubungkan 12 domain modular (termasuk `mcp-fs-server`/Octofs) lewat stdio di [`.mcp.json`](../../.mcp.json). Sejak 17 Desember 2026 `.mcp.json` juga memuat `mcp-github-bridge`, `mcp-supabase-bridge`, dan `mcp-execution-engine` (Rust, non-modular, tanpa port) sehingga totalnya 15 entri; lokasi registrasi per klien: [`docs/generated/mcp-stack.md`](../generated/mcp-stack.md) §4.
- Profil yang disepakati: stdio untuk IDE/on-demand; HTTP persisten hanya untuk konsumen service-to-service yang terdaftar. Office, ULA, dan Legal juga menyediakan SSE.
- Status health HTTP tidak mewajibkan seluruh 11 server terus aktif. Pada pemeriksaan 25 November 2026 (pasca-Fase 3), **6/11 server sehat dan 6/11 `ready`**; lima server lainnya adalah profil on-demand yang memang tidak berjalan.
- Orchestrator yang terdaftar di `.mcp.json` memiliki hard dependency ke Decision Server `:8009` dan memanggil server domain melalui HTTP. Pada pemeriksaan yang sama, Decision dan Orchestrator keduanya `ready`; saat Decision dihentikan, `/health/ready` Orchestrator terbukti memberi `503` (liveness tetap `200`).
- Monolit `core/mcp-unified` **sudah dipensiunkan (25 November 2026, TASK-314)**: kode sumber dihapus, port `:8000` ditandai `deprecated` pada [`config/port-registry.json`](../../config/port-registry.json), health check melaporkannya sebagai `RETIRED`, dan unit `mcp-unified.service` kini `inactive`/`disabled` (`NRestarts=0`).

## Diagram komponen

```mermaid
flowchart TD
    IDE[IDE / Copilot / klien lokal] -->|stdio, on-demand| RUNNER[servers.stdio_runner]
    RUNNER --> CORE[Core]
    RUNNER --> MEM[Memory]
    RUNNER --> KNOW[Knowledge]
    RUNNER --> SKILL[Skills]
    RUNNER --> DOMAIN[Document / Bridge / Decision / Orchestrator / Office / ULA / Legal]

    CLIENT[Integrasi service-to-service] -->|HTTP sesuai konsumen| HTTP[Server modular terpilih]
    HTTP --> DOMAIN
    MANIFEST[config/modular-servers.json] --> RUNNER
    MANIFEST --> HTTP
    DOMAIN --> DATA[(Storage dan dependensi per domain)]

    LEGACY[core/mcp-unified :8000<br/>RETIRED 25 Nov 2026] -. kode dihapus; unit inactive/disabled .-> CLIENT
```

## Batas tanggung jawab

| Lapisan | Tanggung jawab |
|---|---|
| Klien dan transport | IDE menggunakan stdio; HTTP/SSE dipakai hanya oleh konsumen yang dicatat dan memerlukan server persisten. |
| Server domain | Server di `servers/` memiliki tool dan dependensi sesuai domain; manifest mendeskripsikan modul, port, jumlah tool, serta dependensi layanan. |
| Orkestrasi | `servers/orchestrator` mengoordinasikan pemanggilan lintas-server; `servers/decision` menyediakan routing/penilaian yang dipakai orkestrator. |
| Data dan dependensi | Masing-masing domain memakai storage atau layanan eksternal yang dikonfigurasikan untuk domain tersebut. Detail kepemilikan, backup, dan migrasi dirinci pada fase siklus hidup data. |
| Operasi | Systemd/Compose menyediakan profil daemon HTTP; status harapan dan readiness perlu ditetapkan per konsumen, bukan disimpulkan dari daftar port saja. |

## Konsumen legacy `:8000` — status penutupan (25 Nov 2026)

Inventaris awal sudah ditindaklanjuti pada TASK-314:

| Konsumen/rujukan | Tindakan |
|---|---|
| `.mcp.json` (IDE) | Sudah memakai 13 entri modular stdio; tanpa `:8000`. |
| `.kimi-code/mcp.json` & `.mcp.json.full` | Entri `mcp-unified-sse` (disabled) dihapus; `mcp.json` kini mencerminkan `.mcp.json`. |
| `scripts/ops/run_mcp_unified_stdio.py` | Dialihkan menjadi shim ke `servers.stdio_runner <domain>` (target monolit sudah dihapus). |
| `infrastructure/systemd/whatsapp-briefing.service`, `mcp-reembed.service` | `Wants`/`After` ke `mcp-unified` dan `PYTHONPATH` ke path monolit dihapus; salinan terpasang di `/etc/systemd/system/` sudah disamakan dengan repo. |
| Unit terpasang `korespondensi-server.service` | ✅ Dibersihkan manusia via `systemctl edit --full`: `Wants=` kosong dan `After=network.target`; layanan tetap `active`. Catatan: drop-in `Wants=`/`After=` kosong tidak me-reset dependency pada systemd 255. |
| Unit `mcp-unified.service` (system) | ✅ `inactive` / `disabled`, `NRestarts=0` — crash-loop `status=200/CHDIR` berhenti. |
| `mcp-telegram-bot.service`, `extractor-scheduler.service` | ✅ Diarsipkan ke `storage/archive/systemd/` (kode target sudah tidak ada). Telegram kini via tool `mcp-bridge-server`. |
| Skrip/skill legacy (`sse_handshake.py` default `:8000`) | Default lama hanya dipakai bila `MCP_SSE_URL` tidak diset; pakai SSE modular Office `:8017`/ULA `:8018`/Legal `:8019`. |

Daftar ini adalah status akhir migrasi, bukan lagi rencana. Port `:8000` tidak dialokasikan ulang.

## Verifikasi arsitektur

1. Jalankan `bash scripts/ops/mcp_health_check.sh` (harus `✅ SEMUA CHECK LULUS`; warning on-demand bukan error).
2. Periksa manifest dan readiness dengan `python3 scripts/ops/mcp_servers.py status` (kolom `READY`).
3. Untuk transport stdio, uji handshake `initialize` dan `tools/list` pada domain yang dituju.
4. Untuk konsumen HTTP/SSE, verifikasi hanya endpoint yang terdaftar bagi konsumen tersebut.
5. Perlakukan kegagalan server on-demand berbeda dari kegagalan dependency yang diwajibkan oleh service persisten.

## Referensi

- [Suite dan runbook modular](../../servers/README.md)
- [Manifest server](../../config/modular-servers.json)
- [Runner stdio](../../servers/stdio_runner.py)
- [Roadmap penguatan arsitektur](../09-proposals/21-roadmap-penguatan-arsitektur-suite-mcp.md)
- [Evaluasi migrasi monolit](./24-evaluasi-arsitektur-mcp-unified-dan-rencana-migrasi.md)
