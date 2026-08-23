def replace_in_file(path, old, new):
    with open(path, 'r') as f: content = f.read()
    with open(path, 'w') as f: f.write(content.replace(old, new, 1))

# knowledge_service.py: line 73 invalid syntax. Probably line 68 didn't have """ ?
# Let's just fix the rest using sed or python.
# Actually I will just fix memory_service manually again.
replace_in_file("services/telegram-bot/services/memory_service.py",
"""        Returns:
                        SELECT content, updated_at
                        FROM project_memories
                        WHERE project_name = $1
        Returns:""",
"""                        \"\"\"
                        SELECT content, updated_at
                        FROM project_memories
                        WHERE project_name = $1
                        \"\"\"""")
                        
replace_in_file("services/telegram-bot/services/memory_service.py",
"""        Returns:
                        SELECT key, metadata
                        FROM memories
                        WHERE namespace = 'mcp_tasks'
                        ORDER BY created_at DESC
                        LIMIT 3
        Returns:""",
"""                        \"\"\"
                        SELECT key, metadata
                        FROM memories
                        WHERE namespace = 'mcp_tasks'
                        ORDER BY created_at DESC
                        LIMIT 3
                        \"\"\"""")
                        
replace_in_file("services/telegram-bot/services/memory_service.py",
"""        Returns:
                        SELECT session_id, status, timestamp, data
                        FROM ltm_memory
                        WHERE session_id IN ('mcp_task_sync', 'telegram_bot_activation_2026_03_03')
                        ORDER BY timestamp DESC
                        LIMIT 1
        \"\"\"""",
"""                        \"\"\"
                        SELECT session_id, status, timestamp, data
                        FROM ltm_memory
                        WHERE session_id IN ('mcp_task_sync', 'telegram_bot_activation_2026_03_03')
                        ORDER BY timestamp DESC
                        LIMIT 1
                        \"\"\"""")

replace_in_file("services/telegram-bot/services/memory_service.py",
"""        if not self.mcp or not self.mcp.is_available:
            \"\"\"
        
        try:""",
"""        if not self.mcp or not self.mcp.is_available:
            return False
        
        try:""")

replace_in_file("services/telegram-bot/services/memory_service.py",
"""        except Exception as e:
            logger.error(f"Failed to save bridge message: {e}")
            \"\"\"""",
"""        except Exception as e:
            logger.error(f"Failed to save bridge message: {e}")
            return False""")

replace_in_file("services/telegram-bot/services/memory_service.py",
"""    def _is_cache_valid(self, key: str) -> bool:
        \"\"\"Check if cache entry is still valid.\"\"\"
        if key not in self._cache_timestamp:
        \"\"\"""",
"""    def _is_cache_valid(self, key: str) -> bool:
        \"\"\"Check if cache entry is still valid.\"\"\"
        if key not in self._cache_timestamp:
            return False""")

