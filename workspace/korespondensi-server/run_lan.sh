#!/bin/bash
# LAN Access Script for Korespondensi Web Hub

LAN_IP=$(ip route get 8.8.8.8 | awk '{print $7; exit}')
echo "LAN IP: $LAN_IP"

# Start/Restart services
systemctl restart korespondensi-server.service

# Tail logs
tail -f logs/web_app.log logs/main.log
