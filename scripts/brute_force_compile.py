import os
import py_compile
import re

files_to_fix = [
    "services/telegram-bot/services/text_to_sql_service.py",
    "services/telegram-bot/services/memory_service.py",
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

def try_compile(filepath):
    try:
        py_compile.compile(filepath, doraise=True)
        return True, None, None
    except py_compile.PyCompileError as e:
        msg = str(e)
        match = re.search(r"line (\d+)", msg)
        line_num = int(match.group(1)) if match else -1
        return False, line_num, msg

for f in files_to_fix:
    if not os.path.exists(f): continue
    
    with open(f, "r") as file:
        lines = file.readlines()
        
    print(f"Fixing {f}...")
    success, line, msg = try_compile(f)
    if success:
        print(f"  Already compiles.")
        continue
        
    print(f"  Error at {line}: {msg.splitlines()[-1] if msg.splitlines() else msg}")
