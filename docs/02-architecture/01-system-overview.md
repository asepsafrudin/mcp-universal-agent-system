# Arsitektur Project MCP

Dokumentasi arsitektur untuk MCP (Model Context Protocol) project yang mencakup MCP server universal dan sistem sub-agent otonom.

## Overview

Project ini telah berevolusi menjadi **MCP Unified System**, sebuah infrastruktur terpusat yang menggabungkan berbagai kapabilitas dalam satu framework yang koheren:

1. **MCP Unified Server** (`mcp-unified/`) - Server utama yang mengelola Tool Registry, Intelligence Layer, dan Memory Interface.
2. **Knowledge Base** (`knowledge/` & PostgreSQL) - Lapisan memori jangka panjang berbasis vektor untuk pemahaman konteks lintas-proyek.
3. **Autonomous Task System** (`tasks/` & OpenHands) - Sistem untuk eksekusi tugas mandiri dengan pelacakan status yang ketat.
4. **Service Integration Layer** (`deployments/` & `mcp-unified/integrations/`) - Hosting layanan eksternal (deployments) dan skrip konektor MCP ke layanan pihak ketiga (integrations).

## Struktur Direktori Utama

> **Catatan Path**: `mcp-unified/` dan `shared/` di root adalah **symlink** ke `core/mcp-unified/` dan `core/shared/`. Untuk operasi Git/modul internal, gunakan path fisik asli `core/`.

```
/home/aseps/MCP/
├── core/
│   ├── mcp-unified/         # Core MCP Server (Layered Architecture) [fisik]
│   │   ├── agents/         # Layer 4: Decision Making (Profiles)
│   │   ├── skills/         # Layer 3: Intelligence (Task Composition)
│   │   ├── tools/          # Layer 2: Execution (File, Shell, DB)
│   │   ├── core/           # Layer 1: Foundational (Task, Registry)
│   │   ├── execution/      # (Implementasi konkret untuk tools)
│   │   ├── memory/         # Vector memory interface
│   │   ├── integrations/   # Third-party connectors (Telegram, WA, dll)
│   │   ├── mcp_server.py   # Entry point (stdio)
│   │   └── mcp_server_sse.py # Entry point (SSE, port 8000)
│   └── shared/              # Shared utilities (mcp_client.py, dll)
│
├── mcp-unified -> core/mcp-unified   # Symlink (backward compat)
├── shared -> core/shared             # Symlink (backward compat)
├── knowledge/               # LTM (Long Term Memory) repository
├── korespondensi-server/    # Service khusus administrasi surat
├── sql-server/              # MCP Server untuk akses database SQL
├── deployments/             # External services deployment (Vane, Database, WAHA, dll)
├── tasks/                   # Task tracking & workspace (Active/Completed)
├── workspace/               # Area kerja sementara untuk sub-agent
├── logs/                    # Log sistem terpusat
├── scripts/                 # Utility scripts (Cleanup, Audit, Sync, MCP launchers)
└── docs/                    # Dokumentasi sistem (Source of Truth)
```

## Component Interactions

```mermaid
graph TB
    subgraph "External Interface"
        Z[Agentic IDE / Client]
    end

    subgraph "Universal Gateway (Port 8000)"
        Gateway[Starlette Proxy Hub]
    end
    
    subgraph "Internal Services"
        MCP[MCP Unified Port 8000]
        KOR[Korespondensi Port 8082]
        VANE[Vane Search Port 3001]
        WAHA[WhatsApp Port 3000]
    end
    
    subgraph "Storage & Intelligence"
        DB[(PostgreSQL + pgvector)]
        REDIS[(Redis Cache)]
    end
    
    Z --> Gateway
    Gateway -- "/sse" --> MCP
    Gateway -- "/services/kor" --> KOR
    Gateway -- "/services/vane" --> VANE
    Gateway -- "/services/waha" --> WAHA
    
    MCP --> DB
    MCP --> REDIS
    KOR --> DB
```

## Data Flow

### 1. 4-Layer Autonomous Workflow
```
User Request → Agents (Layer 4)
    ↓
Planning Skill (Layer 3) → Implementation Plan
    ↓
Domain Skills (Layer 3) → Tool Composition
    ↓
Tools (Layer 2) → Concrete I/O (File/Shell/DB)
    ↓
Core (Layer 1) → Task/Context Tracking
```

### 2. Multi-Agent Workflow (CrewAI)
```
User Request → crew/main.py
    ↓
Agents (Researcher, Writer, Checker)
    ↓
shared/mcp_client.py → Memory Server → Tools
```

## Key Design Decisions

### Shared Utilities (`shared/`)
- **Purpose**: Menghindari duplikasi kode antar komponen.
- **Content**: `mcp_client.py` - universal client untuk komunikasi antar MCP server.

### Modular Memory
- `mcp-unified` bertindak sebagai single source of truth untuk konteks proyek yang bisa digunakan oleh berbagai sistem agent.

### Separation of Concerns
- **Sub-Agent System**: Fokus pada penyelesaian tugas teknis yang memerlukan dekomposisi.
- **CrewAI**: Fokus pada kolaborasi tingkat tinggi dan pembuatan dokumen.
- **Memory Server**: Fokus pada penyimpanan dan pengambilan informasi berbasis semantik.

## Technology Stack

### Core
- **Python 3.12+**
- **FastAPI** - MCP server endpoints
- **CrewAI 1.7.2+** - Multi-agent orchestration

### Database
- **PostgreSQL 16** - Long-term memory
- **pgvector** - Vector similarity search

### Infrastructure
- **Bash scripts** - Startup & Automation scripts
- **Docker** - Containerization (optional)

## Maintenance Guidelines

### Updating Documentation
1. Selalu pastikan `docs/ARCHITECTURE.md` sinkron dengan struktur folder aktual.
2. Perbarui diagram Mermaid jika ada perubahan interaksi antar komponen.

### Cleanup
```bash
# Gunakan cleanup script untuk laporanan lama
python scripts/cleanup_old_reports.py --execute --days 7
```

## References

- [MCP Protocol Specification](https://modelcontextprotocol.io/)
- [CrewAI Documentation](https://docs.crewai.com/)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
