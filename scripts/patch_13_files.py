import os

def replace_in_file(path, old, new):
    if not os.path.exists(path): return
    with open(path, 'r') as f: content = f.read()
    with open(path, 'w') as f: f.write(content.replace(old, new, 1))

# 1. memory_service.py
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

# 2. knowledge_service.py
replace_in_file("services/telegram-bot/services/knowledge_service.py",
"""class KnowledgeService:
    Service untuk""",
"""class KnowledgeService:
    \"\"\"Service untuk""")

# 3. bot_server_sql_focused.py
replace_in_file("services/telegram-bot/legacy/bot_server_sql_focused.py",
"""        \"\"\"
            # Query untuk mendapatkan daftar tabel""",
"""        try:
            # Query untuk mendapatkan daftar tabel""")

# 4. config/settings.py
replace_in_file("services/telegram-bot/config/settings.py",
"""    def is_admin(self, user_id: int) -> bool:
        \"\"\"Check if user is admin.\"\"\"
        return user_id in self.security.admin_users""",
"""    def is_admin(self, user_id: int) -> bool:
        return user_id in self.security.admin_users""")

# 5. middleware/rate_limit.py
replace_in_file("services/telegram-bot/middleware/rate_limit.py",
"""    def get_user_stats(self, user_id: int) -> dict:
        \"\"\"Get rate limit stats untuk user.\"\"\"
        entry = self._user_limits.get(user_id)""",
"""    def get_user_stats(self, user_id: int) -> dict:
        entry = self._user_limits.get(user_id)""")

# 6. core/ai_providers.py
replace_in_file("services/telegram-bot/core/ai_providers.py",
"""        Flow:
        1. Try Ollama (local) with 35s timeout
        2. If fail/timeout, fallback to Groq/Gemini API

        Args:
            question: Natural language question
            schema: Database schema
            context: Additional context
            history: Chat history

        Returns:
            Tuple[success, generated_sql, ai_thinking]
    \"\"\"
        Returns:
    \"\"\"""",
"""        Flow:
        1. Try Ollama (local) with 35s timeout
        2. If fail/timeout, fallback to Groq/Gemini API

        Args:
            question: Natural language question
            schema: Database schema
            context: Additional context
            history: Chat history

        Returns:
            Tuple[success, generated_sql, ai_thinking]
        \"\"\"""")

# 7. core/config.py
replace_in_file("services/telegram-bot/core/config.py",
"""    def from_env(cls) -> "TelegramConfig":
        \"\"\"Load configuration from environment variables.\"\"\"
        load_runtime_secrets()""",
"""    @classmethod
    def from_env(cls) -> "TelegramConfig":
        load_runtime_secrets()""")

# 8. core/client.py
replace_in_file("services/telegram-bot/core/client.py",
"""    def process_document(
        self,
        document_path: str,
        document_type: str,
        context: Optional[Dict[str, Any]] = None
    ) -> MCPResponse:
        \"\"\"Process document melalui MCP.\"\"\"
        if not self._available:""",
"""    def process_document(
        self,
        document_path: str,
        document_type: str,
        context: Optional[Dict[str, Any]] = None
    ) -> MCPResponse:
        if not self._available:""")

# 9. bot_server_old.py
replace_in_file("services/telegram-bot/bot_server_old.py",
"""class TelegramConfig:
    \"\"\"Configuration for Telegram Bot.\"\"\"
    bot_token: str""",
"""class TelegramConfig:
    bot_token: str""")

