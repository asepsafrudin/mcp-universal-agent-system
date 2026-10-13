# LTM: MCP Unified Service — Import Fix Session (2026-05-20 s/d 2026-05-21)

## Status Terakhir (2026-05-21 14:38 WIB)
- **Status:** **SUCCESS** ✅ - Layanan `mcp-unified.service` berjalan tanpa warning atau error import.
- Seluruh plugin, termasuk `correspondence_tools.py`, `antigravity_ledger`, `token_controller`, `virtual_queue`, dan `anomaly_analyzer` dapat dimuat secara mulus.

## Root Cause yang Ditemukan
1. **Editable Package Path Shadowing**: Instalasi pip editable (`mcp-unified` di `/home/aseps/MCP/mcp-unified`) membayangi modul di bawah `/home/aseps/MCP/core/mcp-unified` karena berkas `.pth` bawaan virtual environment.
2. **Hardcoded sys.path inserts**: Ada module (misalnya `ai_semantic_analyzer.py` dan `performance_optimization.py`) yang melakukan `sys.path.insert(0, '/home/aseps/MCP/mcp-unified')` secara langsung di module-level, sehingga meracuni `sys.path` kembali saat proses *discovery* melintasi module tersebut.
3. **Missing Package Init Files**: Kurangnya berkas `__init__.py` di beberapa folder krusial (`plugins/tools/`, `legacy_korespondensi_integration/`, `skills/monitoring/`, dll.) yang mencegah import sub-modul yang valid ketika berada di lingkungan systemd.

## Perbaikan yang Dilakukan
| File / Aksi | Deskripsi Perubahan |
|------|-----------|
| `skills/monitoring/__init__.py`, dkk. | Membuat berkas `__init__.py` baru di 6 folder internal agar dikenali sebagai modul Python yang valid. |
| `services/correspondence_dashboard.py` | Memperbaiki pencarian `PROJECT_ROOT` agar relatif dinamis terhadap `__file__`. |
| `orchestration/antigravity_ledger.py` | Menambahkan dynamic path setup berbasis `Path(__file__).resolve().parents[1]`. |
| `execution/tool_executor.py` | Optimasi graceful fallback untuk module import yang rentan. |
| `plugins/oh_integration/orchestrator.py` | Menambahkan path dynamic setup untuk modern OpenHands SDK. |
| `plugins/tools/correspondence_tools.py` | Koreksi dynamic path resolution agar tidak bergantung pada static path absolute. |
| `execution/discovery.py` | Melakukan pembersihan/eviksi otomatis terhadap path yang membayangi (`/home/aseps/MCP/mcp-unified`) dan menginjeksi project root dinamis sebelum memuat plugin. |
| `mcp_server_sse.py` | Menambahkan sys.path sanitasi di level entry point untuk membuang folder shadow dari `sys.path` secara proaktif. |
| `ai_semantic_analyzer.py` | Mengganti hardcoded path insertion dengan dynamic resolution, serta memperbaiki missing `sys` & `Path` imports. |
| `performance_optimization.py` | Mengganti hardcoded path insertion dengan dynamic resolution. |

## Hasil Verifikasi Terakhir (Journalctl logs)
```text
May 21 14:37:55 Desktop-Dokin-2025 mcp-unified[382350]: {"event": "Discovery completed: 8 plugins loaded from /home/aseps/MCP/core/mcp-unified/execution/../plugins", "level": "info", "timestamp": "2026-05-21T07:37:55.647337Z"}
May 21 14:37:55 Desktop-Dokin-2025 mcp-unified[382350]: {"event": "Discovery completed: 7 plugins loaded from /home/aseps/MCP/core/mcp-unified/execution/../execution/tools", "level": "info", "timestamp": "2026-05-21T07:37:55.698249Z"}
May 21 14:37:55 Desktop-Dokin-2025 mcp-unified[382350]: {"event": "Discovery completed: 4 plugins loaded from /home/aseps/MCP/core/mcp-unified/execution/../memory", "level": "info", "timestamp": "2026-05-21T07:37:55.893547Z"}
May 21 14:37:55 Desktop-Dokin-2025 mcp-unified[382350]: {"event": "Discovery completed: 4 plugins loaded from /home/aseps/MCP/core/mcp-unified/execution/../intelligence", "level": "info", "timestamp": "2026-05-21T07:37:55.971610Z"}
May 21 14:37:55 Desktop-Dokin-2025 mcp-unified[382350]: {"event": "Discovery completed: 1 plugins loaded from /home/aseps/MCP/core/mcp-unified/execution/../messaging", "level": "info", "timestamp": "2026-05-21T07:37:55.995805Z"}
May 21 14:37:56 Desktop-Dokin-2025 mcp-unified[382350]: {"event": "Discovery completed: 14 plugins loaded from /home/aseps/MCP/core/mcp-unified/execution/../execution", "level": "info", "timestamp": "2026-05-21T07:37:56.008082Z"}
May 21 14:37:56 Desktop-Dokin-2025 mcp-unified[382350]: 2026-05-21 14:37:56,008 [INFO] mcp-unified-bootstrap: Local plugins discovery completed
May 21 14:37:56 Desktop-Dokin-2025 mcp-unified[382350]: 2026-05-21 14:37:56,008 [INFO] mcp-unified-sse: Bootstrap finished successfully
```

## Catatan Teknis
- PYTHONPATH dari `.env`: `.:/home/aseps/MCP/services/serena/src:/home/aseps/MCP:/home/aseps/MCP/korespondensi-server:/home/aseps/MCP/core/mcp-unified`
- WorkingDirectory systemd: `/home/aseps/MCP/core/mcp-unified`
- Python venv: `/home/aseps/MCP/.venv/bin/python3`
- Service unit: `/etc/systemd/system/mcp-unified.service`
