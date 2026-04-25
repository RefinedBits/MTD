import tkinter as tk
from tkinter import filedialog, messagebox
import math
import os
import json
from PIL import Image, ImageDraw, ImageFont, ImageGrab, ImageTk
from datetime import datetime
import win32clipboard
from io import BytesIO
import threading
import time

try:
    import cv2
    import numpy as np
    import mss as _mss
    HAS_RECORDING = True
except ImportError:
    HAS_RECORDING = False

SETTINGS_FILE = "settings.json"
NOTES_FILE    = os.path.join(os.path.expanduser("~"), "Desktop", "notes.txt")
EMOJI_FONT    = r"C:\Windows\Fonts\seguiemj.ttf"

# ── Palette ───────────────────────────────────────────────────────────────────
BG_KEY  = "white"   # tkinter transparentcolor
DARK    = "#0f0f0f"
MID     = "#1c1c1c"
PANEL   = "#141414"
SILVER  = "#C0C0C0"
SDIM    = "#7a7a7a"
SHI     = "#E8E8E8"
RED_REC = "#CC3333"

UI_FONT  = ("Segoe UI", 9)
UI_BOLD  = ("Segoe UI", 10, "bold")
LBL_FONT = ("Segoe UI", 7)


# ── PIL helpers ───────────────────────────────────────────────────────────────
def _hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _circle_img(radius, fill, outline, ow=1, emoji=None):
    """
    Anti-aliased circle rendered at 4× and downsampled.
    Optionally draws a colored emoji (requires seguiemj.ttf) centered in the circle.
    Returns (ImageTk.PhotoImage, pixel_size).
    White background → transparent via tkinter transparentcolor.
    """
    pad  = max(6, ow + 4)
    size = (radius + pad) * 2
    sc   = 4
    big  = size * sc

    # --- circle layer on transparent RGBA ---
    circ_layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(circ_layer)
    m = pad * sc
    d.ellipse(
        [m, m, big - m, big - m],
        fill=_hex_rgb(fill) + (255,),
        outline=_hex_rgb(outline) + (255,),
        width=ow * sc,
    )

    # --- composite circle onto white background ---
    base = Image.new("RGBA", (big, big), (255, 255, 255, 255))
    base.alpha_composite(circ_layer)

    # --- colored emoji layer ---
    if emoji and os.path.exists(EMOJI_FONT):
        try:
            fsize    = max(8, int(radius * 0.88 * sc))
            font     = ImageFont.truetype(EMOJI_FONT, fsize)
            ico      = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            id_      = ImageDraw.Draw(ico)
            bbox     = id_.textbbox((0, 0), emoji, font=font, embedded_color=True)
            tw, th   = bbox[2] - bbox[0], bbox[3] - bbox[1]
            tx       = (big - tw) // 2 - bbox[0]
            ty       = (big - th) // 2 - bbox[1]
            id_.text((tx, ty), emoji, font=font, embedded_color=True)
            base.alpha_composite(ico)
        except Exception:
            pass

    result = base.convert("RGB").resize((size, size), Image.LANCZOS)
    return ImageTk.PhotoImage(result), size


# ── Settings ──────────────────────────────────────────────────────────────────
def load_settings():
    default = {
        "save_path":     os.path.join(os.path.expanduser("~"), "Desktop", "Screenshots"),
        "auto_copy":     True,
        "auto_save":     True,
        "open_in_paint": False,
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


# ── Settings window ───────────────────────────────────────────────────────────
class SettingsWindow:
    def __init__(self, settings, on_save):
        self.settings = settings.copy()
        self.on_save  = on_save

        win = tk.Toplevel()
        win.title("Settings")
        win.geometry("400x295")
        win.resizable(False, False)
        win.attributes("-topmost", True)
        win.config(bg=PANEL)

        tk.Label(win, text="Settings", font=UI_BOLD,
                 bg=PANEL, fg=SILVER).pack(pady=(16, 8))
        tk.Frame(win, bg=SDIM, height=1).pack(fill="x", padx=18)

        pf = tk.Frame(win, bg=PANEL)
        pf.pack(fill="x", padx=22, pady=12)
        tk.Label(pf, text="Save Path", font=UI_FONT,
                 bg=PANEL, fg=SILVER, width=14, anchor="w").pack(side="left")
        self.path_var = tk.StringVar(value=self.settings["save_path"])
        tk.Entry(pf, textvariable=self.path_var, font=("Segoe UI", 8),
                 width=22, bg=MID, fg=SILVER, insertbackground=SILVER,
                 relief="flat", bd=3).pack(side="left", padx=(0, 6))
        tk.Button(pf, text="Browse", font=("Segoe UI", 8),
                  bg=MID, fg=SILVER, relief="flat", padx=6,
                  activebackground="#2a2a2a", activeforeground=SHI,
                  command=self._browse).pack(side="left")

        self._row(win, "Auto Save to Disk",      "save_var",  settings.get("auto_save", True))
        self._row(win, "Auto Copy to Clipboard", "copy_var",  settings["auto_copy"])
        self._row(win, "Open in Paint",          "paint_var", settings["open_in_paint"])

        tk.Frame(win, bg=SDIM, height=1).pack(fill="x", padx=18, pady=10)
        tk.Button(win, text="Save", font=UI_BOLD,
                  bg=MID, fg=SILVER, relief="flat", padx=22, pady=6,
                  activebackground="#2a2a2a", activeforeground=SHI,
                  command=lambda: self._save(win)).pack()

    def _row(self, win, label, attr, val):
        f = tk.Frame(win, bg=PANEL)
        f.pack(fill="x", padx=22, pady=4)
        tk.Label(f, text=label, font=UI_FONT,
                 bg=PANEL, fg=SILVER, width=24, anchor="w").pack(side="left")
        var = tk.BooleanVar(value=val)
        setattr(self, attr, var)
        tk.Checkbutton(f, variable=var, bg=PANEL, fg=SILVER,
                       selectcolor=MID, activebackground=PANEL).pack(side="left")

    def _browse(self):
        folder = filedialog.askdirectory()
        if folder:
            self.path_var.set(folder)

    def _save(self, win):
        self.settings["save_path"]     = self.path_var.get()
        self.settings["auto_copy"]     = self.copy_var.get()
        self.settings["auto_save"]     = self.save_var.get()
        self.settings["open_in_paint"] = self.paint_var.get()
        self.on_save(self.settings)
        win.destroy()


# ── Preview window ────────────────────────────────────────────────────────────
class PreviewWindow:
    def __init__(self, image, filepath, open_in_paint):
        win = tk.Toplevel()
        win.title("Screenshot")
        win.attributes("-topmost", True)
        win.config(bg=PANEL)
        win.resizable(False, False)

        thumb = image.copy()
        thumb.thumbnail((480, 300))
        photo = ImageTk.PhotoImage(thumb)
        win._photo = photo

        tk.Label(win, image=photo, bg=PANEL).pack(padx=14, pady=(14, 6))
        short = filepath if len(filepath) < 55 else "..." + filepath[-52:]
        tk.Label(win, text=f"Saved: {short}",
                 font=("Segoe UI", 8), bg=PANEL, fg=SDIM).pack(pady=(0, 6))

        bf = tk.Frame(win, bg=PANEL)
        bf.pack(pady=(0, 14))
        for label, cmd in [
            ("Open File",   lambda: os.startfile(filepath)),
            ("Open Folder", lambda: os.startfile(os.path.dirname(filepath))),
            ("Close",       win.destroy),
        ]:
            tk.Button(bf, text=label, font=UI_FONT,
                      bg=MID, fg=SILVER, relief="flat", padx=10, pady=5,
                      activebackground="#2a2a2a", activeforeground=SHI,
                      command=cmd).pack(side="left", padx=5)

        if open_in_paint:
            os.system(f'mspaint "{filepath}"')


# ── Notes window ──────────────────────────────────────────────────────────────
class NotesWindow:
    def __init__(self):
        win = tk.Toplevel()
        win.title("Notes")
        win.geometry("520x420")
        win.attributes("-topmost", True)
        win.config(bg=PANEL)

        tk.Label(win, text="Notes", font=UI_BOLD,
                 bg=PANEL, fg=SILVER).pack(pady=(14, 6))
        tk.Frame(win, bg=SDIM, height=1).pack(fill="x", padx=18)

        self.text = tk.Text(
            win, font=("Segoe UI", 10), bg=MID, fg=SILVER,
            insertbackground=SILVER, relief="flat",
            padx=10, pady=8, wrap="word",
            selectbackground="#2e2e2e", selectforeground=SHI,
        )
        self.text.pack(fill="both", expand=True, padx=16, pady=10)

        if os.path.exists(NOTES_FILE):
            try:
                with open(NOTES_FILE, encoding="utf-8") as f:
                    self.text.insert("1.0", f.read())
            except Exception:
                pass

        bf = tk.Frame(win, bg=PANEL)
        bf.pack(pady=(0, 14))
        tk.Button(bf, text="Save", font=UI_FONT,
                  bg=MID, fg=SILVER, relief="flat", padx=14, pady=5,
                  activebackground="#2a2a2a", activeforeground=SHI,
                  command=self._save).pack(side="left", padx=5)
        tk.Button(bf, text="Clear", font=UI_FONT,
                  bg=MID, fg=SDIM, relief="flat", padx=14, pady=5,
                  activebackground="#2a2a2a", activeforeground=SHI,
                  command=lambda: self.text.delete("1.0", "end")).pack(side="left", padx=5)

        win.protocol("WM_DELETE_WINDOW", lambda: (self._save(), win.destroy()))

    def _save(self):
        try:
            with open(NOTES_FILE, "w", encoding="utf-8") as f:
                f.write(self.text.get("1.0", "end-1c"))
        except Exception:
            pass


# ── Recorder ──────────────────────────────────────────────────────────────────
class Recorder:
    def __init__(self, save_path, on_done):
        self.save_path = save_path
        self.on_done   = on_done
        self._running  = False

    def start(self):
        self._running = True
        threading.Thread(target=self._run, daemon=True).start()

    def stop(self):
        self._running = False

    def _run(self):
        ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
        os.makedirs(self.save_path, exist_ok=True)
        filepath = os.path.join(self.save_path, f"recording_{ts}.mp4")
        with _mss.mss() as sct:
            mon = sct.monitors[1]
            w, h = mon["width"], mon["height"]
            out  = cv2.VideoWriter(
                filepath,
                cv2.VideoWriter_fourcc(*"mp4v"),
                15.0, (w, h),
            )
            while self._running:
                out.write(cv2.cvtColor(np.array(sct.grab(mon)), cv2.COLOR_BGRA2BGR))
                time.sleep(1 / 15)
            out.release()
        self.on_done(filepath)


# ── Floating dot ──────────────────────────────────────────────────────────────
class FloatingDot:
    SIZE           = 320
    DOT_R          = 24
    NODE_R         = 22
    NODE_DIST      = 90
    ANGLES         = [210, 250, 290, 330]
    EXPAND_FRAMES  = 14
    COLLAPSE_FRAMES = 10

    ITEMS = [
        ("📷", "Shot",   "take_screenshot"),
        ("⏺",  "Record", "toggle_recording"),
        ("📝", "Notes",  "open_notes"),
        ("⚙",  "Config", "open_settings"),
    ]

    def __init__(self):
        self.settings  = load_settings()
        self.recording = False
        self._recorder = None

        os.makedirs(self.settings["save_path"], exist_ok=True)

        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-transparentcolor", BG_KEY)
        self.root.config(bg=BG_KEY)

        self.expanded    = False
        self._dragging   = False
        self._drag_x     = 0
        self._drag_y     = 0
        self._anim_step  = 0
        self._anim_data  = []
        self._pulse_r    = float(self.DOT_R + 2)
        self._pulse_grow = True

        cx = cy = self.SIZE // 2
        self.cx, self.cy = cx, cy

        self.canvas = tk.Canvas(
            self.root, width=self.SIZE, height=self.SIZE,
            bg=BG_KEY, highlightthickness=0,
        )
        self.canvas.pack()

        # ── Pre-render all PIL images (kept alive as instance attrs) ──────────
        # Main dot
        self._photo_main, _ = _circle_img(self.DOT_R, DARK, SILVER, ow=2)

        # Animation frames: plain circles growing 2→NODE_R
        self._anim_frames = []
        steps = 10
        for i in range(steps):
            r = max(2, int(self.NODE_R * (i + 1) / steps))
            p, _ = _circle_img(r, MID, SILVER, ow=1)
            self._anim_frames.append(p)

        # Node images: circle + colored emoji, normal and hover state
        self._node_normal = []
        self._node_hover  = []
        for icon, _, _ in self.ITEMS:
            n, _ = _circle_img(self.NODE_R, MID,  SILVER, ow=1, emoji=icon)
            h, _ = _circle_img(self.NODE_R, MID,  SHI,    ow=2, emoji=icon)
            self._node_normal.append(n)
            self._node_hover.append(h)

        # ── Canvas items (z-order: pulse ring → main dot → inner dot → rec dot)
        r0 = self.DOT_R + 2
        self._pulse_ring = self.canvas.create_oval(
            cx - r0, cy - r0, cx + r0, cy + r0,
            outline=SDIM, width=1, fill="",
        )
        self._main_img = self.canvas.create_image(cx, cy, image=self._photo_main)
        self._inner    = self.canvas.create_oval(
            cx - 4, cy - 4, cx + 4, cy + 4,
            fill=SILVER, outline="",
        )
        # Blinking red recording indicator (top-right corner of dot)
        self._rec_dot = self.canvas.create_oval(
            cx + 13, cy - 19, cx + 21, cy - 11,
            fill=RED_REC, outline="", state="hidden",
        )

        self.canvas.bind("<ButtonPress-1>",   self._on_press)
        self.canvas.bind("<B1-Motion>",       self._on_motion)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.root.bind("<Escape>",            lambda _: self._collapse_start())
        self.root.bind("<Double-Button-3>",   lambda _: self.root.destroy())

        self.root.geometry(f"{self.SIZE}x{self.SIZE}+1100+500")
        self._pulse()
        self.root.mainloop()

    # ── Pulse ─────────────────────────────────────────────────────────────────
    def _pulse(self):
        if not self.expanded:
            self._pulse_r += 0.45 if self._pulse_grow else -0.45
            if self._pulse_r >= self.DOT_R + 9:
                self._pulse_grow = False
            elif self._pulse_r <= self.DOT_R + 2:
                self._pulse_grow = True
            ratio  = (self._pulse_r - self.DOT_R - 2) / 7
            bright = int(65 + ratio * 115)
            r      = self._pulse_r
            self.canvas.itemconfig(self._pulse_ring,
                                   outline=f"#{bright:02x}{bright:02x}{bright:02x}")
            self.canvas.coords(self._pulse_ring,
                               self.cx - r, self.cy - r,
                               self.cx + r, self.cy + r)
        self.root.after(28, self._pulse)

    # ── Drag ──────────────────────────────────────────────────────────────────
    def _on_press(self, e):
        self._dragging = False
        self._drag_x   = e.x
        self._drag_y   = e.y

    def _on_motion(self, e):
        if abs(e.x - self._drag_x) > 4 or abs(e.y - self._drag_y) > 4:
            self._dragging = True
            x = self.root.winfo_x() + e.x - self._drag_x
            y = self.root.winfo_y() + e.y - self._drag_y
            self.root.geometry(f"{self.SIZE}x{self.SIZE}+{x}+{y}")

    def _on_release(self, _):
        if not self._dragging:
            if not self.expanded:
                self._expand_start()
            else:
                self._collapse_start()

    # ── Expand ────────────────────────────────────────────────────────────────
    def _expand_start(self):
        self.expanded   = True
        self._anim_step = 0
        self._anim_data = []

        for i, (_, name, method) in enumerate(self.ITEMS):
            img_id = self.canvas.create_image(
                self.cx, self.cy, image=self._anim_frames[0],
            )
            lbl_id = self.canvas.create_text(
                self.cx, self.cy + 34,
                text=name, font=LBL_FONT, fill=SDIM, state="hidden",
            )
            self._anim_data.append({
                "img_id": img_id, "lbl_id": lbl_id,
                "idx": i, "method": method,
                "nx": float(self.cx), "ny": float(self.cy),
            })

        self._animate_expand()

    def _animate_expand(self):
        self._anim_step += 1
        ratio = min(self._anim_step / self.EXPAND_FRAMES, 1.0)
        ease  = 1 - (1 - ratio) ** 3

        frame_idx = min(
            int(ease * len(self._anim_frames)),
            len(self._anim_frames) - 1,
        )
        frame = self._anim_frames[frame_idx]

        for i, node in enumerate(self._anim_data):
            angle = math.radians(self.ANGLES[i])
            nx    = self.cx + self.NODE_DIST * ease * math.cos(angle)
            ny    = self.cy + self.NODE_DIST * ease * math.sin(angle)
            node["nx"], node["ny"] = nx, ny
            self.canvas.coords(node["img_id"], nx, ny)
            self.canvas.itemconfig(node["img_id"], image=frame)

        if ratio >= 1.0:
            self._finish_expand()
        else:
            self.root.after(14, self._animate_expand)

    def _finish_expand(self):
        for i, node in enumerate(self._anim_data):
            angle = math.radians(self.ANGLES[i])
            nx    = self.cx + self.NODE_DIST * math.cos(angle)
            ny    = self.cy + self.NODE_DIST * math.sin(angle)
            node["nx"], node["ny"] = nx, ny

            self.canvas.coords(node["img_id"], nx, ny)
            self.canvas.itemconfig(node["img_id"], image=self._node_normal[node["idx"]])
            self.canvas.coords(node["lbl_id"], nx, ny + 34)
            self.canvas.itemconfig(node["lbl_id"], state="normal")
            self._bind_node(node)

    def _bind_node(self, node):
        img_id = node["img_id"]
        lbl_id = node["lbl_id"]
        idx    = node["idx"]
        method = node["method"]

        def on_enter(_):
            try:
                self.canvas.itemconfig(img_id, image=self._node_hover[idx])
            except Exception:
                pass

        def on_leave(_):
            try:
                self.canvas.itemconfig(img_id, image=self._node_normal[idx])
            except Exception:
                pass

        def on_click(_):
            self._collapse_start()
            self.root.after(260, lambda: getattr(self, method)())

        for item in (img_id, lbl_id):
            self.canvas.tag_bind(item, "<Enter>",           on_enter)
            self.canvas.tag_bind(item, "<Leave>",           on_leave)
            self.canvas.tag_bind(item, "<ButtonRelease-1>", on_click)

    # ── Collapse ──────────────────────────────────────────────────────────────
    def _collapse_start(self):
        if not self.expanded:
            return
        self.expanded   = False
        self._anim_step = 0
        for node in self._anim_data:
            self.canvas.itemconfig(node["lbl_id"], state="hidden")
            self.canvas.itemconfig(node["img_id"],
                                   image=self._anim_frames[-1])
        self._animate_collapse()

    def _animate_collapse(self):
        self._anim_step += 1
        ratio = min(self._anim_step / self.COLLAPSE_FRAMES, 1.0)
        ease  = 1 - ratio

        frame_idx = min(
            int(ease * len(self._anim_frames)),
            len(self._anim_frames) - 1,
        )
        frame = self._anim_frames[frame_idx]

        for i, node in enumerate(self._anim_data):
            angle = math.radians(self.ANGLES[i])
            nx    = self.cx + self.NODE_DIST * ease * math.cos(angle)
            ny    = self.cy + self.NODE_DIST * ease * math.sin(angle)
            self.canvas.coords(node["img_id"], nx, ny)
            self.canvas.itemconfig(node["img_id"], image=frame)

        if ratio < 1.0:
            self.root.after(14, self._animate_collapse)
        else:
            self._finish_collapse()

    def _finish_collapse(self):
        for node in self._anim_data:
            self.canvas.delete(node["img_id"])
            self.canvas.delete(node["lbl_id"])
        self._anim_data = []

    # ── Screenshot ────────────────────────────────────────────────────────────
    def take_screenshot(self):
        self.root.withdraw()
        self.root.after(150, self._do_capture)

    def _do_capture(self):
        img      = ImageGrab.grab()
        filepath = None

        if self.settings.get("auto_save", True):
            ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
            filepath = os.path.join(self.settings["save_path"],
                                    f"screenshot_{ts}.png")
            os.makedirs(self.settings["save_path"], exist_ok=True)
            img.save(filepath)

        if self.settings["auto_copy"]:
            self._copy_clipboard(img)

        self.root.deiconify()

        if filepath:
            PreviewWindow(img, filepath, self.settings["open_in_paint"])

    def _copy_clipboard(self, img):
        buf  = BytesIO()
        img.convert("RGB").save(buf, "BMP")
        data = buf.getvalue()[14:]
        buf.close()
        win32clipboard.OpenClipboard()
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data)
        win32clipboard.CloseClipboard()

    # ── Screen recording ──────────────────────────────────────────────────────
    def toggle_recording(self):
        if not HAS_RECORDING:
            messagebox.showwarning("Not available",
                                   "opencv-python and mss are required.")
            return

        if not self.recording:
            self.recording = True
            self.canvas.itemconfig(self._rec_dot, state="normal")
            self._blink_rec()
            self._recorder = Recorder(self.settings["save_path"],
                                      self._on_recording_done)
            self.root.withdraw()
            self.root.after(200, lambda: (self.root.deiconify(),
                                          self._recorder.start()))
        else:
            self.recording = False
            self.canvas.itemconfig(self._rec_dot, state="hidden")
            if self._recorder:
                self._recorder.stop()

    def _blink_rec(self):
        if not self.recording:
            self.canvas.itemconfig(self._rec_dot, state="hidden")
            return
        cur = self.canvas.itemcget(self._rec_dot, "state")
        self.canvas.itemconfig(self._rec_dot,
                               state="hidden" if cur == "normal" else "normal")
        self.root.after(550, self._blink_rec)

    def _on_recording_done(self, filepath):
        def _show():
            win = tk.Toplevel()
            win.title("Recording Saved")
            win.attributes("-topmost", True)
            win.config(bg=PANEL)
            win.resizable(False, False)
            short = filepath if len(filepath) < 55 else "..." + filepath[-52:]
            tk.Label(win, text=f"Recording saved:\n{short}",
                     font=UI_FONT, bg=PANEL, fg=SILVER,
                     pady=12, justify="center").pack(padx=20)
            bf = tk.Frame(win, bg=PANEL)
            bf.pack(pady=(0, 14))
            for label, cmd in [
                ("Open File",   lambda: os.startfile(filepath)),
                ("Open Folder", lambda: os.startfile(os.path.dirname(filepath))),
                ("Close",       win.destroy),
            ]:
                tk.Button(bf, text=label, font=UI_FONT,
                          bg=MID, fg=SILVER, relief="flat", padx=10, pady=5,
                          activebackground="#2a2a2a", activeforeground=SHI,
                          command=cmd).pack(side="left", padx=5)
        self.root.after(0, _show)

    # ── Notes ─────────────────────────────────────────────────────────────────
    def open_notes(self):
        NotesWindow()

    # ── Settings ──────────────────────────────────────────────────────────────
    def open_settings(self):
        SettingsWindow(self.settings, self._on_settings_saved)

    def _on_settings_saved(self, new):
        self.settings = new
        save_settings(new)
        os.makedirs(new["save_path"], exist_ok=True)


FloatingDot()
