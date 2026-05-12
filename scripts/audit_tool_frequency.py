import os
import json
from collections import Counter

BRAIN_DIR = "/home/aseps/.gemini/antigravity/brain"

def audit_tools():
    tool_counter = Counter()
    command_counter = Counter()
    total_convs = 0
    total_steps = 0

    if not os.path.exists(BRAIN_DIR):
        print(f"Error: {BRAIN_DIR} not found.")
        return

    for conv_id in os.listdir(BRAIN_DIR):
        conv_path = os.path.join(BRAIN_DIR, conv_id)
        if not os.path.isdir(conv_path):
            continue
            
        overview_path = os.path.join(conv_path, ".system_generated", "logs", "overview.txt")
        if not os.path.exists(overview_path):
            continue
            
        total_convs += 1
        with open(overview_path, 'r') as f:
            for line in f:
                total_steps += 1
        ***REMOVED***
                    data = json.loads(line)
                    if "tool_calls" in data and data["tool_calls"]:
                        for call in data["tool_calls"]:
                            tool_name = call.get("name")
                            if tool_name:
                                tool_counter[tool_name] += 1
                                if tool_name == "run_command":
                                    cmd = call.get("args", {}).get("CommandLine", "")
                                    if cmd:
                                        # Clean up command (remove specific paths/ids if possible or just group)
                                        # For now, literal match
                                        command_counter[cmd] += 1
                except json.JSONDecodeError:
                    continue

    print(f"=== TOOL & COMMAND FREQUENCY AUDIT ===")
    print(f"Total Conversations Audited: {total_convs}")
    print(f"Total Log Steps Processed: {total_steps}")
    print("\nTop 10 Most Frequent Tools:")
    for tool, count in tool_counter.most_common(10):
        print(f"- {tool}: {count}")
    
    print("\nTop 10 Most Frequent Shell Commands (run_command):")
    for cmd, count in command_counter.most_common(10):
        print(f"- {cmd[:100]}{'...' if len(cmd)>100 else ''}: {count}")
    print("=============================")

if __name__ == "__main__":
    audit_tools()
