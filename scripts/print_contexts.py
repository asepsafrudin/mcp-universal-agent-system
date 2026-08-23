import py_compile
import re
import sys

files = [
    "services/telegram-bot/bot.py",
    "services/telegram-bot/services/daily_report_service.py",
    "services/telegram-bot/services/knowledge_service.py",
    "services/telegram-bot/legacy/bot_server_sql_focused.py",
    "services/telegram-bot/config/settings.py",
    "services/telegram-bot/file_storage.py",
    "services/telegram-bot/utils/formatters.py",
    "services/telegram-bot/middleware/rate_limit.py",
    "services/telegram-bot/workers/queue.py",
    "services/telegram-bot/workers/base.py",
    "services/telegram-bot/core/mcp_integration.py",
    "services/telegram-bot/core/ai_providers.py",
    "services/telegram-bot/core/config.py",
    "services/telegram-bot/core/client.py",
    "services/telegram-bot/bot_server_old.py",
]

for f in files:
    try:
        py_compile.compile(f, doraise=True)
    except py_compile.PyCompileError as e:
        msg = str(e)
        match = re.search(r"line (\d+)", msg)
        if match:
            line = int(match.group(1))
            print(f"\n--- {f} ERROR AT LINE {line} ---")
            with open(f, "r") as file:
                lines = file.readlines()
            start = max(0, line - 5)
            end = min(len(lines), line + 5)
            for i in range(start, end):
                prefix = ">> " if i + 1 == line else "   "
                print(f"{prefix}{i+1}: {lines[i].rstrip()}")
