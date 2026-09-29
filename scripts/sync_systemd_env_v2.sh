#!/usr/bin/env bash
# sync_systemd_env_v2.sh — Install the TASK-154 credential-wiring fixes into systemd.
#
# WHY THIS EXISTS
# TASK-154 consolidated every credential into /home/aseps/MCP/config/env/.
# The repo copies of the unit files were updated, but the *installed* units in
# /etc/systemd/system/ were not — they still load /home/aseps/MCP/.env.
# Because they are owned by root, an agent cannot update them without sudo
# (forbidden by .clinerules §7). This script is the human-run step.
#
# Until this runs, root /home/aseps/MCP/.env MUST NOT be renamed/removed —
# 7 installed units still reference it without the optional `-` prefix, so a
# missing file would make those services fail to start.
#
# Usage:
#   bash scripts/sync_systemd_env_v2.sh            # dry-run (no sudo needed)
#   sudo bash scripts/sync_systemd_env_v2.sh --apply
set -euo pipefail

REPO_ROOT="/home/aseps/MCP"
UNIT_DIR="/etc/systemd/system"
DRY_RUN=1

if [[ "${1:-}" == "--apply" ]]; then
    DRY_RUN=0
fi

# installed unit name  ->  repo source (relative to REPO_ROOT)
declare -A MAP=(
    ["mcp-unified.service"]="core/mcp-unified/mcp-unified.service"
    ["mcp-telegram-bot.service"]="core/mcp-unified/integrations/telegram/mcp-telegram-bot.service"
    ["mcp-ai-orchestrator.service"]="infrastructure/systemd/mcp-ai-orchestrator.service"
    ["whatsapp-bot-ai.service"]="infrastructure/systemd/whatsapp-bot-ai.service"
    ["whatsapp-briefing.service"]="infrastructure/systemd/whatsapp-briefing.service"
    ["korespondensi-server.service"]="workspace/korespondensi-server/korespondensi-server.service"
    ["living-archive.service"]="infrastructure/systemd/living-archive.service"
)

echo "=== TASK-154 systemd env wiring sync ==="
if [[ "${DRY_RUN}" == "1" ]]; then
    echo "MODE: dry-run (pass --apply to write)"
else
    echo "MODE: APPLY"
    if [[ "${EUID}" -ne 0 ]]; then
        echo "ERROR: --apply requires root. Re-run with sudo." >&2
        exit 1
    fi
fi

echo
printf '%-32s %-46s %s\n' "INSTALLED UNIT" "REPO SOURCE" "ENV LINES BEFORE -> AFTER"
printf '%-32s %-46s %s\n' "------------------------------" "--------------------------------------------" "-----------------------"

changes=0
for unit in "${!MAP[@]}"; do
    src="${REPO_ROOT}/${MAP[$unit]}"
    dst="${UNIT_DIR}/${unit}"

    if [[ ! -f "$src" ]]; then
        printf '%-32s %-46s %s\n' "$unit" "${MAP[$unit]}" "SOURCE MISSING - skipped"
        continue
    fi

    before="-"
    if [[ -f "$dst" ]]; then
        # NOTE: `grep -c` prints 0 AND exits 1 when there are no matches, so
        # `|| echo 0` would append a second line. Assign first, then default.
        before=$(grep -c 'config/env/.env' "$dst" 2>/dev/null) || before=0
    fi
    after=$(grep -c 'config/env/.env' "$src" 2>/dev/null) || after=0
    root_refs=$(grep -c 'MCP/\.env' "$src" 2>/dev/null) || root_refs=0

    status="ok"
    if [[ "$root_refs" != "0" ]]; then
        status="REPO STILL HAS ROOT .env REF"
    fi
    printf '%-32s %-46s %s (root refs=%s) %s\n' "$unit" "${MAP[$unit]}" "${before} -> ${after}" "$root_refs" "$status"

    if [[ "$before" != "$after" || ! -f "$dst" ]]; then
        changes=$((changes + 1))
        if [[ "${DRY_RUN}" == "0" ]]; then
            install -m 644 -o root -g root "$src" "$dst"
            echo "    installed: $dst"
        fi
    fi
done

echo
echo "units needing update: ${changes}"

if [[ "${DRY_RUN}" == "1" ]]; then
    echo
    echo "Dry-run complete. To apply:"
    echo "    sudo bash scripts/sync_systemd_env_v2.sh --apply"
    exit 0
fi

echo
echo "Reloading systemd and restarting affected services..."
systemctl daemon-reload

for unit in "${!MAP[@]}"; do
    name="${unit%.service}"
    if systemctl list-unit-files "${unit}" >/dev/null 2>&1 && systemctl is-enabled "${unit}" >/dev/null 2>&1; then
        if systemctl restart "${name}"; then
            echo "  restarted ${name}"
        else
            echo "  WARN: failed to restart ${name} - check: journalctl -u ${name} -n 50" >&2
        fi
    else
        echo "  skipped ${name} (not enabled)"
    fi
done

echo
echo "DONE. Verify with:"
echo "    grep -rl 'MCP/\\.env' /etc/systemd/system/*.service   # expect no output"
echo
echo "Only AFTER the above is clean may /home/aseps/MCP/.env be renamed to"
echo ".env.deprecated.YYYYMMDD (rollback copy, do not delete)."