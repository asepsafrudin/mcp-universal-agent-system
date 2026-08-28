# TASK-039 OpenHands Runtime Context Snapshot
Generated: `date`

## Environment Variables (Normalized)

### Database
```
POSTGRES_SERVER: localhost
POSTGRES_DB: mcp
POSTGRES_USER: [MASKED]
POSTGRES_PASSWORD: [MASKED]
```

### Cache/Queue
```
REDIS_URL: redis://localhost:6379/0
RABBITMQ_URL: [MASKED] (distributed mode)
```

### Services
```
MCP_API: http://localhost:8000
MCP_SSE: http://localhost:8001
WAHA_API: http://localhost:3000
ADMIN_UI: http://localhost:8000/admin
KNOWLEDGE_ADMIN: http://localhost:8002
```

### Security
```
LOG_LEVEL: INFO
MAX_WORKERS: 4
REQUEST_TIMEOUT: 30s
```

## Service Registry Reference
(See TASK-040 for full service registry)

## Notes
- Secrets dimask untuk keamanan
- Runtime snapshot otomatis untuk OpenHands
- Update via MCP tool: create_runtime_snapshot()
