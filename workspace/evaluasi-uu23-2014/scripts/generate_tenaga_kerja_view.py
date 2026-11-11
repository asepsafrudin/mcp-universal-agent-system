#!/usr/bin/env python3
"""
Generator Tampilan Baru Himpunan Usulan Lampiran Urusan Bidang Tenaga Kerja (Huruf G)
Revisi UU No. 23 Tahun 2014 tentang Pemerintahan Daerah
"""

import os
import json
import html

WORKSPACE_DIR = "/home/aseps/MCP/workspace/evaluasi-uu23-2014"
BASELINE_PATH = os.path.join(WORKSPACE_DIR, "inputs/baseline/matriks_komparasi_lampiran_uu23.json")
MASTER_PATH = os.path.join(WORKSPACE_DIR, "inputs/master/sarmak_master_atomik.jsonl")
OUT_HTML_PATH = os.path.join(WORKSPACE_DIR, "storage/reports/usulan_lampiran_tenaga_kerja_view.html")

def load_data():
    # Load Baseline
    with open(BASELINE_PATH, "r", encoding="utf-8") as f:
        baseline_all = json.load(f)
    
    baseline_naker = None
    for item in baseline_all.get("data_komparasi", []):
        if item.get("nama_bidang") == "TENAGA KERJA":
            baseline_naker = item
            break
            
    # Load Master Atomik
    records = []
    with open(MASTER_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
                
    # Filter Naker Records
    naker_records = []
    for r in records:
        bu = str(r.get("bidang_urusan", "")).lower()
        su = str(r.get("sub_urusan", "") or r.get("sub_bidang_urusan", "")).lower()
        ai = str(r.get("asal_instansi", "")).lower()
        pm = str(r.get("pokok_masalah", "")).lower()
        un = str(r.get("usulan_norma_baru", "")).lower()
        
        is_naker = False
        if "tenaga kerja" in bu or "ketenagakerjaan" in bu:
            is_naker = True
        elif any(k in su for k in ["tenaga kerja", "ketenagakerjaan", "pelatihan kerja", "penempatan tenaga", "hubungan industrial", "pengawasan ketenagakerjaan"]):
            is_naker = True
        elif any(k in ai for k in ["kemnaker", "kementerian ketenagakerjaan", "pekerja migran"]):
            is_naker = True
        elif any(k in pm for k in ["rptka", "k3", "pengawas ketenagakerjaan", "penempatan tki", "pasar kerja"]):
            if r.get("target_uu23") in ["LAMPIRAN_URUSAN", "KAJIAN_NARATIF"]:
                is_naker = True
                
        # Exclude other non-related domains
        if is_naker and any(x in bu for x in ["kelautan", "pangan", "perhubungan"]) and not any(x in pm for x in ["tenaga kerja", "k3", "pekerja"]):
            is_naker = False
            
        if is_naker:
            naker_records.append(r)
            
    return baseline_naker, naker_records

def build_html(baseline_naker, naker_records):
    # Stats
    total_usulan = len(naker_records)
    instansi_list = sorted(list(set(r.get("asal_instansi") for r in naker_records if r.get("asal_instansi"))))
    
    kl_count = sum(1 for r in naker_records if "Kementerian" in str(r.get("asal_instansi")) or "Badan" in str(r.get("asal_instansi")))
    prov_count = sum(1 for r in naker_records if "Provinsi" in str(r.get("asal_instansi")))
    kab_count = sum(1 for r in naker_records if any(k in str(r.get("asal_instansi")) for k in ["Kabupaten", "Kota"]))
    
    # JSON embedded for client-side search & filtering
    records_json = json.dumps(naker_records, ensure_ascii=False)
    baseline_json = json.dumps(baseline_naker, ensure_ascii=False)
    
    html_content = f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kompilasi Usulan Revisi Lampiran Bidang Tenaga Kerja (Huruf G) — UU 23/2014</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">
<style>
  :root {{
    --bg: #0b1120;
    --surface: #0f172a;
    --surface-card: #1e293b;
    --surface-hover: #334155;
    --line: #334155;
    --line-subtle: #1e293b;
    --text-primary: #f8fafc;
    --text-secondary: #94a3b8;
    --text-muted: #64748b;
    --brand-blue: #38bdf8;
    --brand-blue-dark: #0284c7;
    --brand-teal: #2dd4bf;
    --brand-indigo: #818cf8;
    --brand-emerald: #34d399;
    --brand-amber: #fbbf24;
    --brand-rose: #f43f5e;
    --radius-sm: 6px;
    --radius-md: 10px;
    --radius-lg: 14px;
    --radius-full: 9999px;
    --shadow-sm: 0 1px 2px 0 rgba(0, 0, 0, 0.05);
    --shadow-md: 0 4px 6px -1px rgba(0, 0, 0, 0.2), 0 2px 4px -2px rgba(0, 0, 0, 0.2);
    --shadow-lg: 0 10px 15px -3px rgba(0, 0, 0, 0.3), 0 4px 6px -4px rgba(0, 0, 0, 0.3);
  }}

  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  
  body {{
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    background-color: var(--bg);
    color: var(--text-primary);
    line-height: 1.6;
    font-size: 14px;
    -webkit-font-smoothing: antialiased;
  }}

  /* Top Navigation */
  header.navbar {{
    position: sticky;
    top: 0;
    z-index: 50;
    background: rgba(15, 23, 42, 0.88);
    backdrop-filter: blur(12px);
    border-bottom: 1px solid var(--line);
    padding: 12px 24px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
  }}

  .nav-left {{
    display: flex;
    align-items: center;
    gap: 12px;
  }}

  .badge-tag {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 10px;
    border-radius: var(--radius-full);
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.5px;
    text-transform: uppercase;
  }}

  .badge-tag.blue {{ background: rgba(56, 189, 248, 0.12); color: var(--brand-blue); border: 1px solid rgba(56, 189, 248, 0.3); }}
  .badge-tag.teal {{ background: rgba(45, 212, 191, 0.12); color: var(--brand-teal); border: 1px solid rgba(45, 212, 191, 0.3); }}
  .badge-tag.amber {{ background: rgba(251, 191, 36, 0.12); color: var(--brand-amber); border: 1px solid rgba(251, 191, 36, 0.3); }}
  .badge-tag.purple {{ background: rgba(129, 140, 248, 0.12); color: var(--brand-indigo); border: 1px solid rgba(129, 140, 248, 0.3); }}

  .nav-title h1 {{
    font-size: 16px;
    font-weight: 700;
    color: var(--text-primary);
    display: flex;
    align-items: center;
    gap: 8px;
  }}

  .nav-title p {{
    font-size: 12px;
    color: var(--text-muted);
  }}

  .nav-actions {{
    display: flex;
    align-items: center;
    gap: 10px;
  }}

  button.btn {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 8px 14px;
    border-radius: var(--radius-md);
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.2s ease;
    border: 1px solid transparent;
  }}

  button.btn-primary {{
    background: var(--brand-blue);
    color: #04101e;
  }}
  button.btn-primary:hover {{
    background: #7dd3fc;
    box-shadow: 0 0 16px rgba(56, 189, 248, 0.4);
  }}

  button.btn-outline {{
    background: var(--surface-card);
    border-color: var(--line);
    color: var(--text-primary);
  }}
  button.btn-outline:hover {{
    background: var(--surface-hover);
    border-color: var(--text-muted);
  }}

  /* Layout Container */
  .container {{
    max-width: 1540px;
    margin: 0 auto;
    padding: 24px;
  }}

  /* Hero & KPI Metrics */
  .hero-panel {{
    background: linear-gradient(135deg, rgba(30, 41, 59, 0.7) 0%, rgba(15, 23, 42, 0.9) 100%);
    border: 1px solid var(--line);
    border-radius: var(--radius-lg);
    padding: 24px;
    margin-bottom: 24px;
    position: relative;
    overflow: hidden;
  }}

  .hero-panel::after {{
    content: '';
    position: absolute;
    top: -50px;
    right: -50px;
    width: 250px;
    height: 250px;
    background: radial-gradient(circle, rgba(56, 189, 248, 0.15) 0%, rgba(56, 189, 248, 0) 70%);
    pointer-events: none;
  }}

  .hero-header {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    flex-wrap: wrap;
    gap: 16px;
    margin-bottom: 20px;
  }}

  .hero-header h2 {{
    font-size: 22px;
    font-weight: 800;
    letter-spacing: -0.5px;
    color: #ffffff;
    margin-bottom: 6px;
  }}

  .hero-header p {{
    color: var(--text-secondary);
    font-size: 13.5px;
    max-width: 860px;
  }}

  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 16px;
    margin-top: 20px;
  }}

  .kpi-card {{
    background: var(--surface-card);
    border: 1px solid var(--line);
    border-radius: var(--radius-md);
    padding: 16px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    transition: transform 0.2s ease, border-color 0.2s ease;
  }}

  .kpi-card:hover {{
    transform: translateY(-2px);
    border-color: var(--brand-blue);
  }}

  .kpi-title {{
    font-size: 12px;
    font-weight: 600;
    color: var(--text-muted);
    text-transform: uppercase;
    letter-spacing: 0.5px;
  }}

  .kpi-value {{
    font-size: 28px;
    font-weight: 800;
    color: #ffffff;
    margin: 8px 0;
    display: flex;
    align-items: baseline;
    gap: 8px;
  }}

  .kpi-value small {{
    font-size: 13px;
    font-weight: 500;
    color: var(--text-secondary);
  }}

  .kpi-footer {{
    font-size: 12px;
    color: var(--brand-teal);
    display: flex;
    align-items: center;
    gap: 6px;
  }}

  /* Filter Controls */
  .filter-bar {{
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--radius-lg);
    padding: 16px;
    margin-bottom: 24px;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }}

  .search-wrapper {{
    position: relative;
    width: 100%;
  }}

  .search-wrapper input {{
    width: 100%;
    background: var(--surface-card);
    border: 1px solid var(--line);
    border-radius: var(--radius-md);
    padding: 12px 16px 12px 42px;
    color: var(--text-primary);
    font-size: 14px;
    outline: none;
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
  }}

  .search-wrapper input:focus {{
    border-color: var(--brand-blue);
    box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.2);
  }}

  .search-wrapper svg {{
    position: absolute;
    left: 14px;
    top: 50%;
    transform: translateY(-50%);
    width: 18px;
    height: 18px;
    color: var(--text-muted);
  }}

  .filter-groups {{
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
  }}

  .filter-group-label {{
    font-size: 12px;
    font-weight: 600;
    color: var(--text-muted);
    text-transform: uppercase;
  }}

  .filter-pills {{
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }}

  .pill-btn {{
    padding: 6px 14px;
    border-radius: var(--radius-full);
    font-size: 12.5px;
    font-weight: 600;
    background: var(--surface-card);
    color: var(--text-secondary);
    border: 1px solid var(--line);
    cursor: pointer;
    transition: all 0.2s ease;
    user-select: none;
  }}

  .pill-btn:hover {{
    color: var(--text-primary);
    border-color: var(--brand-blue);
  }}

  .pill-btn.active {{
    background: var(--brand-blue);
    color: #031525;
    border-color: var(--brand-blue);
    font-weight: 700;
  }}

  /* View Mode Tabs */
  .view-tabs {{
    display: flex;
    align-items: center;
    gap: 8px;
    border-bottom: 1px solid var(--line);
    margin-bottom: 24px;
    padding-bottom: 4px;
  }}

  .tab-item {{
    padding: 10px 18px;
    font-size: 14px;
    font-weight: 600;
    color: var(--text-secondary);
    cursor: pointer;
    border-radius: var(--radius-md) var(--radius-md) 0 0;
    border-bottom: 2px solid transparent;
    transition: all 0.2s ease;
    display: flex;
    align-items: center;
    gap: 8px;
  }}

  .tab-item:hover {{
    color: var(--text-primary);
  }}

  .tab-item.active {{
    color: var(--brand-blue);
    border-bottom-color: var(--brand-blue);
    background: rgba(56, 189, 248, 0.06);
  }}

  .tab-badge {{
    background: var(--surface-hover);
    color: var(--text-primary);
    font-size: 11px;
    padding: 2px 7px;
    border-radius: var(--radius-full);
    font-weight: 700;
  }}

  .tab-item.active .tab-badge {{
    background: var(--brand-blue);
    color: #021727;
  }}

  /* SECTION 1: MATRIKS KOMPARASI 3-TIER */
  .sub-urusan-section {{
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--radius-lg);
    margin-bottom: 28px;
    overflow: hidden;
    box-shadow: var(--shadow-md);
  }}

  .section-header {{
    background: linear-gradient(90deg, #1e293b 0%, #0f172a 100%);
    padding: 16px 20px;
    border-bottom: 1px solid var(--line);
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 12px;
  }}

  .section-title {{
    display: flex;
    align-items: center;
    gap: 12px;
  }}

  .section-num {{
    background: var(--brand-blue);
    color: #041424;
    font-weight: 800;
    font-size: 14px;
    width: 28px;
    height: 28px;
    border-radius: var(--radius-full);
    display: flex;
    align-items: center;
    justify-content: center;
  }}

  .section-title h3 {{
    font-size: 16px;
    font-weight: 700;
    color: #ffffff;
  }}

  .section-badges {{
    display: flex;
    align-items: center;
    gap: 8px;
  }}

  /* Comparison Grid (Pusat - Provinsi - Kab/Kota) */
  .tri-tier-grid {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    divide-x: 1px solid var(--line);
  }}

  .tier-col {{
    padding: 20px;
    border-right: 1px solid var(--line);
  }}
  .tier-col:last-child {{
    border-right: none;
  }}

  .tier-col-header {{
    padding-bottom: 12px;
    margin-bottom: 16px;
    border-bottom: 1px dashed var(--line);
    display: flex;
    align-items: center;
    justify-content: space-between;
  }}

  .tier-name {{
    font-size: 13px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    display: flex;
    align-items: center;
    gap: 8px;
  }}

  .tier-name.pusat {{ color: var(--brand-blue); }}
  .tier-name.provinsi {{ color: var(--brand-emerald); }}
  .tier-name.kabkota {{ color: var(--brand-amber); }}

  /* Content Boxes */
  .baseline-box {{
    background: rgba(15, 23, 42, 0.6);
    border: 1px solid var(--line-subtle);
    border-radius: var(--radius-md);
    padding: 12px 14px;
    margin-bottom: 16px;
  }}

  .box-label {{
    font-size: 11px;
    font-weight: 700;
    color: var(--text-muted);
    text-transform: uppercase;
    margin-bottom: 8px;
    display: flex;
    align-items: center;
    gap: 6px;
  }}

  .clause-list {{
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }}

  .clause-item {{
    font-size: 13px;
    color: #cbd5e1;
    display: flex;
    align-items: flex-start;
    gap: 8px;
  }}

  .clause-item span.huruf {{
    font-family: 'JetBrains Mono', monospace;
    font-weight: 600;
    color: var(--brand-blue);
    min-width: 16px;
  }}

  /* Proposals in Tier */
  .proposal-box {{
    background: rgba(30, 41, 59, 0.85);
    border: 1px solid rgba(45, 212, 191, 0.3);
    border-radius: var(--radius-md);
    padding: 14px;
    margin-bottom: 12px;
    position: relative;
    transition: all 0.2s ease;
  }}

  .proposal-box:hover {{
    border-color: var(--brand-teal);
    box-shadow: 0 0 12px rgba(45, 212, 191, 0.15);
  }}

  .proposal-box.new-sub {{
    border-color: rgba(129, 140, 248, 0.4);
    background: rgba(30, 41, 59, 0.9);
  }}

  .proposal-header {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 10px;
    gap: 8px;
  }}

  .proposal-source {{
    font-size: 12px;
    font-weight: 700;
    color: var(--text-primary);
    display: flex;
    align-items: center;
    gap: 6px;
  }}

  .proposal-body {{
    font-size: 13px;
    color: #f1f5f9;
    margin-bottom: 10px;
    line-height: 1.5;
  }}

  .proposal-body strong {{
    color: var(--brand-teal);
  }}

  .proposal-problem {{
    background: rgba(15, 23, 42, 0.8);
    border-left: 3px solid var(--brand-amber);
    padding: 8px 10px;
    border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
    font-size: 12px;
    color: var(--text-secondary);
    margin-top: 8px;
  }}

  .proposal-problem span.label {{
    color: var(--brand-amber);
    font-weight: 600;
    display: block;
    margin-bottom: 2px;
  }}

  /* SECTION 2: CARD STREAM VIEW */
  .card-stream-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
    gap: 18px;
  }}

  .stream-card {{
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--radius-lg);
    padding: 18px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    box-shadow: var(--shadow-sm);
    transition: all 0.25s ease;
  }}

  .stream-card:hover {{
    transform: translateY(-3px);
    border-color: var(--brand-blue);
    box-shadow: var(--shadow-lg);
  }}

  .stream-card-head {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 10px;
    margin-bottom: 12px;
  }}

  .stream-card-title {{
    font-size: 14px;
    font-weight: 700;
    color: #ffffff;
    line-height: 1.4;
  }}

  .stream-card-meta {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-bottom: 12px;
  }}

  .stream-card-body {{
    font-size: 13px;
    color: var(--text-secondary);
    margin-bottom: 16px;
    flex-grow: 1;
  }}

  .stream-card-problem {{
    background: rgba(15, 23, 42, 0.7);
    border: 1px solid var(--line-subtle);
    border-radius: var(--radius-sm);
    padding: 10px;
    font-size: 12px;
    color: #cbd5e1;
    margin-bottom: 12px;
  }}

  .stream-card-footer {{
    border-top: 1px solid var(--line-subtle);
    padding-top: 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 12px;
  }}

  /* SECTION 3: STRATEGIC CLUSTERS */
  .cluster-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(460px, 1fr));
    gap: 20px;
  }}

  .cluster-card {{
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--radius-lg);
    padding: 22px;
    position: relative;
    overflow: hidden;
  }}

  .cluster-card-header {{
    display: flex;
    align-items: center;
    gap: 12px;
    margin-bottom: 14px;
  }}

  .cluster-icon {{
    width: 40px;
    height: 40px;
    border-radius: var(--radius-md);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 20px;
  }}

  .cluster-icon.teal {{ background: rgba(45, 212, 191, 0.15); color: var(--brand-teal); }}
  .cluster-icon.amber {{ background: rgba(251, 191, 36, 0.15); color: var(--brand-amber); }}
  .cluster-icon.blue {{ background: rgba(56, 189, 248, 0.15); color: var(--brand-blue); }}
  .cluster-icon.purple {{ background: rgba(129, 140, 248, 0.15); color: var(--brand-indigo); }}

  .cluster-title h4 {{
    font-size: 16px;
    font-weight: 700;
    color: #ffffff;
  }}

  .cluster-title p {{
    font-size: 12px;
    color: var(--text-muted);
  }}

  .cluster-body {{
    font-size: 13.5px;
    color: var(--text-secondary);
    line-height: 1.6;
    margin-bottom: 16px;
  }}

  .cluster-recs {{
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }}

  .cluster-recs li {{
    background: var(--surface-card);
    border-left: 3px solid var(--brand-blue);
    padding: 10px 14px;
    border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
    font-size: 12.5px;
    color: #e2e8f0;
  }}

  /* Modal Drawer */
  .modal-backdrop {{
    position: fixed;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background: rgba(0, 0, 0, 0.75);
    backdrop-filter: blur(4px);
    z-index: 100;
    display: none;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }}

  .modal-backdrop.active {{
    display: flex;
  }}

  .modal-box {{
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--radius-lg);
    width: 100%;
    max-width: 800px;
    max-height: 90vh;
    overflow-y: auto;
    padding: 24px;
    position: relative;
    box-shadow: var(--shadow-lg);
  }}

  .modal-close {{
    position: absolute;
    top: 18px;
    right: 18px;
    background: var(--surface-card);
    border: 1px solid var(--line);
    color: var(--text-muted);
    width: 32px;
    height: 32px;
    border-radius: var(--radius-full);
    display: flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    font-size: 16px;
  }}

  .modal-close:hover {{
    color: var(--text-primary);
    background: var(--surface-hover);
  }}

  /* Utilities */
  .empty-state {{
    text-align: center;
    padding: 48px 24px;
    color: var(--text-muted);
    font-size: 14px;
  }}

  @media (max-width: 1024px) {{
    .tri-tier-grid {{
      grid-template-columns: 1fr;
      divide-x: none;
    }}
    .tier-col {{
      border-right: none;
      border-bottom: 1px solid var(--line);
    }}
  }}

  @media print {{
    header.navbar, .filter-bar, .view-tabs, .btn {{ display: none !important; }}
    body {{ background: #ffffff; color: #000000; font-size: 10pt; }}
    .sub-urusan-section {{ page-break-inside: avoid; border: 1px solid #ccc; }}
  }}
</style>
</head>
<body>

<!-- Navbar -->
<header class="navbar">
  <div class="nav-left">
    <span class="badge-tag blue">REVISI UU 23/2014</span>
    <span class="badge-tag teal">LAMPIRAN G: TENAGA KERJA</span>
    <div class="nav-title">
      <h1>Eksekutif Aggregator Usulan Ketenagakerjaan</h1>
      <p>Pemerintah Pusat, Provinsi, dan Kabupaten/Kota — Sinkronisasi Naskah Komparasi</p>
    </div>
  </div>
  <div class="nav-actions">
    <button class="btn btn-outline" onclick="window.print()">
      <svg width="15" height="15" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 17h2a2 2 0 002-2v-4a2 2 0 00-2-2H5a2 2 0 00-2 2v4a2 2 0 002 2h2m2 4h6a2 2 0 002-2v-4H7v4a2 2 0 002 2zm8-12V5a2 2 0 00-2-2H9a2 2 0 00-2 2v4h10z"></path></svg>
      Cetak / PDF
    </button>
    <button class="btn btn-primary" onclick="exportDataJSON()">
      <svg width="15" height="15" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"></path></svg>
      Ekspor JSON
    </button>
  </div>
</header>

<div class="container">

  <!-- Hero & KPI -->
  <div class="hero-panel">
    <div class="hero-header">
      <div>
        <h2>Kompilasi Aspirasi & Rekomendasi Urusan Bidang Tenaga Kerja</h2>
        <p>
          Menghimpun seluruh masukan konkret dari Kementerian Teknis (Kemnaker RI, KP2MI, Kementerian PPN/Bappenas)
          serta Pemerintah Daerah (Sulawesi Selatan, Pontianak, Natuna). Mencakup usulan penambahan kewenangan fiskal PAD (RPTKA),
          keselamatan kerja (K3), diskresi wilayah kepulauan 3T, pembentukan sub-urusan baru <strong>Perencanaan Tenaga Kerja</strong>,
          dan tata kelola <strong>Pelindungan Pekerja Migran Indonesia (PMI)</strong> di daerah.
        </p>
      </div>
    </div>

    <!-- KPI Grid -->
    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-title">Total Butir Usulan</div>
        <div class="kpi-value">{total_usulan} <small>butir terverifikasi</small></div>
        <div class="kpi-footer">
          <svg width="14" height="14" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"></path></svg>
          100% Bersih dari Master Kanonik
        </div>
      </div>

      <div class="kpi-card">
        <div class="kpi-title">Kementerian / Lembaga Pusat</div>
        <div class="kpi-value">{kl_count} <small>usulan K/L</small></div>
        <div class="kpi-footer">Kemnaker (10), KP2MI (7), Bappenas (1)</div>
      </div>

      <div class="kpi-card">
        <div class="kpi-title">Pemerintah Daerah (Prov & Kab)</div>
        <div class="kpi-value">{prov_count + kab_count} <small>usulan pemda</small></div>
        <div class="kpi-footer">Sulsel (6), Natuna (1), Pontianak (1)</div>
      </div>

      <div class="kpi-card">
        <div class="kpi-title">Cakupan Sub-Urusan</div>
        <div class="kpi-value">4 + 2 <small>sub-urusan</small></div>
        <div class="kpi-footer">+ Perencanaan Naker & Pelindungan PMI</div>
      </div>
    </div>
  </div>

  <!-- Filter & Controls -->
  <div class="filter-bar">
    <div class="search-wrapper">
      <svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"></path></svg>
      <input type="text" id="searchInput" placeholder="Cari berdasarkan kata kunci (contoh: RPTKA, K3, Natuna, Kemnaker, Pelatihan, Pengawas, PMI)..." oninput="applyFilters()">
    </div>

    <div class="filter-groups">
      <span class="filter-group-label">Sub-Urusan:</span>
      <div class="filter-pills" id="subUrusanPills">
        <button class="pill-btn active" data-sub="ALL" onclick="filterBySub('ALL')">Semua ({total_usulan})</button>
        <button class="pill-btn" data-sub="PELATIHAN" onclick="filterBySub('PELATIHAN')">Pelatihan & Produktivitas</button>
        <button class="pill-btn" data-sub="PENEMPATAN" onclick="filterBySub('PENEMPATAN')">Penempatan Kerja</button>
        <button class="pill-btn" data-sub="INDUSTRIAL" onclick="filterBySub('INDUSTRIAL')">Hubungan Industrial</button>
        <button class="pill-btn" data-sub="PENGAWASAN" onclick="filterBySub('PENGAWASAN')">Pengawasan & K3</button>
        <button class="pill-btn" data-sub="PERENCANAAN" onclick="filterBySub('PERENCANAAN')">⭐ Usulan Baru: Perencanaan Naker</button>
        <button class="pill-btn" data-sub="PMI" onclick="filterBySub('PMI')">⭐ Usulan Baru: Pelindungan PMI</button>
      </div>
    </div>

    <div class="filter-groups">
      <span class="filter-group-label">Asal Pengusul:</span>
      <div class="filter-pills" id="asalPills">
        <button class="pill-btn active" data-origin="ALL" onclick="filterByOrigin('ALL')">Semua Tingkat</button>
        <button class="pill-btn" data-origin="PUSAT" onclick="filterByOrigin('PUSAT')">Kementerian / Lembaga</button>
        <button class="pill-btn" data-origin="PROV" onclick="filterByOrigin('PROV')">Pemerintah Provinsi</button>
        <button class="pill-btn" data-origin="KAB" onclick="filterByOrigin('KAB')">Kabupaten / Kota</button>
      </div>
    </div>
  </div>

  <!-- View Mode Tabs -->
  <div class="view-tabs">
    <div class="tab-item active" id="tabBtn1" onclick="switchTab(1)">
      <svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 17V7m0 10a2 2 0 01-2 2H5a2 2 0 01-2-2V7a2 2 0 012-2h2a2 2 0 012 2m0 10a2 2 0 002 2h2a2 2 0 002-2M9 7a2 2 0 012-2h2a2 2 0 012 2m0 10V7m0 10a2 2 0 002 2h2a2 2 0 002-2V7a2 2 0 00-2-2h-2a2 2 0 00-2 2"></path></svg>
      Matriks Sanding 3-Tier (Pusat - Provinsi - Kab/Kota)
      <span class="tab-badge">Sanding Komparasi</span>
    </div>
    <div class="tab-item" id="tabBtn2" onclick="switchTab(2)">
      <svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10"></path></svg>
      Dossier Himpunan Seluruh Butir Usulan
      <span class="tab-badge" id="cardCountBadge">{total_usulan}</span>
    </div>
    <div class="tab-item" id="tabBtn3" onclick="switchTab(3)">
      <svg width="16" height="16" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z"></path></svg>
      Sintesis 5 Klaster Isu Strategis Kebijakan
      <span class="tab-badge">Executive Brief</span>
    </div>
  </div>

  <!-- TAB 1 CONTENT: MATRIKS KOMPARASI 3-TIER -->
  <div id="tab1Content">
    
    <!-- SUB 1: PELATIHAN KERJA -->
    <div class="sub-urusan-section" data-sub="PELATIHAN">
      <div class="section-header">
        <div class="section-title">
          <div class="section-num">1</div>
          <h3>Sub-Urusan: Pelatihan Kerja dan Produktivitas Tenaga Kerja</h3>
        </div>
        <div class="section-badges">
          <span class="badge-tag blue">UU 23/2014 Huruf G No. 1</span>
          <span class="badge-tag teal">3 Usulan Masuk</span>
        </div>
      </div>
      <div class="tri-tier-grid">
        <!-- Pusat -->
        <div class="tier-col">
          <div class="tier-col-header">
            <span class="tier-name pusat">🏛️ Pemerintah Pusat</span>
          </div>
          <div class="baseline-box">
            <div class="box-label">Naskah Asli UU 23/2014:</div>
            <ul class="clause-list">
              <li class="clause-item"><span class="huruf">a.</span> Pengembangan sistem dan metode pelatihan.</li>
              <li class="clause-item"><span class="huruf">b.</span> Penetapan standar kompetensi.</li>
              <li class="clause-item"><span class="huruf">c.</span> Pengembangan program pelatihan ketenagakerjaan, ketransmigrasian, produktivitas, dan kewirausahaan.</li>
              <li class="clause-item"><span class="huruf">d.</span> Pelaksanaan pelatihan untuk kejuruan yang bersifat strategis.</li>
            </ul>
          </div>
          <div class="proposal-box">
            <div class="proposal-header">
              <span class="proposal-source">Kementerian Ketenagakerjaan</span>
              <span class="badge-tag purple">Penguatan Fungsi</span>
            </div>
            <div class="proposal-body">
              Penambahan peran dan afirmasi pusat dalam standardisasi vokasi nasional terintegrasi (SIAPkerja) dan dukungan program prioritas nasional ketenagakerjaan di daerah.
            </div>
          </div>
        </div>

        <!-- Provinsi -->
        <div class="tier-col">
          <div class="tier-col-header">
            <span class="tier-name provinsi">🏢 Pemerintah Daerah Provinsi</span>
          </div>
          <div class="baseline-box">
            <div class="box-label">Naskah Asli UU 23/2014:</div>
            <ul class="clause-list">
              <li class="clause-item"><span class="huruf">a.</span> Pelaksanaan pelatihan berdasarkan klaster kompetensi.</li>
              <li class="clause-item"><span class="huruf">b.</span> Pelaksanaan akreditasi lembaga pelatihan kerja.</li>
              <li class="clause-item"><span class="huruf">c.</span> Konsultansi produktivitas pada perusahaan menengah.</li>
              <li class="clause-item"><span class="huruf">d.</span> Pengukuran produktivitas tingkat Daerah provinsi.</li>
            </ul>
          </div>
          <div class="proposal-box">
            <div class="proposal-header">
              <span class="proposal-source">Pemprov Sulawesi Selatan</span>
              <span class="badge-tag teal">+ Tambah Butir e</span>
            </div>
            <div class="proposal-body">
              <strong>Usul tambahan butir e:</strong> "Pelaksanaan pelatihan untuk kebutuhan pasar internasional."
            </div>
            <div class="proposal-problem">
              <span class="label">Pokok Masalah:</span>
              Saat ini pelatihan oleh provinsi masih berfokus untuk pasar domestik/dalam negeri, padahal ada peluang masif penyiapan naker terampil untuk pasar internasional.
            </div>
          </div>
        </div>

        <!-- Kab/Kota -->
        <div class="tier-col">
          <div class="tier-col-header">
            <span class="tier-name kabkota">🏘️ Pemerintah Daerah Kab/Kota</span>
          </div>
          <div class="baseline-box">
            <div class="box-label">Naskah Asli UU 23/2014:</div>
            <ul class="clause-list">
              <li class="clause-item"><span class="huruf">a.</span> Pelaksanaan pelatihan berdasarkan unit kompetensi.</li>
              <li class="clause-item"><span class="huruf">b.</span> Pembinaaan lembaga pelatihan kerja swasta.</li>
              <li class="clause-item"><span class="huruf">c.</span> Perizinan dan pendaftaran lembaga pelatihan kerja.</li>
              <li class="clause-item"><span class="huruf">d.</span> Konsultansi produktivitas pada perusahaan kecil.</li>
              <li class="clause-item"><span class="huruf">e.</span> Pengukuran produktivitas tingkat kabupaten/kota.</li>
            </ul>
          </div>
          <div class="proposal-box">
            <div class="proposal-header">
              <span class="proposal-source">Pemkot Pontianak</span>
              <span class="badge-tag amber">Afirmasi Peran</span>
            </div>
            <div class="proposal-body">
              Penguatan peran kabupaten/kota dalam pembiayaan dan penyelenggaraan pelatihan tenaga kerja lokal berbasis potensi ekonomi daerah.
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- SUB 2: PENEMPATAN TENAGA KERJA -->
    <div class="sub-urusan-section" data-sub="PENEMPATAN">
      <div class="section-header">
        <div class="section-title">
          <div class="section-num">2</div>
          <h3>Sub-Urusan: Penempatan Tenaga Kerja</h3>
        </div>
        <div class="section-badges">
          <span class="badge-tag blue">UU 23/2014 Huruf G No. 2</span>
          <span class="badge-tag teal">Optimalisasi PAD & Layanan</span>
        </div>
      </div>
      <div class="tri-tier-grid">
        <!-- Pusat -->
        <div class="tier-col">
          <div class="tier-col-header"><span class="tier-name pusat">🏛️ Pemerintah Pusat</span></div>
          <div class="baseline-box">
            <div class="box-label">Naskah Asli UU 23/2014:</div>
            <ul class="clause-list">
              <li class="clause-item"><span class="huruf">a.</span> Pelayanan antar kerja nasional.</li>
              <li class="clause-item"><span class="huruf">b.</span> Pengantar kerja.</li>
              <li class="clause-item"><span class="huruf">c.</span> Penerbitan izin lembaga penempatan tenaga kerja swasta (LPTKS) lebih dari 1 provinsi.</li>
            </ul>
          </div>
          <div class="proposal-box">
            <div class="proposal-header">
              <span class="proposal-source">Kemnaker RI</span>
              <span class="badge-tag purple">Sistem SIAPkerja</span>
            </div>
            <div class="proposal-body">
              Optimalisasi pendayagunaan Pengantar Kerja dan integrasi sistem layanan penempatan antar kerja nasional ke daerah.
            </div>
          </div>
        </div>

        <!-- Provinsi -->
        <div class="tier-col">
          <div class="tier-col-header"><span class="tier-name provinsi">🏢 Pemerintah Daerah Provinsi</span></div>
          <div class="baseline-box">
            <div class="box-label">Naskah Asli UU 23/2014:</div>
            <ul class="clause-list">
              <li class="clause-item"><span class="huruf">a.</span> Pelayanan antar kerja lintas kab/kota dalam 1 provinsi.</li>
              <li class="clause-item"><span class="huruf">b.</span> Penerbitan izin LPTKS lebih dari 1 kab/kota dalam 1 provinsi.</li>
            </ul>
          </div>
          <div class="proposal-box">
            <div class="proposal-header">
              <span class="proposal-source">Pemprov Sulawesi Selatan</span>
              <span class="badge-tag teal">+ Tambah Butir c (PAD)</span>
            </div>
            <div class="proposal-body">
              <strong>Usul tambahan butir c:</strong> "Pengesahan RPTKA baru untuk lokasi kerja dalam 1 (satu) Daerah provinsi."
            </div>
            <div class="proposal-problem">
              <span class="label">Pokok Masalah:</span>
              Saat ini provinsi hanya mengesahkan <em>perpanjangan</em> RPTKA (TKA). Jika pengesahan RPTKA <em>baru</em> dalam wilayah 1 provinsi diserahkan ke provinsi, akan menjadi potensi retribusi/PAD yang sangat signifikan bagi daerah.
            </div>
          </div>
        </div>

        <!-- Kab/Kota -->
        <div class="tier-col">
          <div class="tier-col-header"><span class="tier-name kabkota">🏘️ Pemerintah Daerah Kab/Kota</span></div>
          <div class="baseline-box">
            <div class="box-label">Naskah Asli UU 23/2014:</div>
            <ul class="clause-list">
              <li class="clause-item"><span class="huruf">a.</span> Pelayanan antar kerja di Daerah kab/kota.</li>
              <li class="clause-item"><span class="huruf">b.</span> Penerbitan izin LPTKS dalam 1 kab/kota.</li>
              <li class="clause-item"><span class="huruf">c.</span> Pengelolaan informasi pasar kerja dalam kab/kota.</li>
            </ul>
          </div>
          <div class="proposal-box">
            <div class="proposal-header">
              <span class="proposal-source">Pemkot Pontianak</span>
              <span class="badge-tag amber">Penguatan Peran</span>
            </div>
            <div class="proposal-body">
              Penataan penempatan dan perlindungan tenaga kerja lokal, pencocokan pasar kerja dengan bursa kerja khusus (BKK).
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- SUB 3: HUBUNGAN INDUSTRIAL -->
    <div class="sub-urusan-section" data-sub="INDUSTRIAL">
      <div class="section-header">
        <div class="section-title">
          <div class="section-num">3</div>
          <h3>Sub-Urusan: Hubungan Industrial</h3>
        </div>
        <div class="section-badges">
          <span class="badge-tag blue">UU 23/2014 Huruf G No. 3</span>
          <span class="badge-tag purple">Harmonisasi Kemnaker RI</span>
        </div>
      </div>
      <div class="tri-tier-grid">
        <!-- Pusat -->
        <div class="tier-col">
          <div class="tier-col-header"><span class="tier-name pusat">🏛️ Pemerintah Pusat</span></div>
          <div class="baseline-box">
            <div class="box-label">Naskah Asli UU 23/2014:</div>
            <ul class="clause-list">
              <li class="clause-item"><span class="huruf">a.</span> Pengesahan PP dan pendaftaran PKB untuk perusahaan lintas provinsi.</li>
            </ul>
          </div>
          <div class="proposal-box">
            <div class="proposal-header">
              <span class="proposal-source">Kemnaker RI (KL-07-008)</span>
              <span class="badge-tag purple">Harmonisasi Huruf b</span>
            </div>
            <div class="proposal-body">
              Penetapan klausul pencegahan & penyelesaian perselisihan hubungan industrial, mogok kerja, dan penutupan perusahaan (lockout) berskala nasional/lintas provinsi.
            </div>
          </div>
        </div>

        <!-- Provinsi -->
        <div class="tier-col">
          <div class="tier-col-header"><span class="tier-name provinsi">🏢 Pemerintah Daerah Provinsi</span></div>
          <div class="baseline-box">
            <div class="box-label">Naskah Asli UU 23/2014:</div>
            <ul class="clause-list">
              <li class="clause-item"><span class="huruf">a.</span> Pengesahan PP dan pendaftaran PKB untuk perusahaan lintas kab/kota.</li>
            </ul>
          </div>
          <div class="proposal-box">
            <div class="proposal-header">
              <span class="proposal-source">Kemnaker RI (KL-07-009)</span>
              <span class="badge-tag teal">Koreksi Typo UMP</span>
            </div>
            <div class="proposal-body">
              Koreksi salah ketik redaksional naskah asli: dari kata <em>"Penempatan upah"</em> menjadi <strong>"Penetapan Upah Minimum Provinsi (UMP) dan Upah Minimum Sektoral Provinsi (UMSP)"</strong>.
            </div>
          </div>
        </div>

        <!-- Kab/Kota -->
        <div class="tier-col">
          <div class="tier-col-header"><span class="tier-name kabkota">🏘️ Pemerintah Daerah Kab/Kota</span></div>
          <div class="baseline-box">
            <div class="box-label">Naskah Asli UU 23/2014:</div>
            <ul class="clause-list">
              <li class="clause-item"><span class="huruf">a.</span> Pengesahan PP dan pendaftaran PKB dalam 1 kab/kota.</li>
            </ul>
          </div>
          <div class="proposal-box">
            <div class="proposal-header">
              <span class="proposal-source">Kemnaker RI (KL-07-007)</span>
              <span class="badge-tag purple">Sinkronisasi</span>
            </div>
            <div class="proposal-body">
              Penyelarasan konsistensi frasa pengesahan PP dan pendaftaran PKB serta mediasi perselisihan hubungan industrial di tingkat kabupaten/kota.
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- SUB 4: PENGAWASAN KETENAGAKERJAAN -->
    <div class="sub-urusan-section" data-sub="PENGAWASAN">
      <div class="section-header">
        <div class="section-title">
          <div class="section-num">4</div>
          <h3>Sub-Urusan: Pengawasan Ketenagakerjaan & K3</h3>
        </div>
        <div class="section-badges">
          <span class="badge-tag blue">UU 23/2014 Huruf G No. 4</span>
          <span class="badge-tag amber">Isu Kritis: Izin K3 & Wilayah 3T</span>
        </div>
      </div>
      <div class="tri-tier-grid">
        <!-- Pusat -->
        <div class="tier-col">
          <div class="tier-col-header"><span class="tier-name pusat">🏛️ Pemerintah Pusat</span></div>
          <div class="baseline-box">
            <div class="box-label">Naskah Asli UU 23/2014:</div>
            <ul class="clause-list">
              <li class="clause-item"><span class="huruf">a.</span> Penetapan sistem pengawasan ketenagakerjaan.</li>
              <li class="clause-item"><span class="huruf">b.</span> Pengelolaan tenaga pengawas ketenagakerjaan & penyelenggaraan.</li>
            </ul>
          </div>
          <div class="proposal-box">
            <div class="proposal-header">
              <span class="proposal-source">Kemnaker RI (KL-07-010)</span>
              <span class="badge-tag purple">Penguatan Regulasi</span>
            </div>
            <div class="proposal-body">
              Penguatan makna "pengelolaan" pengawas ketenagakerjaan sebagai satu kesatuan fungsi manajemen ASN dan pembinaan teknis secara nasional.
            </div>
          </div>
        </div>

        <!-- Provinsi -->
        <div class="tier-col">
          <div class="tier-col-header"><span class="tier-name provinsi">🏢 Pemerintah Daerah Provinsi</span></div>
          <div class="baseline-box">
            <div class="box-label">Naskah Asli UU 23/2014:</div>
            <div style="color: var(--text-muted); font-style: italic; font-size: 12.5px;">— Kosong di naskah asli Lampiran G (dialihkan/hanya pusat) —</div>
          </div>
          <div class="proposal-box">
            <div class="proposal-header">
              <span class="proposal-source">Pemprov Sulawesi Selatan</span>
              <span class="badge-tag teal">+ Tambah Kewenangan K3</span>
            </div>
            <div class="proposal-body">
              <strong>Usul penambahan klausul provinsi:</strong> "Penerbitan izin penggunaan/pemakaian obyek keselamatan dan kesehatan kerja (K3)."
            </div>
            <div class="proposal-problem">
              <span class="label">Pokok Masalah:</span>
              Saat ini seluruh izin pemakaian objek K3 terpusat di Jakarta, mengakibatkan alur birokrasi berbelit-belit, lambat, dan biaya sangat tinggi bagi pelaku usaha di daerah.
            </div>
          </div>
        </div>

        <!-- Kab/Kota -->
        <div class="tier-col">
          <div class="tier-col-header"><span class="tier-name kabkota">🏘️ Pemerintah Daerah Kab/Kota</span></div>
          <div class="baseline-box">
            <div class="box-label">Naskah Asli UU 23/2014:</div>
            <div style="color: var(--text-muted); font-style: italic; font-size: 12.5px;">— Kosong di naskah asli Lampiran G —</div>
          </div>
          <div class="proposal-box" style="border-color: rgba(244, 63, 94, 0.4);">
            <div class="proposal-header">
              <span class="proposal-source">Pemkab Natuna</span>
              <span class="badge-tag" style="background: rgba(244,63,94,0.15); color: #fb7185; border: 1px solid rgba(244,63,94,0.3);">Kewenangan Khusus Kepulauan 3T</span>
            </div>
            <div class="proposal-body">
              <strong>Menambahkan klausul Kabupaten/Kota Kepulauan/Terluar:</strong> Diberikan kewenangan pengawasan ketenagakerjaan dan pembentukan Jabatan Fungsional Pengawas Ketenagakerjaan mandiri.
            </div>
            <div class="proposal-problem">
              <span class="label">Pokok Masalah:</span>
              Jarak tempuh pengawas dari ibukota provinsi (Tanjungpinang) ke pulau-pulau Natuna memakan waktu berhari-hari dengan biaya tinggi, sehingga penegakan K3 di sektor migas/maritim perbatasan terabaikan.
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- USULAN SUB-URUSAN BARU 1: PERENCANAAN TENAGA KERJA -->
    <div class="sub-urusan-section" data-sub="PERENCANAAN" style="border-color: rgba(129, 140, 248, 0.5);">
      <div class="section-header" style="background: linear-gradient(90deg, #1e1b4b 0%, #0f172a 100%);">
        <div class="section-title">
          <div class="section-num" style="background: var(--brand-indigo); color: #fff;">+5</div>
          <h3>⭐ USULAN SUB-URUSAN BARU: Perencanaan Tenaga Kerja</h3>
        </div>
        <div class="section-badges">
          <span class="badge-tag purple">Inisiatif: Kemnaker RI & Bappenas</span>
          <span class="badge-tag teal">Fundamental Kebijakan</span>
        </div>
      </div>
      <div class="tri-tier-grid">
        <div class="tier-col">
          <div class="tier-col-header"><span class="tier-name pusat">🏛️ Pemerintah Pusat</span></div>
          <div class="proposal-box new-sub">
            <div class="proposal-header">
              <span class="proposal-source">Kemnaker RI & Bappenas</span>
              <span class="badge-tag purple">Sub-Urusan Baru</span>
            </div>
            <div class="proposal-body">
              Penyusunan dan penetapan Rencana Tenaga Kerja (RTK) Makro & Mikro Nasional, serta integrasi sistem informasi pasar kerja terpadu lintas kementerian.
            </div>
          </div>
        </div>
        <div class="tier-col">
          <div class="tier-col-header"><span class="tier-name provinsi">🏢 Pemerintah Daerah Provinsi</span></div>
          <div class="proposal-box new-sub">
            <div class="proposal-header">
              <span class="proposal-source">Kemnaker RI & Bappenas</span>
              <span class="badge-tag purple">RTK Provinsi</span>
            </div>
            <div class="proposal-body">
              Penyusunan Rencana Tenaga Kerja (RTK) Daerah Provinsi, penyediaan database kebutuhan naker provinsi, dan penyelarasan link and match pendidikan vokasi daerah.
            </div>
          </div>
        </div>
        <div class="tier-col">
          <div class="tier-col-header"><span class="tier-name kabkota">🏘️ Pemerintah Daerah Kab/Kota</span></div>
          <div class="proposal-box new-sub">
            <div class="proposal-header">
              <span class="proposal-source">Kemnaker RI & Bappenas</span>
              <span class="badge-tag purple">RTK Kab/Kota</span>
            </div>
            <div class="proposal-body">
              Penyusunan RTK Daerah Kabupaten/Kota serta pemetaan supply-demand pencari kerja di tingkat basis industri lokal.
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- USULAN SUB-URUSAN BARU 2: PELINDUNGAN PEKERJA MIGRAN -->
    <div class="sub-urusan-section" data-sub="PMI" style="border-color: rgba(45, 212, 191, 0.5);">
      <div class="section-header" style="background: linear-gradient(90deg, #042f2e 0%, #0f172a 100%);">
        <div class="section-title">
          <div class="section-num" style="background: var(--brand-teal); color: #042f2e;">+6</div>
          <h3>⭐ USULAN SUB-URUSAN BARU: Pelindungan Pekerja Migran Indonesia (PMI)</h3>
        </div>
        <div class="section-badges">
          <span class="badge-tag teal">Inisiatif: KP2MI / BP2MI</span>
          <span class="badge-tag amber">7 Butir Kewenangan Berjenjang</span>
        </div>
      </div>
      <div class="tri-tier-grid">
        <div class="tier-col">
          <div class="tier-col-header"><span class="tier-name pusat">🏛️ Pemerintah Pusat (KP2MI)</span></div>
          <div class="proposal-box">
            <div class="proposal-body">
              <ul class="clause-list">
                <li class="clause-item">• Standar nasional vokasi & sertifikasi PMI berbasis negara tujuan.</li>
                <li class="clause-item">• Standar sistem penempatan terintegrasi antar kementerian/lembaga.</li>
                <li class="clause-item">• NSPK Layanan Terpadu Satu Atap (LTSA) / Mall Pelayanan Publik.</li>
                <li class="clause-item">• Penjaminan hak PMI dan keluarga serta koordinasi fasilitasi kepulangan.</li>
              </ul>
            </div>
          </div>
        </div>
        <div class="tier-col">
          <div class="tier-col-header"><span class="tier-name provinsi">🏢 Pemerintah Daerah Provinsi</span></div>
          <div class="proposal-box">
            <div class="proposal-body">
              <ul class="clause-list">
                <li class="clause-item">• Penerapan standar vokasi pada SMA/SMK dan balai latihan daerah.</li>
                <li class="clause-item">• Fasilitasi anggaran & sarana prasarana LTSA tingkat provinsi.</li>
                <li class="clause-item">• Penetapan sarana kesehatan rujukan tes kesehatan Calon PMI.</li>
                <li class="clause-item">• Pendataan dan integrasi kepulangan PMI bermasalah / deportasi.</li>
              </ul>
            </div>
          </div>
        </div>
        <div class="tier-col">
          <div class="tier-col-header"><span class="tier-name kabkota">🏘️ Pemerintah Daerah Kab/Kota</span></div>
          <div class="proposal-box">
            <div class="proposal-body">
              <ul class="clause-list">
                <li class="clause-item">• Pelaksanaan operasional layanan LTSA / desk pelayanan PMI di daerah.</li>
                <li class="clause-item">• Sosialisasi informasi peluang kerja legal luar negeri ke desa-desa.</li>
                <li class="clause-item">• Pendataan ulang PMI dan pendampingan keluarga PMI di tingkat lokal.</li>
                <li class="clause-item">• Pemberdayaan ekonomi purna-PMI dan program kewirausahaan keluarga.</li>
              </ul>
            </div>
          </div>
        </div>
      </div>
    </div>

  </div>

  <!-- TAB 2 CONTENT: CARD STREAM DOSSIER -->
  <div id="tab2Content" style="display: none;">
    <div class="card-stream-grid" id="cardContainer">
      <!-- Generated via JS -->
    </div>
  </div>

  <!-- TAB 3 CONTENT: STRATEGIC ISSUE CLUSTERS -->
  <div id="tab3Content" style="display: none;">
    <div class="cluster-grid">
      
      <!-- Cluster 1 -->
      <div class="cluster-card">
        <div class="cluster-card-header">
          <div class="cluster-icon teal">💰</div>
          <div class="cluster-title">
            <h4>1. Desentralisasi Fiskal & Retribusi TKA (RPTKA Baru)</h4>
            <p>Isu Kewenangan Pemprov Sulsel vs Regulasi Pusat</p>
          </div>
        </div>
        <div class="cluster-body">
          UU No. 23/2014 saat ini hanya memberikan wewenang pengesahan <em>perpanjangan</em> RPTKA kepada provinsi untuk TKA dalam 1 provinsi. Padahal arus investasi PMA di daerah menuntut pelayanan izin awal yang cepat. Penyerahan pengesahan RPTKA baru dapat melipatgandakan Pendapatan Asli Daerah (PAD) dan memotong mata rantai birokrasi Jakarta.
        </div>
        <ul class="cluster-recs">
          <li><strong>Rekomendasi Revisi:</strong> Menambahkan butir c pada Sub-Urusan Penempatan Naker Provinsi untuk pengesahan RPTKA baru dalam wilayah kerja 1 provinsi.</li>
          <li><strong>Harmonisasi Terkait:</strong> Selaraskan dengan UU Cipta Kerja No. 6/2023 dan PP 34/2021 tentang Penggunaan TKA.</li>
        </ul>
      </div>

      <!-- Cluster 2 -->
      <div class="cluster-card">
        <div class="cluster-card-header">
          <div class="cluster-icon amber">⛑️</div>
          <div class="cluster-title">
            <h4>2. Keselamatan Kerja (K3) & Diskresi Wilayah Kepulauan 3T</h4>
            <p>Isu Sulsel (Izin Obyek K3) & Natuna (Fungsional Pengawas Terluar)</p>
          </div>
        </div>
        <div class="cluster-body">
          Sentralisasi penerbitan izin obyek K3 di pusat dinilai memperlambat operasional industri di daerah. Di sisi lain, Pemerintah Kabupaten Natuna menyoroti kebuntuan pengawasan naker karena pengawas provinsi berkedudukan di Tanjungpinang yang terpisah ratusan mil laut, sehingga kecelakaan kerja dan hak buruh maritim/migas di perbatasan rawan luput.
        </div>
        <ul class="cluster-recs">
          <li><strong>Rekomendasi Revisi:</strong> Provinsi diberikan mandat pengesahan obyek K3; serta klausul khusus bagi <em>Kabupaten/Kota Kepulauan/Terluar</em> untuk membentuk Jabatan Fungsional Pengawas Ketenagakerjaan lokal.</li>
          <li><strong>Harmonisasi Terkait:</strong> UU No. 1 Tahun 1970 tentang Keselamatan Kerja dan standar NSPK K3 Kemenaker.</li>
        </ul>
      </div>

      <!-- Cluster 3 -->
      <div class="cluster-card">
        <div class="cluster-card-header">
          <div class="cluster-icon purple">📊</div>
          <div class="cluster-title">
            <h4>3. Pelembagaan Formal Sub-Urusan "Perencanaan Tenaga Kerja"</h4>
            <p>Inisiatif Kemnaker RI & Kementerian PPN/Bappenas</p>
          </div>
        </div>
        <div class="cluster-body">
          Selama ini Lampiran G UU 23/2014 hanya mencakup 4 sub-urusan hilir (Pelatihan, Penempatan, Hubungan Industrial, Pengawasan). Absennya urusan hulu <strong>Perencanaan Tenaga Kerja</strong> menyebabkan daerah tidak memiliki dasar hukum mengalokasikan APBD untuk menyusun Dokumen RTK (Rencana Tenaga Kerja) dan proyeksi angkatan kerja.
        </div>
        <ul class="cluster-recs">
          <li><strong>Rekomendasi Revisi:</strong> Menyisipkan Sub-Urusan Resmi ke-5 "Perencanaan Tenaga Kerja" pada Lampiran Huruf G.</li>
          <li><strong>Harmonisasi Terkait:</strong> Sinkronisasi dengan UU 25/2004 (SPPN) dan sistem SIAPkerja Kemenaker.</li>
        </ul>
      </div>

      <!-- Cluster 4 -->
      <div class="cluster-card">
        <div class="cluster-card-header">
          <div class="cluster-icon blue">🌐</div>
          <div class="cluster-title">
            <h4>4. Arsitektur Komprehensif Pelindungan PMI di Daerah</h4>
            <p>Inisiatif Kementerian Pelindungan Pekerja Migran Indonesia (KP2MI)</p>
          </div>
        </div>
        <div class="cluster-body">
          KP2MI mengusulkan pemisahan pembagian kewenangan terperinci antara Pusat, Provinsi, dan Kab/Kota yang melingkupi 7 klaster: Vokasi/Sertifikasi, Penempatan Pra-Bekerja, LTSA (Layanan Terpadu Satu Atap), Fasilitas Tes Kesehatan, Pelindungan Hak, Kepulangan/Rehabilitasi Deportan, dan Pemberdayaan Ekonomi Pasca-Bekerja.
        </div>
        <ul class="cluster-recs">
          <li><strong>Rekomendasi Revisi:</strong> Memasukkan klausul mandat LTSA dan pelindungan keluarga PMI ke dalam Lampiran UU Pemda secara eksplisit.</li>
          <li><strong>Harmonisasi Terkait:</strong> Penyelarasan penuh dengan UU No. 18 Tahun 2017 tentang Pelindungan Pekerja Migran Indonesia.</li>
        </ul>
      </div>

    </div>
  </div>

</div>

<!-- Modal Detail Usulan -->
<div class="modal-backdrop" id="detailModal" onclick="closeModal(event)">
  <div class="modal-box" onclick="event.stopPropagation()">
    <button class="modal-close" onclick="closeModalDirect()">&times;</button>
    <div id="modalBody"></div>
  </div>
</div>

<script>
// Data Embedded
const nakerRecords = {records_json};
const baselineData = {baseline_json};

let currentTab = 1;
let selectedSub = 'ALL';
let selectedOrigin = 'ALL';

function init() {{
  renderStreamCards(nakerRecords);
}}

function switchTab(tabNum) {{
  currentTab = tabNum;
  document.getElementById('tab1Content').style.display = tabNum === 1 ? 'block' : 'none';
  document.getElementById('tab2Content').style.display = tabNum === 2 ? 'block' : 'none';
  document.getElementById('tab3Content').style.display = tabNum === 3 ? 'block' : 'none';

  document.getElementById('tabBtn1').classList.toggle('active', tabNum === 1);
  document.getElementById('tabBtn2').classList.toggle('active', tabNum === 2);
  document.getElementById('tabBtn3').classList.toggle('active', tabNum === 3);
}}

function filterBySub(sub) {{
  selectedSub = sub;
  document.querySelectorAll('#subUrusanPills .pill-btn').forEach(btn => {{
    btn.classList.toggle('active', btn.getAttribute('data-sub') === sub);
  }});
  applyFilters();
}}

function filterByOrigin(origin) {{
  selectedOrigin = origin;
  document.querySelectorAll('#asalPills .pill-btn').forEach(btn => {{
    btn.classList.toggle('active', btn.getAttribute('data-origin') === origin);
  }});
  applyFilters();
}}

function applyFilters() {{
  const query = document.getElementById('searchInput').value.toLowerCase().trim();

  // Filter Stream Cards
  const filtered = nakerRecords.filter(r => {{
    // Search query
    const raw = (JSON.stringify(r)).toLowerCase();
    const matchQuery = !query || raw.includes(query);

    // Sub urusan filter
    let matchSub = true;
    if (selectedSub !== 'ALL') {{
      const su = (r.sub_urusan || r.sub_bidang_urusan || '').toUpperCase();
      const pm = (r.pokok_masalah || '').toUpperCase();
      const un = (r.usulan_norma_baru || '').toUpperCase();
      const allText = su + ' ' + pm + ' ' + un;

      if (selectedSub === 'PELATIHAN') matchSub = allText.includes('PELATIHAN') || allText.includes('PRODUKTIVITAS');
      else if (selectedSub === 'PENEMPATAN') matchSub = allText.includes('PENEMPATAN') || allText.includes('RPTKA');
      else if (selectedSub === 'INDUSTRIAL') matchSub = allText.includes('HUBUNGAN INDUSTRIAL') || allText.includes('UMP') || allText.includes('PKB');
      else if (selectedSub === 'PENGAWASAN') matchSub = allText.includes('PENGAWASAN') || allText.includes('K3');
      else if (selectedSub === 'PERENCANAAN') matchSub = allText.includes('PERENCANAAN TENAGA KERJA') || allText.includes('RTK');
      else if (selectedSub === 'PMI') matchSub = allText.includes('MIGRAN') || allText.includes('LTSA') || allText.includes('PMI');
    }}

    // Origin filter
    let matchOrigin = true;
    if (selectedOrigin !== 'ALL') {{
      const instansi = (r.asal_instansi || '').toUpperCase();
      if (selectedOrigin === 'PUSAT') matchOrigin = instansi.includes('KEMENTERIAN') || instansi.includes('BADAN');
      else if (selectedOrigin === 'PROV') matchOrigin = instansi.includes('PROVINSI');
      else if (selectedOrigin === 'KAB') matchOrigin = instansi.includes('KABUPATEN') || instansi.includes('KOTA');
    }}

    return matchQuery && matchSub && matchOrigin;
  }});

  // Update Section Visibility in Tab 1
  document.querySelectorAll('.sub-urusan-section').forEach(sec => {{
    const secSub = sec.getAttribute('data-sub');
    let show = true;
    if (selectedSub !== 'ALL' && secSub !== selectedSub) show = false;
    sec.style.display = show ? 'block' : 'none';
  }});

  renderStreamCards(filtered);
  document.getElementById('cardCountBadge').textContent = filtered.length;
}}

function renderStreamCards(records) {{
  const container = document.getElementById('cardContainer');
  if (!records || records.length === 0) {{
    container.innerHTML = '<div class="empty-state" style="grid-column: 1/-1;">Tidak ada butir usulan yang cocok dengan kriteria filter.</div>';
    return;
  }}

  let htmlStr = '';
  records.forEach((r, idx) => {{
    const id = r.id_usulan || r.id || `USULAN-${{idx+1}}`;
    const instansi = r.asal_instansi || 'Pemerintah Daerah / K/L';
    const sub = r.sub_bidang_urusan || r.sub_urusan || 'Bidang Tenaga Kerja';
    const pokok = r.pokok_masalah || r.keterangan || 'Tidak ada uraian pokok masalah.';
    const norma = r.usulan_norma_baru || r.bunyi_rekomendasi_saran || '—';
    const tipe = r.tipe_perubahan || (norma.includes('Provinsi:') ? 'MODIFIKASI' : 'USULAN');

    let badgeClass = 'blue';
    if (instansi.includes('Kementerian') || instansi.includes('Badan')) badgeClass = 'purple';
    else if (instansi.includes('Provinsi')) badgeClass = 'teal';
    else badgeClass = 'amber';

    htmlStr += `
      <div class="stream-card" onclick="openDetailModal(${{idx}})">
        <div>
          <div class="stream-card-head">
            <span class="badge-tag ${{badgeClass}}">${{instansi}}</span>
            <code style="font-size: 11px; color: var(--text-muted);">${{id}}</code>
          </div>
          <div class="stream-card-title">${{sub}}</div>
          <div class="stream-card-meta">
            <span class="badge-tag blue" style="font-size: 10px;">${{tipe}}</span>
            ${{r.target_uu23 ? `<span class="badge-tag teal" style="font-size: 10px;">${{r.target_uu23}}</span>` : ''}}
          </div>
          <div class="stream-card-problem">
            <strong style="color: var(--brand-amber); display: block; margin-bottom: 2px;">Pokok Masalah:</strong>
            ${{stripHtml(pokok).substring(0, 140)}}...
          </div>
          <div class="stream-card-body">
            <strong style="color: var(--brand-teal); display: block; margin-bottom: 2px;">Rumusan Usulan:</strong>
            ${{stripHtml(norma).substring(0, 160)}}...
          </div>
        </div>
        <div class="stream-card-footer">
          <span style="color: var(--text-muted);">Klik kartu untuk telaah lengkap</span>
          <span style="color: var(--brand-blue); font-weight: 600;">Lihat Detail &rarr;</span>
        </div>
      </div>
    `;
  }});
  container.innerHTML = htmlStr;
}}

function openDetailModal(idx) {{
  const r = nakerRecords[idx];
  if (!r) return;

  const id = r.id_usulan || r.id || 'N/A';
  const instansi = r.asal_instansi || '—';
  const doc = r.dokumen_sumber || '—';
  const sub = r.sub_bidang_urusan || r.sub_urusan || '—';
  const target = r.target_uu23 || '—';
  const masalah = r.pokok_masalah || r.keterangan || '—';
  const norma = r.usulan_norma_baru || r.bunyi_rekomendasi_saran || '—';
  const rujukan = r.naskah_asli_ref || r.rujukan_pasal || 'Lampiran G UU 23/2014';

  const bodyHtml = `
    <div style="margin-bottom: 16px;">
      <span class="badge-tag blue" style="margin-bottom: 8px;">AUDIT USULAN DETAIL</span>
      <h3 style="font-size: 18px; color: #fff; margin-bottom: 4px;">${{sub}}</h3>
      <p style="font-size: 13px; color: var(--brand-teal); font-weight: 600;">${{instansi}}</p>
    </div>

    <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; margin-bottom: 16px; background: rgba(15,23,42,0.6); padding: 12px; border-radius: var(--radius-md); border: 1px solid var(--line);">
      <div>
        <span style="font-size: 11px; color: var(--text-muted); display: block;">KODE USULAN:</span>
        <code style="font-size: 12px; color: var(--brand-blue);">${{id}}</code>
      </div>
      <div>
        <span style="font-size: 11px; color: var(--text-muted); display: block;">TARGET UU 23/2014:</span>
        <span style="font-size: 12px; color: #cbd5e1;">${{target}}</span>
      </div>
      <div style="grid-column: 1/-1;">
        <span style="font-size: 11px; color: var(--text-muted); display: block;">DOKUMEN SUMBER KANONIK:</span>
        <span style="font-size: 12px; color: #cbd5e1;">📄 ${{doc}}</span>
      </div>
    </div>

    <div style="margin-bottom: 16px;">
      <h4 style="font-size: 13px; color: var(--brand-amber); text-transform: uppercase; margin-bottom: 6px;">Pokok Masalah & Urgensi di Lapangan:</h4>
      <div style="background: rgba(30,41,59,0.8); border-left: 3px solid var(--brand-amber); padding: 12px; border-radius: 0 var(--radius-sm) var(--radius-sm) 0; font-size: 13px; color: #f1f5f9; line-height: 1.6;">
        ${{masalah}}
      </div>
    </div>

    <div style="margin-bottom: 16px;">
      <h4 style="font-size: 13px; color: var(--brand-teal); text-transform: uppercase; margin-bottom: 6px;">Rumusan Usulan / Perubahan Norma:</h4>
      <div style="background: rgba(30,41,59,0.8); border-left: 3px solid var(--brand-teal); padding: 12px; border-radius: 0 var(--radius-sm) var(--radius-sm) 0; font-size: 13px; color: #f1f5f9; line-height: 1.6;">
        ${{norma}}
      </div>
    </div>

    ${{r.kewenangan_pusat || r.kewenangan_provinsi || r.kewenangan_kab_kota ? `
      <div style="margin-bottom: 16px;">
        <h4 style="font-size: 13px; color: var(--brand-blue); text-transform: uppercase; margin-bottom: 6px;">Rincian Pembagian Kewenangan Berjenjang:</h4>
        <div style="display: flex; flex-direction: column; gap: 8px;">
          ${{r.kewenangan_pusat ? `<div style="background: var(--surface-card); padding: 10px; border-radius: var(--radius-sm); border: 1px solid var(--line); font-size: 12.5px;"><strong style="color: var(--brand-blue);">🏛️ Pusat:</strong> ${{r.kewenangan_pusat}}</div>` : ''}}
          ${{r.kewenangan_provinsi ? `<div style="background: var(--surface-card); padding: 10px; border-radius: var(--radius-sm); border: 1px solid var(--line); font-size: 12.5px;"><strong style="color: var(--brand-emerald);">🏢 Provinsi:</strong> ${{r.kewenangan_provinsi}}</div>` : ''}}
          ${{r.kewenangan_kab_kota ? `<div style="background: var(--surface-card); padding: 10px; border-radius: var(--radius-sm); border: 1px solid var(--line); font-size: 12.5px;"><strong style="color: var(--brand-amber);">🏘️ Kab/Kota:</strong> ${{r.kewenangan_kab_kota}}</div>` : ''}}
        </div>
      </div>
    ` : ''}}
  `;

  document.getElementById('modalBody').innerHTML = bodyHtml;
  document.getElementById('detailModal').classList.add('active');
}}

function closeModal(e) {{
  if (e.target.id === 'detailModal') {{
    closeModalDirect();
  }}
}}

function closeModalDirect() {{
  document.getElementById('detailModal').classList.remove('active');
}}

function stripHtml(htmlStr) {{
  if (!htmlStr) return '';
  return htmlStr.replace(/<[^>]*>?/gm, '').replace(/&nbsp;/g, ' ');
}}

function exportDataJSON() {{
  const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(nakerRecords, null, 2));
  const dlAnchor = document.createElement('a');
  dlAnchor.setAttribute("href", dataStr);
  dlAnchor.setAttribute("download", "usulan_lampiran_tenaga_kerja_uu23.json");
  document.body.appendChild(dlAnchor);
  dlAnchor.click();
  dlAnchor.remove();
}}

// Initialize
init();
</script>
</body>
</html>
"""
    return html_content

def main():
    print("Memuat dataset evaluasi UU 23/2014...")
    baseline_naker, naker_records = load_data()
    print(f"Total usulan tenaga kerja terhimpun: {len(naker_records)}")
    
    html_output = build_html(baseline_naker, naker_records)
    
    with open(OUT_HTML_PATH, "w", encoding="utf-8") as f:
        f.write(html_output)
        
    print(f"Berhasil membangun tampilan baru di:\n{OUT_HTML_PATH}")
    print(f"Ukuran file: {len(html_output)} bytes")

if __name__ == "__main__":
    main()

