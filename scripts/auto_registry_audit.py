import re
import pathlib
import json

ROOT = pathlib.Path("/home/aseps/MCP")
SQL_PATTERN = re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE|TRUNCATE)\b", re.IGNORECASE)

def find_sql_scripts():
    scripts = []
    for py in ROOT.rglob("*.py"):
***REMOVED***
            text = py.read_text(encoding="utf-8")
            if SQL_PATTERN.search(text):
                scripts.append(str(py))
        except Exception:
            continue
    return scripts

def load_registry():
    reg_path = ROOT / "korespondensi-server/docs/SCRIPTS_REGISTRY.md"
    return reg_path.read_text(encoding="utf-8")

def main():
    sql_scripts = set(find_sql_scripts())
    registry_content = load_registry()
    listed = set(re.findall(r"`([^`]+\\.py)`", registry_content))
    missing = sql_scripts - listed
    extra = listed - sql_scripts
    report = {
        "total_sql_scripts": len(sql_scripts),
        "listed_in_registry": len(listed),
        "missing_from_registry": sorted(missing),
        "extra_in_registry": sorted(extra),
    }
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    main()