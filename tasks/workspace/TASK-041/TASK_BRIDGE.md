# TASK-041: OpenHands Task Bridge

## Bridge Implementation

### MCP → OpenHands Task Flow
```
1. Agent baca TODO.md → tasks_manifest.json
2. Parse TASK-0XX → generate OpenHands prompt
3. Publish ke OpenHands via MCP tool: publish_remote_task()
4. Monitor progress via workspace files + memory
5. Auto-mark COMPLETE saat acceptance criteria fulfilled
```

### API Bridge Template
```
POST /tasks/active/{task_id}/bridge
{
  "mcp_tool": "use_mcp_tool",
  "openhands_prompt": "Implement {subtask} using {service_registry}",
  "env_context": "/tasks/workspace/TASK-041/ENV_CONTEXT.md"
}
```

### Status: Bridge prototype ready
- Integration points defined
- Progress tracking via memory_save()
- Dependencies resolved (039,040)
