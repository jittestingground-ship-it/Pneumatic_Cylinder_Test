#!/bin/bash
# Setup script for Pneumatic_Cylinder_Test on a new Raspberry Pi

set -e

# 1. System packages
sudo apt-get update
sudo apt-get install -y python3 python3-pip python3-venv git libnss3 libatk-bridge2.0-0 libgtk-3-0 libxss1 libasound2 sqlite3

# 2. Python virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate

# 3. Python packages
if [ -f requirements.txt ]; then
    pip install -r requirements.txt
else
    pip install flask h5py numpy pymodbus pyserial playwright
fi

# 4. Playwright browsers
playwright install
playwright install chromium

# 5. Reminder for external drive
cat <<EOF

---
Setup complete!
- Make sure your external drive is mounted at the correct path (e.g., /media/kw/Seagate Expansion Drive)
- Copy all your project files and data folders to the new Pi
- Update any device paths or configs if needed
- To activate your environment in the future: source venv/bin/activate
---
EOF
