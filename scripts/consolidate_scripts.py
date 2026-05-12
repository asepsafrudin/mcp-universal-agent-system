import os
import shutil
import re
from pathlib import Path
from datetime import datetime

SCRIPTS_DIR = Path("/home/aseps/MCP/scripts")
ARCHIVE_DIR = SCRIPTS_DIR / "archive"

def mass_cleanup():
    if not ARCHIVE_DIR.exists():
        ARCHIVE_DIR.mkdir(parents=True)
        print(f"Created archive directory: {ARCHIVE_DIR}")

    print("🚀 Starting Mass Cleanup...")
    
    # 1. Patterns to Archive (Redundant versions)
    patterns = [
        r"(.*)_fixed\.py$",
        r"(.*)_backup\.py$",
        r"(.*)_v\d+\.py$",
        r"(.*)2\.py$",
        r"(.*)_legacy\.py$",
        r"(.*)_old\.py$",
        r"(.*)_test\.py$"
    ]
    
    # 2. Files to Archive directly (Known residuals/temp)
    archive_extensions = ['.json', '.txt', '.log', '.draft', '.bak', '.old', '.tmp']
    
    files = [f for f in SCRIPTS_DIR.iterdir() if f.is_file()]
    groups = {}
    
    for f in files:
        # Skip important system scripts
        if f.name in ['consolidate_scripts.py', 'fast_track.py', 'report_memory_status.py', 'serena_audit.py']:
            continue
            
        # Handle residuals
        if any(f.name.endswith(ext) for ext in archive_extensions):
            print(f"📦 Archiving residual: {f.name}")
            shutil.move(str(f), str(ARCHIVE_DIR / f.name))
            continue

        matched = False
        for p in patterns:
            m = re.match(p, f.name)
            if m:
                base = m.group(1) + ".py"
                if base not in groups: groups[base] = []
                groups[base].append(f)
                matched = True
                break
        
        # If no variant pattern but might be a base for others
        if not matched and f.suffix == '.py':
            if f.name not in groups:
                groups[f.name] = []
    
    # Process groups for promotion/archiving
    for base_name, variants in groups.items():
        base_path = SCRIPTS_DIR / base_name
        
        # Collect all related files (base + variants)
        all_related = []
        if base_path.exists():
            all_related.append(base_path)
        all_related.extend(variants)
        
        if len(all_related) <= 1:
            continue
            
        print(f"\n🔄 Consolidating group: {base_name}")
        
        # Sort by "quality"
        def score(f):
            s = 0
            if "_fixed" in f.name: s += 100
            if "_v4" in f.name: s += 40
            if "_v3" in f.name: s += 30
            if "_v2" in f.name: s += 20
            if "_backup" in f.name or "_old" in f.name: s -= 50
            s += f.stat().st_mtime / 1e9 # Tie-break with mtime
            return s
            
        all_related.sort(key=score, reverse=True)
        best_variant = all_related[0]
        
        # Archive others
        for f in all_related:
            if f == best_variant:
                continue
            
            target_name = f.name
            if target_name == base_name:
                target_name = f.name + ".orig"
                
            print(f"📦 Archiving: {f.name} -> archive/{target_name}")
            shutil.move(str(f), str(ARCHIVE_DIR / target_name))
            
        # Promote best if it's not already the base_name
        if best_variant.name != base_name:
            print(f"🚀 Promoting {best_variant.name} to {base_name}")
            shutil.move(str(best_variant), str(base_path))
        else:
            print(f"✅ {base_name} is already the best version.")

    print("\n✅ Mass Cleanup Complete.")

if __name__ == "__main__":
    mass_cleanup()
