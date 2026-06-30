import csv
import urllib.request
import io

url = "https://docs.google.com/spreadsheets/d/1gV_c93s_6zVp0nKqH5wO1pZIfVn3rW0v2kP3Xk5_gQw/gviz/tq?tqx=out:csv&sheet=Surat%20Masuk"
req = urllib.request.Request(url)
with urllib.request.urlopen(req) as response:
    content = response.read().decode('utf-8')

reader = csv.reader(io.StringIO(content))
header = next(reader)
for row in reader:
    if len(row) > 8 and "0002/L" in row[8].upper():
        for i, val in enumerate(row):
            col_name = header[i] if i < len(header) else f"Col_{i}"
            print(f"{col_name}: {val}")

