#!/bin/bash

# Find the IP address (prefer Wi-Fi, fallback to ethernet)
IP_ADDRESS=""

# Try to get Wi-Fi IP first (usually starts with 192.168.1.x)
WIFI_IP=$(ip route get 8.8.8.8 2>/dev/null | grep -oP 'src \K[0-9.]+' | head -1)
if [[ $WIFI_IP =~ ^192\.168\.1\. ]]; then
    IP_ADDRESS=$WIFI_IP
else
    # Fallback to any available IP
    IP_ADDRESS=$(hostname -I | awk '{print $1}')
fi

# If no IP found, use localhost
if [ -z "$IP_ADDRESS" ]; then
    IP_ADDRESS="localhost"
fi

# Open dashboard in default browser
DASHBOARD_URL="http://$IP_ADDRESS:5050/dashboard"
echo "Opening dashboard at: $DASHBOARD_URL"

# Try to open with Firefox first, then fallback to xdg-open
echo "DEBUG: IP_ADDRESS=$IP_ADDRESS"
echo "DEBUG: DASHBOARD_URL=$DASHBOARD_URL"
if command -v firefox >/dev/null 2>&1; then
    firefox "$DASHBOARD_URL" &
else
    xdg-open "$DASHBOARD_URL"
fi