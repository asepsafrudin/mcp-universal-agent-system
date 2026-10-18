import sys
sys.path.insert(0, "/home/aseps/MCP/.venv/lib/python3.12/site-packages")
from test_sulsel_bt_build import stitched_bt

for idx, b in enumerate(stitched_bt[:25]):
    p_info = f"P{b['start_page']}" if b['start_page'] == b['end_page'] else f"P{b['start_page']}-P{b['end_page']}"
    sub_title = b['sub'].split('\n')[0][:45]
    has_usulan = "ADA USULAN" if (b['prob'] or b['rek']) else "JUDUL/HEADER"
    print(f"[{idx+1:02d}] ({p_info}) {sub_title} -> {has_usulan}")
