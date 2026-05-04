"""Settings load / save."""
import os, json
from constants import SETTINGS_FILE


def load_settings():
    default = {
        "save_path":    os.path.join(os.path.expanduser("~"), "Desktop", "Screenshots"),
        "auto_copy":    True,
        "auto_save":    True,
        "open_in_paint": False,
        "win_x":        1100,
        "win_y":        500,
    }
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE) as f:
                return {**default, **json.load(f)}
        except Exception:
            pass
    return default


def save_settings(s):
    with open(SETTINGS_FILE, "w") as f:
        json.dump(s, f, indent=2)
