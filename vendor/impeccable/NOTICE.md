# NOTICE — Impeccable Engine (Vendored)

Direktori ini berisi salinan binary engine Impeccable (`@impeccable/cli-linux-x64`)
yang **tidak dimodifikasi**, didistribusikan di bawah **Apache License 2.0**.

- Upstream : https://github.com/pbakaus/impeccable
- Author   : Paul Bakaus (https://www.paulbakaus.com)
- License  : Apache-2.0 (lihat `./LICENSE`)
- Website  : https://impeccable.style

## Provenance (di-pin)

- npm platform package : `@impeccable/cli-linux-x64@0.1.14`
- engine version       : `4.0.0`
- tarball sha256       : `246a35ffa0cc76f69ef5ccaea822d08b9444a6a9ba62af84c80c8420ddc03cf1`
- binary sha256        : `3d31ec1a664ac35c815ea1d7c10abad1155ce364d0f461157eb837a34368efb6`

## Lingkup adopsi (selektif — TASK-188)

Hanya engine **detector deterministik** (`detect`) yang dipakai, sebagai **gate objektif**
anti-"AI slop". Bagian berikut TIDAK dipakai:

- Hook native per-harness (Claude/Cursor/Codex/Copilot/Grok) — harness ini tidak didukung.
- Live mode (butuh manusia + ekstensi browser).
- Katalog "visual worlds" / roll API pihak ketiga (`impeccable.style`).
- Telemetry — **dimatikan** (`DO_NOT_TRACK=1`).

Lihat `tasks/04_backlog/TASK-188-frontend-agent-impeccable.md` untuk konteks lengkap.
