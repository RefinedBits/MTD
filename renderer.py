"""Scene renderer — native QPainter, no PIL, no supersampling."""
import math
from PyQt6.QtGui import (
    QPainter, QColor, QFont, QFontMetrics,
    QRadialGradient, QBrush,
)
from PyQt6.QtCore import Qt, QPointF

# Segoe MDL2 Assets codepoints
_MDL2 = {
    "menu":   "",
    "camera": "",
    "record": "",
    "notes":  "",
    "gear":   "",
    "close":  "",
}

_SILVER   = QColor(210, 210, 210)
_SILVER_H = QColor(245, 245, 245)
_ICON_C   = QColor(30,  30,  30)
_LABEL_C  = QColor(80,  80,  80)


def paint(painter: QPainter, cx, cy, nodes, dot_r, node_r, node_dist,
          angles, items, recording=False, center_glyph="menu",
          rec_elapsed=0.0, pulse=0.0, opacity=1.0):

    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    if opacity < 1.0:
        painter.setOpacity(opacity)
    painter.setPen(Qt.PenStyle.NoPen)

    # ── Node circles
    for i, node in enumerate(nodes):
        ease = node["ease"]
        if ease <= 0:
            continue
        e   = 1 - (1 - ease) ** 3
        ang = math.radians(angles[i])
        nx  = cx + node_dist * e * math.cos(ang)
        ny  = cy + node_dist * e * math.sin(ang)
        nr  = node_r * min(e, 1.0)
        col = _SILVER_H if node["hover"] else _SILVER

        _glow(painter, nx, ny, nr, col, int(200 * ease))
        c = QColor(col)
        c.setAlpha(int(255 * min(ease * 2, 1.0)))
        painter.setBrush(c)
        painter.drawEllipse(QPointF(nx, ny), nr, nr)

        if ease >= 0.98:
            _glyph(painter, items[i][0], nx, ny, int(node_r * 0.68))

    # ── Center dot
    _glow(painter, cx, cy, dot_r, _SILVER, 160)
    painter.setBrush(_SILVER)
    painter.drawEllipse(QPointF(cx, cy), dot_r, dot_r)
    _glyph(painter, center_glyph, cx, cy, int(dot_r * 0.52))

    # ── Recording timer row
    if recording:
        mins      = int(rec_elapsed) // 60
        secs      = int(rec_elapsed) % 60
        timer_str = f"{mins:02d}:{secs:02d}"
        rr        = 4
        row_y     = cy + dot_r + 14

        font = QFont("Segoe UI")
        font.setPixelSize(11)
        painter.setFont(font)
        fm  = QFontMetrics(font)
        tw  = fm.horizontalAdvance(timer_str)
        gap = 5
        dot_x = cx - (rr * 2 + gap + tw) / 2 + rr

        painter.setBrush(QColor(220, 50, 50, int(120 + 135 * pulse)))
        painter.drawEllipse(QPointF(dot_x, row_y), rr, rr)

        painter.setPen(QColor(70, 70, 70, 230))
        painter.drawText(
            QPointF(dot_x + rr + gap, row_y + fm.ascent() / 2),
            timer_str,
        )
        painter.setPen(Qt.PenStyle.NoPen)


def _glow(painter: QPainter, cx, cy, r, color: QColor, max_alpha: int):
    outer = r * 2.2
    g = QRadialGradient(QPointF(cx, cy), outer)
    c0 = QColor(color); c0.setAlpha(max_alpha)
    c1 = QColor(color); c1.setAlpha(max_alpha // 3)
    c2 = QColor(color); c2.setAlpha(0)
    g.setColorAt(0.0,       c0)
    g.setColorAt(r / outer, c1)
    g.setColorAt(1.0,       c2)
    painter.setBrush(QBrush(g))
    painter.drawEllipse(QPointF(cx, cy), outer, outer)


def _glyph(painter: QPainter, key: str, cx, cy, size_px: int):
    ch = _MDL2.get(key)
    if not ch:
        return
    font = QFont("Segoe MDL2 Assets")
    font.setPixelSize(max(8, size_px))
    painter.setFont(font)
    fm = QFontMetrics(font)
    w  = fm.horizontalAdvance(ch)
    painter.setPen(_ICON_C)
    painter.drawText(QPointF(cx - w / 2, cy + fm.ascent() / 2), ch)
    painter.setPen(Qt.PenStyle.NoPen)


