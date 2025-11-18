#!/usr/bin/env python3
import subprocess
import os
import time

from autoproto import find_external_drive



def setup_virtual_display():
    print("Scanner Running display ready on :0")
    external_drive_path = find_external_drive()
    print(f"External drive found at: {external_drive_path}")
    return external_drive_path

if __name__ == "__main__":
    external_drive_path = setup_virtual_display()  # Capture the returned path
    with open('/tmp/external_drive_path.txt', 'w') as f:
        f.write(external_drive_path)
    subprocess.run(['python3', '/home/kw/Desktop/newcly_a/excel_upload_server.py'])