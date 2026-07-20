#!/usr/bin/env python3
import os

MCP_DIR = "/home/aseps/MCP"

SKILLS = [
  "coding-standards", "tdd-workflow", "e2e-testing", "security-review",
  "backend-patterns", "frontend-patterns", "postgres-patterns",
  "database-migrations", "deployment-patterns", "docker-patterns",
  "mcp-server-patterns", "article-writing"
]

PERSONAS = [
  "planner.md", "code-reviewer.md", "architect.md", "tdd-guide.md",
  "security-reviewer.md", "build-error-resolver.md", "python-reviewer.md",
  "typescript-reviewer.md"
]

def check_skills():
    missing = []
    no_header = []
    for skill in SKILLS:
        skill_dir = f"{MCP_DIR}/.agents/skills/ecc-{skill}"
        if not os.path.isdir(skill_dir):
            missing.append(skill)
            continue
        
        md_file = f"{skill_dir}/SKILL.md"
        if not os.path.exists(md_file):
            md_file = f"{skill_dir}/README.md"
            if not os.path.exists(md_file):
                missing.append(f"{skill} (no md file)")
                continue
                
        with open(md_file, "r") as f:
            content = f.read()
            if "Adapted from affaan-m/ECC" not in content:
                no_header.append(skill)
                
    if missing:
        print(f"❌ Missing skills: {missing}")
    else:
        print("✅ All 12 skills exist.")
        
    if no_header:
        print(f"❌ Missing header in skills: {no_header}")
    else:
        print("✅ All skills have attribution headers.")
        
def check_personas():
    missing = []
    for p in PERSONAS:
        p_path = f"{MCP_DIR}/services/ai-orchestrator/personas/{p}"
        if not os.path.exists(p_path):
            missing.append(p)
            
    if missing:
        print(f"❌ Missing personas: {missing}")
    else:
        print("✅ All 8 personas exist.")

if __name__ == "__main__":
    print("=== Validation ECC Integration ===")
    check_skills()
    check_personas()
    
    notice_path = f"{MCP_DIR}/NOTICE-ECC.md"
    if os.path.exists(notice_path):
        print("✅ NOTICE-ECC.md exists.")
    else:
        print("❌ NOTICE-ECC.md missing.")
