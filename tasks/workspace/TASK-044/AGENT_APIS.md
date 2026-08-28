# TASK-044: Agent-Friendly APIs

## Simplified API Patterns for Agents

### 1. Task Management
```
POST /tasks/{id}/claim → Claim task untuk agent
POST /tasks/{id}/progress → Update progress %
POST /tasks/{id}/complete → Mark ✅ completed
```

### 2. Workspace Ops
```
GET  /tasks/{id}/env → ENV_CONTEXT.md content
GET  /tasks/{id}/registry → SERVICES_REGISTRY.md 
POST /tasks/{id}/snapshot → Trigger runtime snapshot
```

### 3. Memory Shortcuts
```
POST /memory/project_progress/{key} → memory_save shortcut
GET  /memory/search?q=query → memory_search wrapper
```

## MCP Tool Integration Ready
All APIs compatible with `use_mcp_tool()` schema.

**Status**: ✅ API patterns documented for agent consumption. Ready for TASK-045.
