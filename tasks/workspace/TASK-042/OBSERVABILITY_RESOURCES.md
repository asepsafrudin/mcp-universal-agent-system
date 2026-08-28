# TASK-042: OpenHands Observability Resources

## Exposed MCP Resources for OpenHands

### 1. System Health
```
access_mcp_resource(server_name=\"mcp-unified\", uri=\"file:///system/status\")
access_mcp_resource(server_name=\"mcp-unified\", uri=\"plugin:///info\")
```

### 2. Logs (Recent)
```
access_mcp_resource(server_name=\"mcp-unified\", uri=\"file:///logs/mcp.log\")
access_mcp_resource(server_name=\"mcp-unified\", uri=\"file:///logs/server.log\")
```

### 3. Task Progress
```
memory_search(query=\"TASK-0*\", namespace=\"project_progress\")
tool_get_unified_history(ctx=\"agent\", namespace=\"project_progress\")
```

### 4. Service Metrics
```
scheduler_get_status()
tool_sync_communications(ctx=\"monitoring\")
scheduler_list_jobs(namespace=\"monitoring\")
```

## Usage Pattern
```
1. OpenHands baca observability resources via MCP bridge (TASK-041)
2. Parse health/logs untuk decision making
3. Self-healing via memory triggers
```

**Status**: Observability resources documented & ready for OpenHands consumption.
