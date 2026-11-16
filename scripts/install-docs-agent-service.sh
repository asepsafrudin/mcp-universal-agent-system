#!/bin/bash
echo "📚 Installing MCP Docs & LTM Maintainer Systemd Service..."
sudo cp /home/aseps/MCP/infrastructure/systemd/mcp-docs-agent.service /etc/systemd/system/
sudo cp /home/aseps/MCP/infrastructure/systemd/mcp-docs-agent.timer /etc/systemd/system/

echo "🔄 Reloading systemd daemon..."
sudo systemctl daemon-reload

echo "🕒 Enabling and starting timer..."
sudo systemctl enable mcp-docs-agent.timer
sudo systemctl start mcp-docs-agent.timer

echo "✅ Installed! Docs & LTM Agent will run every Sunday at 02:00 AM."
echo "   To check status: systemctl status mcp-docs-agent.timer"
echo "   To check logs: cat /home/aseps/MCP/logs/docs_agent.log"
echo "   To run manually: sudo systemctl start mcp-docs-agent.service"
