import re

with open('src/document_management/telegram/bot.py', 'r') as f:
    content = f.read()

# Fix cmd_sync user_id
content = content.replace(
    'user_id = update.effective_user.id',
    'if not update.effective_user: return\n        user_id = update.effective_user.id'
)

# Fix file_size in handle_document
content = content.replace(
    'if document.file_size > 50 * 1024 * 1024:',
    'if (document.file_size or 0) > 50 * 1024 * 1024:'
)

# Fix file_name lower
content = content.replace(
    'file_name = document.file_name.lower()',
    'if not document.file_name:\n            await update.message.reply_text("❌ Dokumen tidak memiliki nama file")\n            return\n        file_name = document.file_name.lower()'
)

# Fix add_document payload
content = content.replace(
    'file_name=document.file_name,',
    'file_name=document.file_name or "unknown",'
)
content = content.replace(
    'file_size=document.file_size,',
    'file_size=document.file_size or 0,'
)
content = content.replace(
    'mime_type=document.mime_type,',
    'mime_type=document.mime_type or "application/octet-stream",'
)

# Fix query.data in handle_callback
content = content.replace(
    'if query.data.startswith("doc_"):',
    'if query.data and query.data.startswith("doc_"):'
)

with open('src/document_management/telegram/bot.py', 'w') as f:
    f.write(content)
