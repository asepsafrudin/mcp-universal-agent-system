# Agentic Task Manager (`apps/task-manager/`)

Implementasi Fase 1 dari [Proposal #29](../../docs/09-proposals/29-agentic-task-manager-layer.md).

## Cakupan Fase 1
- **Persistensi Terstruktur (`schema.sql`, `store.py`):** Mendukung PostgreSQL (`tm_goals`, `tm_tasks`, `tm_task_dependencies`, `tm_approval_requests`, `tm_task_events`) dan SQLite (`storage/admin_data/task_manager.db` atau `:memory:`).
- **Idea Capture & Grounding (`grounding.py`, `service.py`):** Menangkap gagasan mentah (`idea`), mengumpulkan konteks dari server modular (`knowledge`, `memory`, `skills`, `decision`), mendekonstruksi menjadi sub-tugas berdependensi, lalu menahan eksekusi di **HITL Approval Gate** (`awaiting_approval`).
- **Integrasi MCP (`servers/orchestrator/tools/task_manager_tools.py`):** Mengekspos `goal_capture`, `goal_plan`, `task_list`, dan `task_approve` melalui `mcp-orchestrator-server`.

## Menjalankan Tes
```bash
/home/aseps/MCP/.venv/bin/python -m pytest apps/task-manager/tests/ -v
```
