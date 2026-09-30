import re
import json

html_path = "/mnt/c/Users/aseps/Downloads/matriks_komparasi_dan_evaluasi_lampiran_uu23.html"
json_path = "/home/aseps/MCP/storage/reports/matriks_komparasi_lampiran_uu23.json"

with open(html_path, "r", encoding="utf-8") as f:
    html = f.read()

# We need to find rows in the html where it says:
# <td><strong>Daerah Provinsi</strong></td>
# <td>...</td>
# <td>...</td>
# And replace the second <td> with the full text from the JSON.
# This is complex to do robustly with regex, better to use BeautifulSoup.
