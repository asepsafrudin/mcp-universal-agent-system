#!/bin/bash
# rotate_logs.sh - Rotate korespondensi-server logs using local logrotate config

CONFIG_FILE="/home/aseps/MCP/korespondensi-server/configs/logrotate.conf"
STATE_FILE="/home/aseps/MCP/korespondensi-server/logs/logrotate.state"

if [ ! -f "$CONFIG_FILE" ]; then
    echo "Error: Config file not found at $CONFIG_FILE"
    exit 1
fi

/usr/sbin/logrotate "$CONFIG_FILE" --state "$STATE_FILE" --verbose
echo "Log rotation completed at $(date)"
