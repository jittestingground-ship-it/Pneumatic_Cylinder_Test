import socket
import time
import subprocess
import os

os.environ['DISPLAY'] = ':0'

# Wait for port 5000 to be open, then launch system monitor
PORT = 5000
MONITOR_CMD = ['python3', '/home/kw/Desktop/newcly_a/system_monitor_qt.py']

while True:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(('localhost', PORT)) == 0:
            subprocess.Popen(MONITOR_CMD)
            break
    time.sleep(2)


