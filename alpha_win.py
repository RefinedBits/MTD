"""Windows per-pixel alpha via UpdateLayeredWindow + GDI hit-region helpers."""
import ctypes
from ctypes import wintypes
import numpy as np
import win32gui

_u32 = ctypes.windll.user32
_g32 = ctypes.windll.gdi32


class _BmpInfoHdr(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
                ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD)]


class _BmpInfo(ctypes.Structure):
    _fields_ = [("bmiHeader", _BmpInfoHdr), ("bmiColors", wintypes.DWORD * 3)]


class _Blend(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_byte), ("BlendFlags", ctypes.c_byte),
                ("SourceConstantAlpha", ctypes.c_byte), ("AlphaFormat", ctypes.c_byte)]


class _PT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class _SZ(ctypes.Structure):
    _fields_ = [("cx", wintypes.LONG), ("cy", wintypes.LONG)]


def enable_layered(hwnd):
    style = _u32.GetWindowLongW(hwnd, -20)
    _u32.SetWindowLongW(hwnd, -20, style | 0x00080000)


def blit(hwnd, img):
    w, h = img.size
    rect = win32gui.GetWindowRect(hwnd)

    arr = np.array(img, dtype=np.uint32)
    a   = arr[:, :, 3]
    arr[:, :, 0] = arr[:, :, 0] * a // 255
    arr[:, :, 1] = arr[:, :, 1] * a // 255
    arr[:, :, 2] = arr[:, :, 2] * a // 255
    bgra = np.stack([arr[:, :, 2], arr[:, :, 1], arr[:, :, 0], arr[:, :, 3]],
                    axis=2).astype(np.uint8).tobytes()

    sdc = _u32.GetDC(None)
    mdc = _g32.CreateCompatibleDC(sdc)

    bmi = _BmpInfo()
    bmi.bmiHeader.biSize     = ctypes.sizeof(_BmpInfoHdr)
    bmi.bmiHeader.biWidth    = w
    bmi.bmiHeader.biHeight   = -h
    bmi.bmiHeader.biPlanes   = 1
    bmi.bmiHeader.biBitCount = 32

    ppv = ctypes.c_void_p()
    hbm = _g32.CreateDIBSection(mdc, ctypes.byref(bmi), 0, ctypes.byref(ppv), None, 0)
    ctypes.memmove(ppv, bgra, len(bgra))
    old = _g32.SelectObject(mdc, hbm)

    blend  = _Blend(0, 0, 255, 1)
    src_pt = _PT(0, 0)
    win_sz = _SZ(w, h)
    dst_pt = _PT(rect[0], rect[1])

    _u32.UpdateLayeredWindow(hwnd, sdc, ctypes.byref(dst_pt), ctypes.byref(win_sz),
                             mdc, ctypes.byref(src_pt), 0, ctypes.byref(blend), 2)

    _g32.SelectObject(mdc, old)
    _g32.DeleteObject(hbm)
    _g32.DeleteDC(mdc)
    _u32.ReleaseDC(None, sdc)


def set_hit_region(hwnd, circles):
    """Set the GDI window region to the union of (cx, cy, r) circles.

    Transparent areas outside the region pass mouse events through to whatever
    is underneath. The OS takes ownership of the region handle — do not delete it.
    """
    if not circles:
        return
    cx0, cy0, r0 = circles[0]
    rgn = _g32.CreateEllipticRgn(cx0 - r0, cy0 - r0, cx0 + r0, cy0 + r0)
    for cx, cy, r in circles[1:]:
        nr_rgn = _g32.CreateEllipticRgn(cx - r, cy - r, cx + r, cy + r)
        tmp    = _g32.CreateRectRgn(0, 0, 0, 0)
        _g32.CombineRgn(tmp, rgn, nr_rgn, 2)   # RGN_OR = 2
        _g32.DeleteObject(rgn)
        _g32.DeleteObject(nr_rgn)
        rgn = tmp
    _u32.SetWindowRgn(hwnd, rgn, True)
