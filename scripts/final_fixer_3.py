import py_compile
import re
import os

def replace_in_file(path, old, new):
    if not os.path.exists(path): return
    with open(path, 'r') as f: content = f.read()
    with open(path, 'w') as f: f.write(content.replace(old, new, 1))

# memory_service.py line 21
replace_in_file("services/telegram-bot/services/memory_service.py",
"""class MCPMemoryEntry(TypedDict):
    \"\"\"Memory entry structure.\"\"\"
        Returns:
    \"\"\"""",
"""class MCPMemoryEntry(TypedDict):
    \"\"\"Memory entry structure.\"\"\"
    key: str
    content: str
    metadata: dict""")

# knowledge_service.py line 73
replace_in_file("services/telegram-bot/services/knowledge_service.py",
"""    @property
    def is_available(self) -> bool:
        \"\"\"Check if knowledge service is available.\"\"\"
        Returns:
    \"\"\"
        return self._initialized""",
"""    @property
    def is_available(self) -> bool:
        \"\"\"Check if knowledge service is available.\"\"\"
        return self._initialized""")

# bot_server_sql_focused.py line 786
replace_in_file("services/telegram-bot/legacy/bot_server_sql_focused.py",
"""async def main():
    \"\"\"Main entry point.\"\"\"
        Returns:
    \"\"\"""",
"""async def main():
    \"\"\"Main entry point.\"\"\"""")

# config/settings.py line 31
replace_in_file("services/telegram-bot/config/settings.py",
"""    def from_env(cls) -> "WebhookConfig":
        \"\"\"Load webhook config from environment.\"\"\"
        Returns:
    \"\"\"""",
"""    @classmethod
    def from_env(cls) -> "WebhookConfig":
        \"\"\"Load webhook config from environment.\"\"\"""")

# middleware/rate_limit.py line 114
replace_in_file("services/telegram-bot/middleware/rate_limit.py",
"""    def get_user_stats(self, user_id: int) -> dict:
        \"\"\"Get rate limit stats untuk user.\"\"\"
        Returns:
    \"\"\"""",
"""    def get_user_stats(self, user_id: int) -> dict:
        \"\"\"Get rate limit stats untuk user.\"\"\"""")

# core/ai_providers.py line 329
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

# core/config.py line 26
replace_in_file("services/telegram-bot/core/config.py",
"""    def from_env(cls) -> "TelegramConfig":
        \"\"\"Load configuration from environment variables.\"\"\"
        Returns:
    \"\"\"""",
"""    @classmethod
    def from_env(cls) -> "TelegramConfig":
        \"\"\"Load configuration from environment variables.\"\"\"""")

# core/client.py line 67
replace_in_file("services/telegram-bot/core/client.py",
"""            except ImportError:
                logger.warning("⚠️ shared.mcp_client not available, running in standalone mode")
                self._available = False
        Returns:

        except Exception as e:""",
"""            except ImportError:
                logger.warning("⚠️ shared.mcp_client not available, running in standalone mode")
                self._available = False
                
        except Exception as e:""")

# bot_server_old.py line 112
replace_in_file("services/telegram-bot/bot_server_old.py",
"""class TelegramConfig:
    \"\"\"Configuration for Telegram Bot.\"\"\"
        Returns:
    \"\"\"""",
"""class TelegramConfig:
    \"\"\"Configuration for Telegram Bot.\"\"\"""")

