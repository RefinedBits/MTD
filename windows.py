"""Pop-up windows: Settings, Screenshot preview, Notes, RecordingDone."""
import os

from PyQt6.QtWidgets import (
    QWidget, QLabel, QPushButton, QLineEdit, QCheckBox,
    QVBoxLayout, QHBoxLayout, QTextEdit, QFileDialog, QFrame,
)
from PyQt6.QtGui import QPixmap, QImage, QFont
from PyQt6.QtCore import Qt

from constants import NOTES_FILE


_PANEL  = "#141414"
_MID    = "#1e1e1e"
_SILVER = "#D2D2D2"
_SDIM   = "#888888"
_HI     = "#F0F0F0"

_STYLE = f"""
    QWidget    {{ background: {_PANEL}; color: {_SILVER}; }}
    QLabel     {{ background: transparent; }}
    QLineEdit  {{ background: {_MID}; color: {_SILVER}; border: none;
                  padding: 4px; border-radius: 3px; }}
    QTextEdit  {{ background: {_MID}; color: {_SILVER}; border: none; padding: 8px;
                  selection-background-color: #2e2e2e; selection-color: {_HI}; }}
    QPushButton {{ background: {_MID}; color: {_SILVER}; border: none;
                   padding: 5px 14px; border-radius: 3px; }}
    QPushButton:hover {{ background: #2a2a2a; color: {_HI}; }}
    QCheckBox  {{ background: transparent; color: {_SILVER}; }}
    QCheckBox::indicator {{ background: {_MID}; border: 1px solid #444; width: 13px; height: 13px; }}
    QCheckBox::indicator:checked {{ background: #666; }}
"""

_FONT = QFont("Segoe UI", 9)
_BOLD = QFont("Segoe UI", 10, QFont.Weight.Bold)

_WIN_FLAGS = (
    Qt.WindowType.Window |
    Qt.WindowType.WindowStaysOnTopHint |
    Qt.WindowType.WindowCloseButtonHint
)


def _make_window(win, title, style=_STYLE):
    """Configure a standalone top-level popup — no Qt parent so Tool-window
    ownership doesn't auto-close it."""
    win.setWindowFlags(_WIN_FLAGS)
    win.setWindowTitle(title)
    win.setStyleSheet(style)


def _sep(parent):
    line = QFrame(parent)
    line.setFrameShape(QFrame.Shape.HLine)
    line.setStyleSheet("border: none; border-top: 1px solid #333; margin: 0 8px;")
    return line


def _btn_row(*pairs):
    row = QHBoxLayout()
    row.addStretch()
    for label, fn in pairs:
        b = QPushButton(label)
        b.setFont(_FONT)
        b.clicked.connect(fn)
        row.addWidget(b)
    row.addStretch()
    return row


class SettingsWindow(QWidget):
    def __init__(self, settings, on_save, parent=None):
        super().__init__(None)
        _make_window(self, "Settings")
        self.settings = settings.copy()
        self.on_save  = on_save
        self.setFixedSize(400, 295)

        vbox = QVBoxLayout(self)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(0)

        title = QLabel("Settings")
        title.setFont(_BOLD)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setContentsMargins(0, 16, 0, 8)
        vbox.addWidget(title)
        vbox.addWidget(_sep(self))

        path_w = QWidget()
        ph = QHBoxLayout(path_w)
        ph.setContentsMargins(22, 12, 22, 0)
        lbl = QLabel("Save Path")
        lbl.setFont(_FONT)
        lbl.setFixedWidth(80)
        ph.addWidget(lbl)
        self._path = QLineEdit(self.settings["save_path"])
        self._path.setFont(QFont("Segoe UI", 8))
        ph.addWidget(self._path, 1)
        browse = QPushButton("Browse")
        browse.setFont(QFont("Segoe UI", 8))
        browse.clicked.connect(self._browse)
        ph.addWidget(browse)
        vbox.addWidget(path_w)

        self._save_cb  = self._add_check(vbox, "Auto Save to Disk",      settings.get("auto_save",    True))
        self._copy_cb  = self._add_check(vbox, "Auto Copy to Clipboard",  settings["auto_copy"])
        self._paint_cb = self._add_check(vbox, "Open in Paint",           settings["open_in_paint"])

        vbox.addWidget(_sep(self))
        vbox.addSpacing(10)

        save_btn = QPushButton("Save")
        save_btn.setFont(_BOLD)
        save_btn.setFixedWidth(90)
        save_btn.clicked.connect(self._save)
        row = QHBoxLayout()
        row.addStretch(); row.addWidget(save_btn); row.addStretch()
        vbox.addLayout(row)
        vbox.addSpacing(14)

        self.show()

    def _add_check(self, parent_layout, text, value):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(22, 4, 22, 4)
        lbl = QLabel(text)
        lbl.setFont(_FONT)
        lbl.setFixedWidth(200)
        h.addWidget(lbl)
        cb = QCheckBox()
        cb.setChecked(value)
        h.addWidget(cb)
        h.addStretch()
        parent_layout.addWidget(w)
        return cb

    def _browse(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Folder")
        if folder:
            self._path.setText(folder)

    def _save(self):
        self.settings["save_path"]     = self._path.text()
        self.settings["auto_save"]     = self._save_cb.isChecked()
        self.settings["auto_copy"]     = self._copy_cb.isChecked()
        self.settings["open_in_paint"] = self._paint_cb.isChecked()
        self.on_save(self.settings)
        self.close()


class PreviewWindow(QWidget):
    def __init__(self, image, filepath, open_in_paint, parent=None):
        super().__init__(None)
        _make_window(self, "Screenshot")

        vbox = QVBoxLayout(self)
        vbox.setContentsMargins(14, 14, 14, 14)
        vbox.setSpacing(6)

        thumb = image.copy()
        thumb.thumbnail((480, 300))
        raw    = thumb.tobytes("raw", "RGBA")
        qimage = QImage(raw, thumb.width, thumb.height, QImage.Format.Format_RGBA8888)
        img_lbl = QLabel()
        img_lbl.setPixmap(QPixmap.fromImage(qimage))
        img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vbox.addWidget(img_lbl)

        short = filepath if len(filepath) < 55 else "..." + filepath[-52:]
        path_lbl = QLabel(f"Saved: {short}")
        path_lbl.setFont(QFont("Segoe UI", 8))
        path_lbl.setStyleSheet(f"color: {_SDIM};")
        path_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vbox.addWidget(path_lbl)

        vbox.addLayout(_btn_row(
            ("Open File",   lambda: os.startfile(filepath)),
            ("Open Folder", lambda: os.startfile(os.path.dirname(filepath))),
            ("Close",       self.close),
        ))

        self.adjustSize()
        self.show()
        if open_in_paint:
            os.system(f'mspaint "{filepath}"')


class NotesWindow(QWidget):
    def __init__(self, parent=None):
        super().__init__(None)
        _make_window(self, "Notes")
        self.resize(520, 420)

        vbox = QVBoxLayout(self)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(0)

        title = QLabel("Notes")
        title.setFont(_BOLD)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setContentsMargins(0, 14, 0, 6)
        vbox.addWidget(title)
        vbox.addWidget(_sep(self))

        self._text = QTextEdit()
        self._text.setFont(QFont("Segoe UI", 10))
        vbox.addWidget(self._text)

        if os.path.exists(NOTES_FILE):
            try:
                with open(NOTES_FILE, encoding="utf-8") as f:
                    self._text.setPlainText(f.read())
            except Exception:
                pass

        btn_w = QWidget()
        bh = QHBoxLayout(btn_w)
        bh.setContentsMargins(0, 0, 0, 14)
        bh.addStretch()
        save_btn = QPushButton("Save")
        save_btn.setFont(_FONT)
        save_btn.clicked.connect(self._save)
        bh.addWidget(save_btn)
        clear_btn = QPushButton("Clear")
        clear_btn.setFont(_FONT)
        clear_btn.setStyleSheet(f"QPushButton {{ color: {_SDIM}; }}")
        clear_btn.clicked.connect(self._text.clear)
        bh.addWidget(clear_btn)
        bh.addStretch()
        vbox.addWidget(btn_w)

        self.show()

    def _save(self):
        try:
            with open(NOTES_FILE, "w", encoding="utf-8") as f:
                f.write(self._text.toPlainText())
        except Exception:
            pass

    def closeEvent(self, event):
        self._save()
        super().closeEvent(event)


class RecordingDoneWindow(QWidget):
    def __init__(self, filepath, parent=None):
        super().__init__(None)
        _make_window(self, "Recording Saved")
        self.setFixedWidth(360)

        vbox = QVBoxLayout(self)
        vbox.setContentsMargins(20, 12, 20, 14)
        vbox.setSpacing(8)

        short = filepath if len(filepath) < 55 else "..." + filepath[-52:]
        lbl = QLabel(f"Recording saved:\n{short}")
        lbl.setFont(_FONT)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vbox.addWidget(lbl)

        vbox.addLayout(_btn_row(
            ("Open File",   lambda: os.startfile(filepath)),
            ("Open Folder", lambda: os.startfile(os.path.dirname(filepath))),
            ("Close",       self.close),
        ))

        self.adjustSize()
