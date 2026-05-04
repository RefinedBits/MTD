import os
from PIL import ImageFont

SETTINGS_FILE = "settings.json"
NOTES_FILE    = os.path.join(os.path.expanduser("~"), "Desktop", "notes.txt")
MDL2_FONT     = r"C:\Windows\Fonts\segmdl2.ttf"
SEGOE_UI      = r"C:\Windows\Fonts\segoeui.ttf"

MDL2 = {
    "menu":   "",   # GlobalNavButton  - hamburger
    "camera": "",   # Camera           - photo camera
    "record": "",   # Video            - video camera
    "notes":  "",   # Page
    "gear":   "",   # Settings
    "close":  "",   # Cancel / X
}

# Fonts are loaded from disk once and reused on every subsequent call.
_FONT_CACHE: dict = {}

def get_font(path, size):
    key = (path, size)
    if key not in _FONT_CACHE:
        try:    _FONT_CACHE[key] = ImageFont.truetype(path, size)
        except: _FONT_CACHE[key] = None
    return _FONT_CACHE[key]


SILVER   = (210, 210, 210, 255)
SILVER_H = (240, 240, 240, 255)
ICON_C   = (35,  35,  35,  255)
LABEL_C  = (70,  70,  70,  255)
RED_REC  = (220, 50,  50,  255)

UI_FONT   = ("Segoe UI", 9)
UI_BOLD   = ("Segoe UI", 10, "bold")
PANEL     = "#141414"
MID       = "#1e1e1e"
SILVER_TK = "#D2D2D2"
SDIM      = "#888888"
SHI       = "#F0F0F0"
