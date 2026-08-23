def replace_in_file(path, old, new):
    with open(path, 'r') as f: content = f.read()
    with open(path, 'w') as f: f.write(content.replace(old, new))

# 1. bot.py: delete the extra try:
replace_in_file("services/telegram-bot/bot.py", 
"""                    LIMIT 20
                \"\"\"
            try:
                
                results = []""",
"""                    LIMIT 20
                \"\"\"
                
                results = []""")

# 2. knowledge_service.py: line 50 was `    """self.rag_engine = None"""`
replace_in_file("services/telegram-bot/services/knowledge_service.py",
"""    def __init__(self):
    \"\"\"self.rag_engine = None\"\"\"
        self.db_pool = None""",
"""    def __init__(self):
        self.rag_engine = None
        self.db_pool = None""")

# 3. bot_server_sql_focused.py: line 266 is `        """` -> `        try:`
replace_in_file("services/telegram-bot/legacy/bot_server_sql_focused.py",
"""        \"\"\"
            # Query untuk mendapatkan daftar tabel""",
"""        try:
            # Query untuk mendapatkan daftar tabel""")

# 4. config/settings.py: line 29 is `    """\n    def from_env(cls)` -> just `\n    def from_env(cls)`
replace_in_file("services/telegram-bot/config/settings.py",
"""    secret_token: Optional[str] = None

    \"\"\"
    def from_env(cls) -> "WebhookConfig":""",
"""    secret_token: Optional[str] = None

    @classmethod
    def from_env(cls) -> "WebhookConfig":""")

# 5. file_storage.py: 128 `"""Get all messages (for debugging)."""` -> line 125 was `        """` -> `            return False`
replace_in_file("services/telegram-bot/file_storage.py",
"""            print(f"❌ Error marking as responded: {e}")
        \"\"\"

    def get_all_messages(self) -> List[Dict]:""",
"""            print(f"❌ Error marking as responded: {e}")
            return False

    def get_all_messages(self) -> List[Dict]:""")

# 6. utils/formatters.py: line 100 `        """\n        if not text:` -> wait, formatters.py line 100 unterminated string!
# Let's fix formatters.py properly if I can't guess it. Wait, line 100 is closed, so maybe line 96 docstring wasn't opened?
# Let's just fix it by replacing the first """ with something else, wait...

