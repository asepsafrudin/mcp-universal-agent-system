import sys
from pathlib import Path
sys.path.insert(0, '/home/aseps/MCP')
sys.path.insert(0, '/home/aseps/MCP/core/mcp-unified')

from agents.profiles.legal.processors.document_ingestion import ingest_legal_document

img_path = '/home/aseps/MCP/storage/admin_data/incoming_docs/1788406072066_img_1788406072066.jpg'
res = ingest_legal_document(img_path)
print('Success:', res.get('success'))
print('Method:', res.get('method'))
print('Character Count:', res.get('character_count'))
print('Preview:\n', res.get('extracted_text')[:400])
