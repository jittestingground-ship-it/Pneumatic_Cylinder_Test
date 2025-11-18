import json
import os

STATE_FILE = "email_toggle_state.json"

def save_email_toggle_state(is_on):
    with open(STATE_FILE, "w") as f:
        json.dump({"email_on": is_on}, f)

def load_email_toggle_state():
    if not os.path.exists(STATE_FILE):
        return True  # Default to ON if file doesn't exist
    try:
        with open(STATE_FILE, "r") as f:
            data = json.load(f)
            return data.get("email_on", True)
    except Exception:
        return True  # Default to ON if file is corrupt
