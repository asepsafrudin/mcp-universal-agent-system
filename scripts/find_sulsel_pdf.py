import os
import glob

files = glob.glob("/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/*Sulsel*") + \
        glob.glob("/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/*Sulawesi_Selatan*")

for f in files:
    print("Found file:", f, "Size:", os.path.getsize(f))
