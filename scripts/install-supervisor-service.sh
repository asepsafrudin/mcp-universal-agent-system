#!/bin/bash
echo "⚙️  Installing MCP Supervisor Systemd Service..."
sudo cp /home/aseps/MCP/infrastructure/systemd/mcp-supervisor.service /etc/systemd/system/
sudo cp /home/aseps/MCP/infrastructure/systemd/mcp-supervisor.timer /etc/systemd/system/

echo "🔄 Reloading systemd daemon..."
sudo systemctl daemon-reload

echo "🕒 Enabling and starting timer..."
sudo systemctl enable mcp-supervisor.timer
sudo systemctl start mcp-supervisor.timer

echo "✅ Installed! Supervisor Agent will now run daily at 06:00 AM."
echo "   To check status: systemctl status mcp-supervisor.timer"
echo "   To check logs: cat /home/aseps/MCP/logs/supervisor_agent.log"
