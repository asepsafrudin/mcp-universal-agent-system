#!/bin/bash
set -e

HEADER="<!-- Adapted from affaan-m/ECC (MIT) — https://github.com/affaan-m/ECC -->"
INTEGRATION_INFO="\n## Integrasi MCP\nSkill ini diadaptasi dari ECC dan digunakan on-demand oleh AI Orchestrator atau dirujuk melalui Knowledge Base PUU. Tidak dijalankan secara auto-loading untuk menjaga efisiensi context window.\n"

SKILLS=(
  "coding-standards"
  "tdd-workflow"
  "e2e-testing"
  "security-review"
  "backend-patterns"
  "frontend-patterns"
  "postgres-patterns"
  "database-migrations"
  "deployment-patterns"
  "docker-patterns"
  "mcp-server-patterns"
  "article-writing"
)

mkdir -p /home/aseps/MCP/.agents/skills

for SKILL in "${SKILLS[@]}"; do
  SRC="/home/aseps/temp-ecc-reference/skills/$SKILL"
  if [ -d "$SRC" ]; then
    echo "Processing $SKILL..."
    DEST="/home/aseps/MCP/.agents/skills/ecc-$SKILL"
    mkdir -p "$DEST"
    cp -r "$SRC"/* "$DEST/"
    
    # Prepend header and append integration info to SKILL.md
    if [ -f "$DEST/SKILL.md" ]; then
      # Inject header at the top
      sed -i "1s|^|$HEADER\n|" "$DEST/SKILL.md"
      # Append integration info
      echo -e "$INTEGRATION_INFO" >> "$DEST/SKILL.md"
    elif [ -f "$DEST/README.md" ]; then
      sed -i "1s|^|$HEADER\n|" "$DEST/README.md"
      echo -e "$INTEGRATION_INFO" >> "$DEST/README.md"
    fi
  else
    echo "Warning: Skill $SKILL not found in ECC repo at $SRC"
  fi
done

echo "Done copying skills."
