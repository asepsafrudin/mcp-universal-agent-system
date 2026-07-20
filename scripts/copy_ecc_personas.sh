#!/bin/bash
set -e

HEADER="<!-- Adapted from affaan-m/ECC (MIT) — https://github.com/affaan-m/ECC -->"

PERSONAS=(
  "planner.md"
  "code-reviewer.md"
  "architect.md"
  "tdd-guide.md"
  "security-reviewer.md"
  "build-error-resolver.md"
  "python-reviewer.md"
  "typescript-reviewer.md"
)

mkdir -p /home/aseps/MCP/services/ai-orchestrator/personas

for PERSONA in "${PERSONAS[@]}"; do
  SRC="/home/aseps/temp-ecc-reference/agents/$PERSONA"
  if [ -f "$SRC" ]; then
    echo "Processing persona $PERSONA..."
    DEST="/home/aseps/MCP/services/ai-orchestrator/personas/$PERSONA"
    cp "$SRC" "$DEST"
    sed -i "1s|^|$HEADER\n|" "$DEST"
  else
    echo "Warning: Persona $PERSONA not found in ECC repo."
  fi
done

echo "Personas copied."
