#!/usr/bin/env python3
"""
Audit Parsing Results v2.4
==========================================================
Analyzes JSON outputs from v2, v3, v3_multi, and v3_hybrid parsers.
"""

import json
import re
from pathlib import Path

def audit_results(results_dir: str):
    results_path = Path(results_dir)
    json_files = list(results_path.glob("*.json"))
    
    anomalies = []
    summary = {
        "total_files": len(json_files),
        "files_with_anomalies": 0,
        "missing_nomor": 0,
        "missing_tanggal": 0,
        "missing_nip": 0,
        "missing_name": 0,
        "digital_signatures_found": 0,
        "manual_paraf_found": 0
    }

    for jf in json_files:
        try:
            data = json.loads(jf.read_text())
            file_anomalies = []
            
            # Smart Annotation Extraction
            annot = {}
            if "annotations" in data:
                annot = data["annotations"]
            elif "pages" in data and len(data["pages"]) > 0:
                annot = data["pages"][0].get("annotations", data["pages"][0].get("entities", {}))
            
            if not annot:
                file_anomalies.append("No annotations found")
            else:
                meta = annot.get("metadata_global", {})
                footer = annot.get("footer_annotations", {})
                sig = annot.get("signature_analysis", {})
                
                # Combined lookup for Nomor/Tanggal
                nomor = meta.get("nomor_dokumen", annot.get("nomor_dokumen", "Not Found"))
                tanggal = meta.get("tanggal_dokumen", annot.get("tanggal_dokumen", "Not Found"))
                
                # Combined lookup for Signer
                nip = sig.get("signer_nip", footer.get("signer_nip", annot.get("signer_nip", "Not Found")))
                name = sig.get("signer_name", footer.get("signer_name", annot.get("signer_name", "Not Found")))

                # Flags
                is_digital = sig.get("is_digitally_signed", footer.get("is_digitally_signed", False))
                has_paraf = sig.get("has_manual_paraf", False)

                if is_digital: summary["digital_signatures_found"] += 1
                if has_paraf: summary["manual_paraf_found"] += 1

                # 1. Missing Core Data
                if nomor == "Not Found" or not nomor or nomor == "str":
                    summary["missing_nomor"] += 1
                    file_anomalies.append("Missing Nomor")
                
                if tanggal == "Not Found" or not tanggal or tanggal == "YYYY-MM-DD":
                    summary["missing_tanggal"] += 1
                    file_anomalies.append("Missing Tanggal")
                    
                if nip == "Not Found" or not nip or nip == "str":
                    summary["missing_nip"] += 1
                    file_anomalies.append("Missing NIP")
                    
                if name == "Not Found" or not name or name == "str":
                    summary["missing_name"] += 1
                    file_anomalies.append("Missing Signer Name")

                # 2. Length Anomalies
                if nip != "Not Found" and nip and nip != "str":
                    clean_nip = re.sub(r"\D", "", str(nip))
                    if len(clean_nip) > 0 and len(clean_nip) != 18:
                        file_anomalies.append(f"Invalid NIP Length: {len(clean_nip)} digits")

            if file_anomalies:
                summary["files_with_anomalies"] += 1
                anomalies.append({
                    "file": jf.name,
                    "anomalies": file_anomalies
                })

        except Exception as e:
            anomalies.append({"file": jf.name, "error": str(e)})

    return summary, anomalies

if __name__ == "__main__":
    import sys
    results_dir = sys.argv[1] if len(sys.argv) > 1 else "test_results/parser_v3_hybrid"
    summary, anomalies = audit_results(results_dir)
    
    print("=== Parsing Audit Summary ===")
    print(json.dumps(summary, indent=2))
    print("\n=== Detailed Anomalies ===")
    for a in anomalies:
        print(f"File: {a['file']}")
        if "error" in a:
            print(f"  ERROR: {a['error']}")
        else:
            for msg in a["anomalies"]:
                print(f"  - {msg}")
