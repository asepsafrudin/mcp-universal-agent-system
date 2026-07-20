#!/bin/bash
set -e

HEADER="<!-- Adapted from affaan-m/ECC (MIT) — https://github.com/affaan-m/ECC -->"

mkdir -p /home/aseps/MCP/.agents/rules/ecc/common
mkdir -p /home/aseps/MCP/.agents/rules/ecc/typescript
mkdir -p /home/aseps/MCP/.agents/rules/ecc/python

for CATEGORY in common typescript python; do
  for FILE in /home/aseps/temp-ecc-reference/rules/$CATEGORY/*.md; do
    BASENAME=$(basename "$FILE")
    # Filter noise for GHS/WA bot ecosystem (skip hooks and agent specifics)
    if [ "$BASENAME" != "hooks.md" ] && [ "$BASENAME" != "agents.md" ]; then
      DEST="/home/aseps/MCP/.agents/rules/ecc/$CATEGORY/$BASENAME"
      cp "$FILE" "$DEST"
      sed -i "1s|^|$HEADER\n|" "$DEST"
    else
      echo "Skipping $BASENAME to reduce RAG noise."
    fi
  done
done
echo "Rules copied."
