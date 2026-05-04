"""FloatingDot — PyQt6. Transparent frameless overlay, no ctypes required."""
import math, os, time
from io import BytesIO
from datetime import datetime

from PyQt6.QtWidgets import QApplication, QWidget, QMessageBox
from PyQt6.QtCore import Qt, QTimer, QPoint, QEvent, QCoreApplication
from PyQt6.QtGui import QPainter, QRegion


class _RecDoneEvent(QEvent):
    """Custom event posted from the recorder thread — always delivered to main thread."""
    _etype = None

    @classmethod
    def etype(cls):
        if cls._etype is None:
            cls._etype = QEvent.Type(QEvent.registerEventType())
        return cls._etype

    def __init__(self, filepath: str):
        super().__init__(self.etype())
        self.filepath = filepath
from PIL import ImageGrab

import renderer
from persistence import load_settings, save_settings
from recorder import Recorder, HAS_RECORDING
from windows import SettingsWindow, PreviewWindow, NotesWindow, RecordingDoneWindow

try:
    import win32clipboard
    HAS_CLIPBOARD = True
except ImportError:
    HAS_CLIPBOARD = False


class FloatingDot(QWidget):
    SIZE            = 320
    DOT_R           = 24
    NODE_R          = 22
    NODE_DIST       = 90
    ANGLES          = [190, 225, 260, 295, 330]
    EXPAND_FRAMES   = 14
    COLLAPSE_FRAMES = 10

    ITEMS = [
        ("camera", "Shot",   "take_screenshot"),
        ("record", "Record", "toggle_recording"),
        ("notes",  "Notes",  "open_notes"),
        ("gear",   "Config", "open_settings"),
        ("close",  "Quit",   "quit_app"),
    ]

    def __init__(self):
        super().__init__()
        self.settings      = load_settings()
        self.recording     = False
        self._recorder     = None
        self._rec_start    = 0.0
        self._center_glyph = "menu"

        self._nodes     = [{"ease": 0.0, "hover": False} for _ in self.ITEMS]
        self._expanded  = False
        self._anim_step = 0
        self._hover_idx = -1
        self._dragging  = False
        self._drag_start = QPoint()
        self._opacity   = 1.0

        os.makedirs(self.settings["save_path"], exist_ok=True)

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.resize(self.SIZE, self.SIZE)

        screen = QApplication.primaryScreen().size()
        wx = max(0, min(self.settings.get("win_x", 1100), screen.width()  - self.SIZE))
        wy = max(0, min(self.settings.get("win_y", 500),  screen.height() - self.SIZE))
        self.move(wx, wy)

        self._open_windows: list = []   # keeps dialog references alive

        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(self._reset_center_glyph)

        self._rec_timer = QTimer(self)
        self._rec_timer.setInterval(50)
        self._rec_timer.timeout.connect(self._rec_tick)

        self._update_mask()
        self.show()

    # ── Render ────────────────────────────────────────────────────────────────
    def _repaint(self, fast=False):
        self._update_mask()
        self.update()

    def paintEvent(self, _event):
        pulse   = (math.sin(time.time() * 5) * 0.5 + 0.5) if self.recording else 0.0
        elapsed = (time.time() - self._rec_start)           if self.recording else 0.0
        p = QPainter(self)
        renderer.paint(
            p,
            self.SIZE // 2, self.SIZE // 2,
            self._nodes, self.DOT_R, self.NODE_R,
            self.NODE_DIST, self.ANGLES, self.ITEMS,
            self.recording, self._center_glyph,
            elapsed, pulse, self._opacity,
        )
        p.end()

    def _update_mask(self):
        cx = cy = self.SIZE // 2
        pad = 10
        circles = [(cx, cy + (15 if self.recording else 0),
                    self.DOT_R + pad + (15 if self.recording else 0))]
        if self._expanded:
            for i, node in enumerate(self._nodes):
                if node["ease"] < 0.05:
                    continue
                e   = 1 - (1 - node["ease"]) ** 3
                ang = math.radians(self.ANGLES[i])
                nx  = int(cx + self.NODE_DIST * e * math.cos(ang))
                ny  = int(cy + self.NODE_DIST * e * math.sin(ang))
                nr  = max(1, int((self.NODE_R + pad) * min(e, 1.0)))
                circles.append((nx, ny, nr))

        region = QRegion()
        for (rx, ry, r) in circles:
            region = region.united(
                QRegion(rx - r, ry - r, r * 2, r * 2, QRegion.RegionType.Ellipse)
            )
        self.setMask(region)

    # ── Recording timer tick ──────────────────────────────────────────────────
    def _rec_tick(self):
        if not self.recording:
            self._rec_timer.stop()
            return
        self.update()

    # ── Mouse events ──────────────────────────────────────────────────────────
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._dragging   = False
            self._drag_start = e.position().toPoint()

    def mouseMoveEvent(self, e):
        pos = e.position().toPoint()
        if e.buttons() & Qt.MouseButton.LeftButton:
            if (abs(pos.x() - self._drag_start.x()) > 3 or
                    abs(pos.y() - self._drag_start.y()) > 3):
                self._dragging = True
                self.move(self.pos() + pos - self._drag_start)
        else:
            self._on_hover(pos)

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if self._dragging:
            p = self.pos()
            self.settings["win_x"] = p.x()
            self.settings["win_y"] = p.y()
            save_settings(self.settings)
            return

        pos = e.position().toPoint()
        cx  = cy = self.SIZE // 2

        if self._expanded:
            for i, node in enumerate(self._nodes):
                if node["ease"] < 1.0:
                    continue
                ang = math.radians(self.ANGLES[i])
                nx  = cx + self.NODE_DIST * math.cos(ang)
                ny  = cy + self.NODE_DIST * math.sin(ang)
                if math.hypot(pos.x() - nx, pos.y() - ny) <= self.NODE_R + 5:
                    self._collapse_start()
                    method = self.ITEMS[i][2]
                    QTimer.singleShot(260, lambda m=method: getattr(self, m)())
                    return
            if math.hypot(pos.x() - cx, pos.y() - cy) <= self.DOT_R + 8:
                self._collapse_start()
        else:
            if math.hypot(pos.x() - cx, pos.y() - cy) <= self.DOT_R + 8:
                self._expand_start()

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.RightButton:
            self.quit_app()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self._collapse_start()

    def wheelEvent(self, e):
        delta = e.angleDelta().y()
        self._opacity = max(0.2, min(1.0, self._opacity + (0.08 if delta > 0 else -0.08)))
        self.update()

    def _on_hover(self, pos):
        if not self._expanded:
            return
        cx = cy = self.SIZE // 2
        new_idx = -1
        for i, node in enumerate(self._nodes):
            if node["ease"] < 1.0:
                continue
            ang = math.radians(self.ANGLES[i])
            nx  = cx + self.NODE_DIST * math.cos(ang)
            ny  = cy + self.NODE_DIST * math.sin(ang)
            if math.hypot(pos.x() - nx, pos.y() - ny) <= self.NODE_R + 5:
                new_idx = i
                break
        if new_idx != self._hover_idx:
            self._hover_idx = new_idx
            for i, nd in enumerate(self._nodes):
                nd["hover"] = (i == new_idx)
            self.update()

    # ── Expand / collapse ─────────────────────────────────────────────────────
    def _expand_start(self):
        self._expanded  = True
        self._anim_step = 0
        for nd in self._nodes:
            nd["ease"] = 0.0
        self._animate(expanding=True)

    def _collapse_start(self):
        if not self._expanded:
            return
        self._anim_step = 0
        self._hover_idx = -1
        self._animate(expanding=False)

    def _animate(self, expanding):
        self._anim_step += 1
        total  = self.EXPAND_FRAMES if expanding else self.COLLAPSE_FRAMES
        ratio  = min(self._anim_step / total, 1.0)
        target = 1.0 if expanding else 0.0

        for nd in self._nodes:
            nd["ease"] += (target - nd["ease"]) * (ratio if expanding else 0.32)
            nd["ease"]  = max(0.0, min(1.0, nd["ease"]))

        self._update_mask()
        self.update()

        if ratio < 1.0:
            QTimer.singleShot(11, lambda: self._animate(expanding))
        else:
            if not expanding:
                self._expanded = False
                for nd in self._nodes:
                    nd["ease"]  = 0.0
                    nd["hover"] = False
                self._update_mask()
                self.update()

    # ── Screenshot ────────────────────────────────────────────────────────────
    def take_screenshot(self):
        self._center_glyph = "camera"
        self.update()
        QTimer.singleShot(80, self._capture_hide)

    def _capture_hide(self):
        self.hide()
        QTimer.singleShot(120, self._do_capture)

    def _do_capture(self):
        img      = ImageGrab.grab()
        filepath = None
        if self.settings.get("auto_save", True):
            ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
            filepath = os.path.join(self.settings["save_path"], f"screenshot_{ts}.png")
            os.makedirs(self.settings["save_path"], exist_ok=True)
            img.save(filepath)
        if self.settings["auto_copy"] and HAS_CLIPBOARD:
            buf  = BytesIO()
            img.convert("RGB").save(buf, "BMP")
            data = buf.getvalue()[14:]
            buf.close()
            win32clipboard.OpenClipboard()
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardData(win32clipboard.CF_DIB, data)
            win32clipboard.CloseClipboard()
        self.show()
        self.update()
        self._flash_timer.stop()
        self._flash_timer.start(700)
        if filepath:
            PreviewWindow(img, filepath, self.settings["open_in_paint"], self)

    def _reset_center_glyph(self):
        if not self.recording:
            self._center_glyph = "menu"
            self.update()

    # ── Screen recording ──────────────────────────────────────────────────────
    def toggle_recording(self):
        if not HAS_RECORDING:
            QMessageBox.warning(self, "Not available",
                                "av and mss are required for recording.")
            return
        if not self.recording:
            self.recording     = True
            self._rec_start    = time.time()
            self._center_glyph = "record"
            self._recorder     = Recorder(self.settings["save_path"],
                                          self._on_recording_done)
            self.hide()
            QTimer.singleShot(200, self._start_recording_visible)
        else:
            self.recording     = False
            self._center_glyph = "menu"
            self._rec_timer.stop()
            self._update_mask()
            self.update()
            if self._recorder:
                self._recorder.stop()

    def _start_recording_visible(self):
        self.show()
        self._update_mask()
        self.update()
        self._recorder.start()
        self._rec_timer.start()

    def _on_recording_done(self, filepath):
        QCoreApplication.postEvent(self, _RecDoneEvent(filepath))

    def customEvent(self, event):
        if event.type() == _RecDoneEvent.etype():
            pass  # RecordingDoneWindow disabled for testing
            # win = RecordingDoneWindow(event.filepath)
            # self._open_windows.append(win)
            # QTimer.singleShot(0, win.show)

    # ── Notes / Settings / Quit ───────────────────────────────────────────────
    def open_notes(self):
        NotesWindow(self)

    def open_settings(self):
        SettingsWindow(self.settings, self._on_settings_saved, self)

    def _on_settings_saved(self, new):
        self.settings = new
        save_settings(new)
        os.makedirs(new["save_path"], exist_ok=True)

    def closeEvent(self, event):
        event.ignore()

    def quit_app(self):
        QApplication.quit()
