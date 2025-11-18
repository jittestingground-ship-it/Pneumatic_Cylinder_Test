import os

def find_external_drive():
    """Find external drive on Linux systems."""
    # Common Linux mount points for external drives - check broader locations first
    mount_points = ["/media", "/mnt", "/media/kw"]  # /media will catch drives mounted under any user
    for mount_point in mount_points:
        if os.path.exists(mount_point):
            try:
                for entry in os.listdir(mount_point):
                    drive_path = os.path.join(mount_point, entry)
                    if os.path.ismount(drive_path):
                        return drive_path
            except PermissionError:
                continue
    # No fallback - return None if no external drive found
    return None

# Usage example:
if __name__ == "__main__":
    external_drive_path = find_external_drive()
    if external_drive_path:
        print(external_drive_path)
    else:
        print("Error: No external drive found. Please connect and mount an external drive.")