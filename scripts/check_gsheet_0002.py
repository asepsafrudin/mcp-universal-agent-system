import pandas as pd
SHEET_ID = "1gV_c93s_6zVp0nKqH5wO1pZIfVn3rW0v2kP3Xk5_gQw"
SHEET_NAME_SURAT_MASUK = "Surat Masuk"
url_surat_masuk = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq?tqx=out:csv&sheet={SHEET_NAME_SURAT_MASUK}"
df = pd.read_csv(url_surat_masuk)

# Temukan 0002/L
for idx, row in df.iterrows():
    k = str(row.get('Kode', '')).strip().upper()
    if k == '0002/L':
        print(f"--- Surat Masuk ---")
        for col in df.columns:
            print(f"{col}: {row[col]}")

print("\n--- Dispo Dirjen ---")
url_dirjen = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq?tqx=out:csv&sheet=Dispo Dirjen"
df_d = pd.read_csv(url_dirjen)
for idx, row in df_d.iterrows():
    k = str(row.get('Kode', '')).strip().upper()
    if k == '0002/L':
        for col in df_d.columns:
            print(f"{col}: {row[col]}")

