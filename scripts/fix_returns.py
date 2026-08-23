import re
import glob

def fix_returns(filepath):
    with open(filepath, "r") as f:
        lines = f.readlines()
        
    for i in range(len(lines)):
        line = lines[i]
        # Look for a lone """ that might be a scrubbed return False
        if '"""' in line and line.strip() == '"""':
            # Check previous 5 lines for logger.error or print or except
            is_return = False
            for j in range(i-1, max(-1, i-5), -1):
                prev = lines[j].strip()
                if not prev: continue
                if prev.startswith("logger.") or prev.startswith("print(") or prev.startswith("except ") or "return " in prev or "await " in prev or prev.startswith("pass"):
                    is_return = True
                    break
                # if we hit another block start, stop
                if prev.endswith(":"):
                    if prev.startswith("except"): is_return = True
                    break
            
            # Special case for settings.py and config.py where return None or raise might be it
            if "raise " in lines[i-1]: is_return = True
            
            if is_return:
                # Replace """ with return False
                indent = line[:len(line) - len(line.lstrip())]
                # exception for daily_report_service
                ret_val = "return False"
                if "daily_report_service" in filepath:
                    ret_val = "return True"
                lines[i] = indent + ret_val + "\n"

    with open(filepath, "w") as f:
        f.writelines(lines)

files = glob.glob("services/telegram-bot/**/*.py", recursive=True) + glob.glob("services/ai-orchestrator/**/*.py", recursive=True)
for f in files:
    fix_returns(f)
