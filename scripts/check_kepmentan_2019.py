import pypdf
import re

pdf_path = '/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/2019-Kepmentan Nomor 03_KPTS_SM.200_I_05_2019.pdf'

reader = pypdf.PdfReader(pdf_path)
print(f"Total Pages: {len(reader.pages)}")

full_text = ""
for idx, page in enumerate(reader.pages):
    text = page.extract_text() or ""
    full_text += f"\n--- PAGE {idx+1} ---\n" + text

# Save raw text to storage/raw_documents for reference
with open('/home/aseps/MCP/storage/raw_documents/2019_Kepmentan_03_text.txt', 'w', encoding='utf-8') as f:
    f.write(full_text)

print("Text length:", len(full_text))

# Search for keywords
keywords = ['videotron', 'drone', 'seeder', 'keamanan', 'laptop', 'notebook', 'multimedia', 'bpp', 'sarana', 'prasarana']
results = {}

for kw in keywords:
    matches = []
    for line_num, line in enumerate(full_text.splitlines()):
        if re.search(r'\b' + re.escape(kw) + r'\b', line, re.IGNORECASE):
            matches.append((line_num, line.strip()))
    results[kw] = matches

print("\n=== SEARCH SUMMARY ===")
for kw, matches in results.items():
    print(f"Keyword '{kw}': {len(matches)} matches")
    if matches and kw in ['videotron', 'drone', 'seeder', 'keamanan', 'laptop', 'notebook', 'multimedia']:
        for m in matches[:10]:
            print(f"   [L{m[0]}]: {m[1]}")

# First 1000 characters to see title
print("\n=== FIRST 1000 CHARACTERS ===")
print(full_text[:1000])
