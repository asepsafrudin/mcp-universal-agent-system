import re

def r(f, old, new):
    with open(f, 'r') as file: c = file.read()
    if old in c:
        with open(f, 'w') as file: file.write(c.replace(old, new, 1))

# 1. bot.py
r("services/telegram-bot/bot.py", 
  'logger.error(f"❌ Failed to initialize bot: {e}", exc_info=True)\n            """', 
  'logger.error(f"❌ Failed to initialize bot: {e}", exc_info=True)\n            return False')
r("services/telegram-bot/bot.py", 
  'ORDER BY processed_at ASC\n                    LIMIT 20\n            try:', 
  'ORDER BY processed_at ASC\n                    LIMIT 20\n                """\n            try:')
r("services/telegram-bot/bot.py", 
  '            """\n                # Execute tool to generate final letter', 
  '            try:\n                # Execute tool to generate final letter')

# 2. mcp_integration.py
r("services/telegram-bot/core/mcp_integration.py",
  '        if not self.is_available:\n        """',
  '        if not self.is_available:\n            return False')

# 3. bot_server_sql_focused.py
r("services/telegram-bot/legacy/bot_server_sql_focused.py",
  '        """\n            # Query untuk mendapatkan daftar tabel',
  '        try:\n            # Query untuk mendapatkan daftar tabel')

# 4. file_storage.py
r("services/telegram-bot/file_storage.py",
  '            print(f"❌ Error saving message: {e}")\n        """',
  '            print(f"❌ Error saving message: {e}")\n            return False')

# 5. knowledge_service.py
r("services/telegram-bot/services/knowledge_service.py",
  'class KnowledgeService:\n    Service untuk',
  'class KnowledgeService:\n    """\n    Service untuk')

