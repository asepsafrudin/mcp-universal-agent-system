# Modular MCP Servers

> **STATUS: ✅ AKTIF — target migrasi dari monolith.**
> Suite modular kanonik `servers/` (`:8002–:8010`); menggantikan `core/mcp-unified` secara bertahap.
> Stack legacy `services/modular-mcp/` berstatus **DEPRECATED** (tidak aktif di Cline).
> Rujukan status lengkap: root [`README.md`](../README.md) → §Stack Kanonik. Phase 8–9 masih pending (lihat tabel Status).

This directory contains the modular, independently-runnable MCP servers that replace the monolithic
`core/mcp-unified` service. Each server owns a focused tool set and its own storage, and can be
started on its own port.

## Layout

```
servers/
├── base.py            # Shared tool base classes + global registry (NO import side effects)
├── orchestrator/      # MAF task routing                    (Phase 8)
├── decision/          # SemIf/JEV-CPU triage & routing      (Phase 8)
├── core/              # Filesystem, shell, security, web     (Phase 2) ✅
├── memory/            # LTM: SQLite + sqlite-vec             (Phase 3) ✅
├── knowledge/         # Workspace RAG: hybrid search         (Phase 4) ✅
├── document/          # OCR & PDF (PP-StructureV3)           (Phase 6)
├── skills/            # Procedural memory registry           (Phase 5)
└── bridge/            # External integrations               (Phase 7)
```

## Architecture rules

1. **One registry per process.** All base classes and the `tool_registry` singleton live in
   `servers/base.py`. Tool modules must import from `servers.base` — never from another server's
   package — so that importing one server never registers another server's tools.
2. **Each server defines `TOOL_MODULES`.** The list of module paths it owns; `discover_tools()`
   imports them and triggers the `@register_tool` decorators.
3. **Auto-discovery.** Tools register themselves via the `@register_tool` class decorator.
4. **Shared plumbing.** Config loading, embeddings, and caching come from `shared/`.

## Running a server

```bash
# From the repository root, using the central venv (never create a local .venv)
/home/aseps/MCP/.venv/bin/python -m servers.core.main
```

Or programmatically:

```bash
/home/aseps/MCP/.venv/bin/python -c \
  "import uvicorn; from servers.core.main import app; uvicorn.run(app, host='0.0.0.0', port=8002)"
```

## Port allocation

Ports are registered in [`config/port-registry.json`](../config/port-registry.json).

| Port | Server | Tools |
|------|--------|-------|
| 8000 | mcp-unified-sse (legacy) | — |
| 8001 | mcp-unified-gateway (legacy) | — |
| 8002 | `servers/core` | 12 |
| 8004 | `servers/memory` | 6 |
| 8005 | `servers/knowledge` | 5 |
| 8006 | `servers/skills` | 7 |
| 8007 | `servers/document` | 2 |
| 8008 | `servers/bridge` | 17 |
| 8009 | `servers/decision` | 6 |
| 8010 | `servers/orchestrator` | 5 |

> Port 8003 is allocated to `workspace/DASHTU-SUPD-II`; do not reuse it.

## Common HTTP endpoints

Every server exposes the same surface:

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Liveness + registered tool count |
| GET | `/tools` | All tool definitions |
| GET | `/tools/{name}` | One tool definition |
| GET | `/tools/{name}/stats` | Execution stats for a tool |
| POST | `/tools/call` | Execute a tool (REST) |
| POST | `/messages/` | Execute a tool (MCP JSON-RPC) |
| GET | `/registry` | Registry metadata |

## External service dependencies

Some modular servers delegate heavy work to existing services instead of pulling in large
ML dependencies:

| Server | Depends on | Endpoint | Fallback behaviour |
|--------|-----------|----------|--------------------|
| `servers/document` | docTR universal OCR service | `POST http://127.0.0.1:8090/extract` | Local text extraction for digital PDFs (structure detection unavailable) |
| `servers/document` (VLM modes) | Ollama vision model (`minicpm-v:8b`) | `POST http://localhost:11434/api/generate` | Returns an explicit `vlm_unavailable` error — never silently degrades |

Backend availability is exposed at `GET /backends` on the Document Server.

## Credential management (`servers/bridge`)

Credentials are resolved in a strict, **file-authoritative** precedence order and are
**never** logged, returned, or embedded in error messages:

| Precedence | Source | Notes |
|:---:|---|---|
| 1 (lowest) | `services/modular-mcp/.env` | legacy bridge env — where MikroTik lives |
| 2 (**authoritative**) | `config/env/.env.*` | project source of truth |
| 3 (opt-in only) | process environment | applied **only** when `BRIDGE_ENV_OVERRIDE=1` |

**Why ambient env is not authoritative by default.** A stale duplicate exported from
`~/.bashrc` silently shadowed the valid `config/env/.env.ai` value, making a corrected
credential appear broken. Divergent ambient values are now *ignored and reported* via
`process_env_shadowed` instead of silently winning. Containers/CI can opt back into
12-factor behaviour with `BRIDGE_ENV_OVERRIDE=1`.

**Only true `<domain>` files are loaded.** The loader accepts `.env.<lowercase-name>`
and rejects anything else (`.env.ai.bak-…`, `.env.ai.malformedfix-…`, `.env.ai.orig`).
This prevents a stale backup from silently overriding live config — a real incident
where `.env.ai.bak-rotate-…` (sorting after `.env.ai`) reintroduced a retired credential.
Rotation backups are therefore written to `config/env/.backup-rotate-<ts>/` instead of
beside the live file.

Other guarantees:

- Secrets are masked as `abc…yz (len=N)` — callers only ever see key **names**.
- `credentials.scrub()` strips known secret values plus common token shapes
  (`AIza…`, `AQ.…`, `ghp_…`, `<digits>:<token>`, `key=…` query params) from every
  provider error before it leaves the server.
- `credentials.install_log_redaction()` scrubs all log records and quiets
  `httpx`/`httpcore`/`urllib3` — `httpx` logs full URLs, and the Telegram Bot API puts
  its token in the URL path.
- API keys are sent in **headers** (`x-goog-api-key`, `X-Goog-Api-Key`), never as `?key=`
  query parameters.
- A provider counts as configured when **any** of its candidate keys is present
  (e.g. Gemini accepts `GEMINI_API_KEY`, `GOOGLE_API_KEY`, or `GOOGLE_VISION_API_KEY`)
  and reports which one satisfied it via `satisfied_by`.
- `GET /providers` and `bridge_status` expose readiness, `conflicts`,
  `process_env_shadowed`, and `env_override_enabled` — never values.

### Key rotation

Use the rotation helper rather than editing credential files by hand:

```bash
# Verify current keys without changing anything
python3 scripts/rotate_gemini_key.py --verify-only

# Rotate (value via stdin, never argv — keeps it out of the process list)
printf '%s' "$NEW_KEY" | python3 scripts/rotate_gemini_key.py --key-name GEMINI_API_KEY
```

It performs `backup → write → live-verify → rollback on failure` and reports names and
masked previews only. Google-side revocation still has to be done in AI Studio or the
Cloud Console (the API Keys API is not enabled on these projects).


### Known credential issues (status after the 2026-09-29 rotation)

| Provider | Status | Detail / remedy |
|----------|--------|-----------------|
| Gemini | ✅ **WORKING** | `GOOGLE_API_KEY` authenticates; model `gemini-3.5-flash-lite` (the previous `gemini-2.5-flash` is closed to new users). |
| Vision | ✅ **WORKING** | Uses **service-account OAuth** (`asepsafrudin/sa-new-mcp-unified.json`). Cloud Vision **rejects API keys** outright, so `GOOGLE_VISION_API_KEY` is only a fallback. |
| Telegram | ✅ Working | Bot `@Asep_mcp_bot`; live send verified. |
| MikroTik `default` | ✅ Working | Router `hEX` (RouterOS 7.24.2) over REST + SSH. |
| MikroTik `router2` | ⚠️ | `192.168.22.1` unreachable from this host (LAN-only). |
| Gmail | ❌ **BROKEN** | `token_user.json` is granted only Drive/Docs/Sheets scopes — no Gmail scope. Re-run `services/modular-mcp/scripts/gmail_oauth_setup.py` with a Gmail scope. |
| Old Gemini key `AQ.…Hg` | 🔴 RETIRED | Was exposed in the legacy stdio bridge's 401 error text. Emptied in `config/env/.env.ai`. **Revoke in AI Studio** to complete rotation. |
| Duplicate `GEMINI_API_KEY_HAIDIR` | 🔴 RETIRED | Held the same value as the old `GOOGLE_API_KEY`, which was inadvertently printed during the audit. Now emptied. |
| Corrupt SA key `682b788e…` | 🔴 DELETED | Key material did not match its key ID (`invalid_grant: Invalid JWT Signature`). Deleted in GCP; local JSON archived to `.../asepsafrudin/.archive/`. A fresh consistent key was minted instead. |
| `~/.bashrc` line 119 | ⚠️ | Exports a stale `GOOGLE_API_KEY` that differs from the config value. Ignored (reported via `process_env_shadowed`); remove the line to avoid confusion. |

> **Auth notes**
> - Cloud Vision does **not** accept API keys — service-account OAuth is required.
> - Service-account keys are only *_consistent_* when downloaded fresh; a hand-edited or
>   re-downloaded JSON can carry mismatched key material. Verify with a token exchange
>   before wiring it in.
> - Rotation backups live in `config/env/.backup-*/` dot-directories so a stale copy can
>   never be globbed as live config.
> - Credential files containing private keys / refresh tokens / client secrets must be
>   mode `600`.

## Storage

Modular servers use local SQLite with WAL mode under `data/`:

| File | Owner | Override env var |
|------|-------|------------------|
| `data/memory.sqlite` | memory | `MEMORY_DB_PATH` |
| `data/knowledge.sqlite` | knowledge | `KNOWLEDGE_DB_PATH` |
| `data/skills.sqlite` | skills | `SKILLS_DB_PATH` |

## Status

| Phase | Server | Status |
|-------|--------|--------|
| 1 | Foundation & Shared Infra | ✅ Complete |
| 2 | Core Server | ✅ Complete |
| 3 | Memory Server | ✅ Complete |
| 4 | Knowledge Server | ✅ Complete |
| 5 | Skills Server | ✅ Complete |
| 6 | Document Server | ✅ Complete |
| 7 | Bridge Server | ✅ Complete |
| 8 | Decision & Orchestrator | Pending |
| 9 | Deployment & Dev Experience | Pending |

## Related documentation

- [Proposal: Modular Multi-Server MCP Architecture](../docs/09-proposals/proposal_modular_mcp.md)
- [Agent Operational Rules](../docs/00-meta/02-agent-operational-rules.md)
- [Project Conventions](../docs/00-meta/04-project-conventions.md)
