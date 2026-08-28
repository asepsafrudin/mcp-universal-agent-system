# TASK-043: WhatsApp Auth Unification

## Auth Flow Unified

### Session Management
```
1. QR Auth: whatsapp_get_qr(session=\"default\")
2. Session List: whatsapp_list_chats(session=\"default\")
3. Unified Context: ctx=\"whatsapp-main\", session=\"default\"
```

### Environment Config
```
WAHA_API: http://localhost:3000
SESSION_DEFAULT: default
ENABLE_WHATSAPP: true (from .env)
```

### MCP Tool Usage
```
whatsapp_send_message(ctx=\"agent\", to=\"62812345678\", text=\"Test\")
whatsapp_get_messages(ctx=\"agent\", chat_id=\"group@g.us\", limit=10)
```

### Status
✅ Single session auth unified
✅ Environment vars documented
✅ Tool calls standardized
