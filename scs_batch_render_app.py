# -*- coding: utf-8 -*-
"""
Render Batch - Desktop app (PySide6)
Batch renders Scs_N / Icon_N collections by running Blender in background mode.
Created by Hari  |  https://github.com/3DSixStudio/Render-Batch
"""

import os
import re
import sys
import json
import time
import shutil
import tempfile
import subprocess
import hashlib
import math

from PySide6.QtCore import (Qt, QThread, Signal, Slot, QObject, QProcess, QProcessEnvironment, QTimer, QUrl,
                            QRectF, QSize, QByteArray)
from PySide6.QtGui import (QPixmap, QDesktopServices, QColor, QBrush, QIcon, QPainter, QPen,
                           QConicalGradient, QFont, QImage)
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QLineEdit, QPushButton, QComboBox, QFileDialog, QCheckBox, QRadioButton, QButtonGroup,
    QSpinBox, QTreeWidget, QTreeWidgetItem, QPlainTextEdit, QProgressBar, QMessageBox,
    QHeaderView, QSizePolicy, QFrame, QGraphicsDropShadowEffect, QScrollArea, QStackedWidget,
    QMenu, QAbstractItemView,
)

import blender_finder
import updater

FROZEN = getattr(sys, "frozen", False)            # True when running the installed RenderBatch.exe
APP_DIR = os.path.dirname(sys.executable) if FROZEN else os.path.dirname(os.path.abspath(__file__))
RES_DIR = getattr(sys, "_MEIPASS", APP_DIR)          # bundled data (core scripts, ui, version.txt)
CORE_SCRIPT = os.path.join(RES_DIR, "scs_render_core.py")
ASSET_CORE = os.path.join(RES_DIR, "asset_render_core.py")
ASSET_PREVIEW = os.path.join(RES_DIR, "asset_preview_export.py")
ASSET_VIEWER_QML = os.path.join(RES_DIR, "ui", "asset_viewer.qml")
PREVIEW_CACHE = os.path.join(tempfile.gettempdir(), "RenderBatch_preview")
APP_NAME = "Render Batch"
APP_AUTHOR = "Hari"
DEFAULT_RES = {"Scs": (2796, 2048), "Icon": (2048, 2048)}


def read_version():
    try:
        with open(os.path.join(RES_DIR, "version.txt"), "r", encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return "?"


APP_VERSION = read_version()

SETTINGS_DIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "SCS_Batch_Render")
SETTINGS_FILE = os.path.join(SETTINGS_DIR, "settings.json")

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
BG = "#f4f5fa"
CARD = "#ffffff"
TEXT = "#1f2333"
SUB = "#8b90a5"
BORDER = "#eceef5"
PURPLE = "#7c5cff"
ORANGE = "#ff9f43"
BLUE = "#4c8dff"
GREEN = "#22c08a"
RED = "#ff5b6e"
PINK = "#ff6fa5"

C_RENDERING = QColor(ORANGE)
C_DONE = QColor(GREEN)
C_ERROR = QColor(RED)
C_DIM = QColor("#b4b8c8")
C_ON = QColor(TEXT)
C_PART = QColor(PURPLE)
C_NORMAL = QColor(TEXT)

STYLE = """
* { font-family:'Segoe UI', 'Inter', sans-serif; font-size:10pt; color:#1f2333; }
QMainWindow, QWidget#root, QDialog { background:#f4f5fa; }
QToolTip { background:#1f2333; color:#ffffff; border:none; padding:4px 8px; }

/* sidebar */
QFrame#sidebar { background:#ffffff; border-right:1px solid #eceef5; }
QLabel#brand { font-size:12.5pt; font-weight:800; color:#1f2333; }
QLabel#brandSub { color:#8b90a5; font-size:8.5pt; }
QLabel#section { color:#8b90a5; font-size:8.5pt; font-weight:bold; letter-spacing:1px; }
QPushButton#nav { background:transparent; border:none; border-radius:10px; text-align:left;
    padding:9px 12px; color:#6b7086; font-weight:600; }
QPushButton#nav:hover { background:#f6f4ff; color:#1f2333; }
QPushButton#nav:checked { background:#f1edff; color:#7c5cff; }
QFrame#recentRow { background:transparent; border-radius:8px; }
QFrame#recentRow:hover { background:#f6f7fb; }
QLabel#recentName { font-weight:600; font-size:9pt; }
QLabel#recentSub { color:#8b90a5; font-size:8pt; }
QFrame#profile { background:#f7f8fc; border-radius:12px; }
QLabel#avatarBig { background:qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #7c5cff, stop:1 #ff9f43);
    color:#ffffff; font-weight:800; font-size:12pt; border-radius:18px; }

/* top bar */
QLineEdit#search { background:#ffffff; border:1px solid #eceef5; border-radius:10px; padding:8px 10px; }
QLineEdit#search:focus { border-color:#7c5cff; }
QPushButton#iconBtn { background:#ffffff; border:1px solid #eceef5; border-radius:10px; padding:6px; }
QPushButton#iconBtn:hover { border-color:#7c5cff; }
QPushButton#avatar { background:qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #7c5cff, stop:1 #ff9f43);
    color:#ffffff; font-weight:800; border:none; border-radius:17px; }
QLabel#dot { background:#ff5b6e; border-radius:4px; }

/* headings */
QLabel#h1 { font-size:16pt; font-weight:800; }
QLabel#h2 { font-size:11.5pt; font-weight:800; }
QLabel#sub { color:#8b90a5; }
QLabel#chip { background:#ffffff; border:1px solid #eceef5; border-radius:9px; padding:5px 12px; color:#6b7086; }

/* cards */
QFrame#card { background:#ffffff; border-radius:16px; }
QFrame#stat { border-radius:14px; }
QLabel#statValue { font-size:18pt; font-weight:800; }
QLabel#statTitle { font-size:9pt; font-weight:700; }
QLabel#statSub { font-size:8pt; color:#8b90a5; }
QLabel#nowTitle { font-size:13pt; font-weight:800; }
QLabel#thumb { background:#f4f5fa; border:1px dashed #dfe2ec; border-radius:12px; color:#b4b8c8; }
QLabel#fieldLabel { color:#6b7086; font-weight:600; }

/* inputs */
QLineEdit, QComboBox, QSpinBox { background:#f7f8fc; border:1px solid #eceef5; border-radius:8px;
    padding:6px 8px; selection-background-color:#7c5cff; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus { border-color:#7c5cff; background:#ffffff; }
QComboBox::drop-down { border:none; width:22px; }
QComboBox QAbstractItemView { background:#ffffff; border:1px solid #eceef5; selection-background-color:#f1edff;
    selection-color:#1f2333; outline:none; }
QSpinBox::up-button, QSpinBox::down-button { width:16px; border:none; background:transparent; }

/* buttons */
QPushButton { background:#ffffff; border:1px solid #e3e5ee; border-radius:8px; padding:6px 14px; font-weight:600; }
QPushButton:hover { border-color:#7c5cff; color:#7c5cff; }
QPushButton:pressed { background:#f1edff; }
QPushButton:disabled { color:#b4b8c8; border-color:#eceef5; background:#fafbfd; }
QPushButton#primary { background:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #7c5cff, stop:1 #9b7bff);
    color:#ffffff; border:none; padding:10px 22px; font-size:10.5pt; font-weight:800; border-radius:10px; }
QPushButton#primary:hover { background:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #6a48ff, stop:1 #8a66ff); color:#ffffff; }
QPushButton#primary:disabled { background:#d9d2ff; color:#ffffff; }
QPushButton#danger { background:#fff0f2; color:#ff5b6e; border:1px solid #ffd0d6; padding:10px 22px;
    font-size:10.5pt; font-weight:800; border-radius:10px; }
QPushButton#danger:hover { background:#ff5b6e; color:#ffffff; }
QPushButton#danger:disabled { background:#fafbfd; color:#d0d3de; border-color:#eceef5; }
QPushButton#test { background:#f1edff; color:#7c5cff; border:1px solid #d9d0ff; padding:10px 18px;
    font-size:10.5pt; font-weight:800; border-radius:10px; }
QPushButton#test:hover { background:#e6defe; border-color:#7c5cff; }
QPushButton#test:disabled { background:#fafbfd; color:#d0d3de; border-color:#eceef5; }
QPushButton#link { background:transparent; border:none; color:#8b90a5; padding:2px 4px; font-weight:600; }
QPushButton#link:hover { color:#7c5cff; }
QLabel#cfg { background:#f7f8fc; border:1px solid #eceef5; border-radius:8px; padding:7px 10px; color:#6b7086; }
QLabel#cfg:hover { border-color:#7c5cff; color:#7c5cff; }
QPushButton#pill { background:#f7f8fc; border:1px solid #eceef5; border-radius:14px; padding:4px 12px; font-size:9pt; }
QPushButton#pill:hover { background:#f1edff; color:#7c5cff; border-color:#d9d0ff; }

/* tree / log */
QTreeWidget { background:#ffffff; border:none; alternate-background-color:#fafbfe; outline:none; }
QTreeWidget::item { padding:4px 2px; border:none; }
QTreeWidget::item:selected { background:#f1edff; color:#1f2333; }
QHeaderView::section { background:#ffffff; border:none; border-bottom:1px solid #eceef5; padding:6px 4px;
    color:#8b90a5; font-weight:700; font-size:9pt; }
QPlainTextEdit#log { background:#fafbfe; border:1px solid #eceef5; border-radius:10px;
    font-family:Consolas,'Cascadia Mono','Courier New'; font-size:9pt; color:#3d4255; }

QProgressBar { background:#eef0f6; border:none; border-radius:4px; height:8px; text-align:center;
    font-size:8pt; color:transparent; }
QProgressBar::chunk { border-radius:4px; background:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #7c5cff, stop:1 #ff9f43); }

QScrollBar:vertical { background:transparent; width:10px; margin:2px; }
QScrollBar::handle:vertical { background:#dfe2ec; border-radius:4px; min-height:30px; }
QScrollBar::handle:vertical:hover { background:#c9ccd6; }
QScrollBar:horizontal { background:transparent; height:10px; margin:2px; }
QScrollBar::handle:horizontal { background:#dfe2ec; border-radius:4px; min-width:30px; }
QScrollBar::add-line, QScrollBar::sub-line { width:0; height:0; }

/* check boxes / radios */
QCheckBox, QRadioButton { spacing:8px; font-weight:600; }
QCheckBox::indicator, QTreeView::indicator { width:16px; height:16px; border:2px solid #c9ccd6;
    border-radius:5px; background:#ffffff; }
QCheckBox::indicator:hover, QTreeView::indicator:hover { border-color:#7c5cff; }
QCheckBox::indicator:checked, QTreeView::indicator:checked { border-color:#7c5cff; background:#7c5cff;
    image:url(@UI@/check.svg); }
QCheckBox::indicator:indeterminate, QTreeView::indicator:indeterminate { border-color:#7c5cff;
    background:#a995ff; image:url(@UI@/partial.svg); }
QRadioButton#mode { background:#f7f8fc; border:1px solid #eceef5; border-radius:9px; padding:6px 12px; }
QRadioButton#mode:checked { background:#f1edff; border-color:#7c5cff; color:#7c5cff; }
QRadioButton#mode::indicator { width:0px; height:0px; border:none; background:transparent; image:none; }

/* dialog */
QFrame#dlgCard { background:#ffffff; border-radius:14px; }
QLabel#author { font-size:15pt; font-weight:800; color:#7c5cff; }
"""

# Simple line icons (24x24, stroke = COLOR)
ICON_SVG = {
    "dashboard": '<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/>'
                 '<rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "scan": '<path d="M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3"/>'
            '<path d="M8 12h8"/>',
    "log": '<path d="M8 6h12M8 12h12M8 18h12"/><circle cx="4" cy="6" r="1"/><circle cx="4" cy="12" r="1"/>'
           '<circle cx="4" cy="18" r="1"/>',
    "settings": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1'
                'a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3'
                'l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0'
                ' 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3'
                'a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0'
                '-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
    "bell": '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.9 1.9 0 0 0 3.4 0"/>',
    "image": '<rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="9" cy="9" r="2"/>'
             '<path d="M21 15l-5-5L5 21"/>',
    "play": '<path d="M7 4l13 8-13 8z"/>',
    "stop": '<rect x="5" y="5" width="14" height="14" rx="2"/>',
    "update": '<path d="M21 12a9 9 0 1 1-3-6.7L21 8"/><path d="M21 3v5h-5"/>',
}


def make_icon(name, color=SUB, size=20):
    body = ICON_SVG.get(name, "")
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
           f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')
    pm = QPixmap()
    pm.loadFromData(QByteArray(svg.encode("utf-8")), "SVG")
    if not pm.isNull() and pm.width() != size * 2:
        pm = pm.scaled(size * 2, size * 2, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    return QIcon(pm)


def build_style():
    ui_dir = os.path.join(RES_DIR, "ui").replace("\\", "/")
    return STYLE.replace("@UI@", ui_dir)


def human_time(sec):
    sec = int(max(0, sec))
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def load_settings():
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_settings(data):
    try:
        os.makedirs(SETTINGS_DIR, exist_ok=True)
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def kill_tree(pid):
    if not pid:
        return
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                       capture_output=True, creationflags=0x08000000)
    else:
        try:
            os.kill(pid, 9)
        except Exception:
            pass


def shadow(widget, blur=28, alpha=22, dy=6):
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(blur)
    eff.setOffset(0, dy)
    eff.setColor(QColor(40, 45, 80, alpha))
    widget.setGraphicsEffect(eff)


# ---------------------------------------------------------------------------
# Custom widgets
# ---------------------------------------------------------------------------
class Card(QFrame):
    """White rounded panel with optional title row."""

    def __init__(self, title=None, subtitle=None):
        super().__init__()
        self.setObjectName("card")
        shadow(self)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(18, 16, 18, 16)
        self.lay.setSpacing(10)
        self.head = QHBoxLayout()
        self.head.setSpacing(8)
        if title:
            col = QVBoxLayout()
            col.setSpacing(0)
            t = QLabel(title)
            t.setObjectName("h2")
            col.addWidget(t)
            if subtitle:
                self.subtitle = QLabel(subtitle)
                self.subtitle.setObjectName("sub")
                col.addWidget(self.subtitle)
            self.head.addLayout(col)
            self.head.addStretch(1)
            self.lay.addLayout(self.head)


class StatCard(QFrame):
    def __init__(self, title, bg, accent):
        super().__init__()
        self.setObjectName("stat")
        self.setStyleSheet(f"QFrame#stat {{ background:{bg}; }}")
        self.setMinimumHeight(84)
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(2)
        v.addStretch(1)
        self.value = QLabel("0")
        self.value.setObjectName("statValue")
        self.value.setAlignment(Qt.AlignCenter)
        self.value.setStyleSheet(f"color:{TEXT};")
        v.addWidget(self.value)
        t = QLabel(title)
        t.setObjectName("statTitle")
        t.setAlignment(Qt.AlignCenter)
        t.setStyleSheet(f"color:{accent};")
        v.addWidget(t)
        self.sub = QLabel("")
        self.sub.setObjectName("statSub")
        self.sub.setAlignment(Qt.AlignCenter)
        v.addWidget(self.sub)
        v.addStretch(1)

    def set(self, value, sub=None):
        self.value.setText(str(value))
        if sub is not None:
            self.sub.setText(sub)


class PreviewImage(QWidget):
    """Preview frame with a fixed 2796x2048 aspect ratio, as large as the space allows.
    The rendered image is fitted inside the frame (aspect kept)."""

    ASPECT = 2796 / 2048

    def __init__(self, text=""):
        super().__init__()
        self.text = text
        self._pm = None
        self.setMinimumSize(200, 150)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setCursor(Qt.PointingHandCursor)

    def set_image(self, pm):
        self._pm = pm
        self.update()

    def setText(self, text):
        self.text = text
        self.update()

    def frame_rect(self):
        w, h = self.width(), self.height()
        if w / max(1, h) > self.ASPECT:
            fh = h
            fw = h * self.ASPECT
        else:
            fw = w
            fh = w / self.ASPECT
        return QRectF((w - fw) / 2, (h - fh) / 2, fw, fh)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = self.frame_rect().adjusted(1, 1, -1, -1)
        pen = QPen(QColor("#dfe2ec"), 1, Qt.DashLine)
        p.setPen(pen)
        p.setBrush(QColor("#f4f5fa"))
        p.drawRoundedRect(r, 12, 12)
        if self._pm is not None and not self._pm.isNull():
            inner = r.adjusted(8, 8, -8, -8)
            pw, ph = self._pm.width(), self._pm.height()
            sc = min(inner.width() / pw, inner.height() / ph)
            tw, th = pw * sc, ph * sc
            target = QRectF(inner.center().x() - tw / 2, inner.center().y() - th / 2, tw, th)
            p.drawPixmap(target, self._pm, QRectF(0, 0, pw, ph))
        else:
            p.setPen(QColor("#b4b8c8"))
            p.drawText(r, Qt.AlignCenter, self.text)
        p.end()

    def sizeHint(self):
        return QSize(420, int(420 / self.ASPECT))


class Ring(QWidget):
    """Circular progress (gradient arc) with centre text."""

    def __init__(self, size=150, width=12, colors=(PURPLE, ORANGE), font_px=None):
        super().__init__()
        self.setFixedSize(size, size)
        self.width_ = width
        self.colors = colors
        self.frac = 0.0
        self.text = "0"
        self.caption = ""
        self.font_px = font_px or int(size * 0.2)

    def set_value(self, frac, text=None, caption=None):
        self.frac = max(0.0, min(1.0, frac))
        if text is not None:
            self.text = text
        if caption is not None:
            self.caption = caption
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width_
        r = QRectF(w / 2 + 2, w / 2 + 2, self.width() - w - 4, self.height() - w - 4)
        pen = QPen(QColor("#eef0f6"), w)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.drawArc(r, 0, 360 * 16)
        if self.frac > 0:
            g = QConicalGradient(r.center(), 90)
            g.setColorAt(0.0, QColor(self.colors[0]))
            g.setColorAt(1.0, QColor(self.colors[-1]))
            pen = QPen(QBrush(g), w)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.drawArc(r, 90 * 16, -int(self.frac * 360 * 16))
        p.setPen(QColor(TEXT))
        f = QFont(self.font())
        f.setPixelSize(self.font_px)
        f.setBold(True)
        p.setFont(f)
        tr = QRectF(r)
        if self.caption:
            tr.setHeight(r.height() * 0.62)
            p.drawText(tr, Qt.AlignHCenter | Qt.AlignBottom, self.text)
            f2 = QFont(self.font())
            f2.setPixelSize(max(9, int(self.font_px * 0.45)))
            p.setFont(f2)
            p.setPen(QColor(SUB))
            cr = QRectF(r.left(), r.top() + r.height() * 0.62, r.width(), r.height() * 0.3)
            p.drawText(cr, Qt.AlignHCenter | Qt.AlignTop, self.caption)
        else:
            p.drawText(tr, Qt.AlignCenter, self.text)
        p.end()


class Donut(QWidget):
    """Small ring + label + value (like 'Leads Summary')."""

    def __init__(self, title, color):
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        self.ring = Ring(40, 6, (color, color), font_px=11)
        h.addWidget(self.ring)
        v = QVBoxLayout()
        v.setSpacing(0)
        t = QLabel(title)
        t.setObjectName("sub")
        t.setStyleSheet("font-size:8.5pt;")
        v.addWidget(t)
        self.val = QLabel("0")
        self.val.setStyleSheet("font-size:12pt; font-weight:800;")
        v.addWidget(self.val)
        h.addLayout(v)

    def set(self, count, total):
        self.val.setText(str(count))
        self.ring.set_value(count / total if total else 0, "")


# ---------------------------------------------------------------------------
# Background threads
# ---------------------------------------------------------------------------
class FindBlenderThread(QThread):
    found = Signal(list)

    def run(self):
        try:
            self.found.emit(blender_finder.find_blenders())
        except Exception:
            self.found.emit([])


class UpdateCheckThread(QThread):
    result = Signal(dict, str)

    def run(self):
        try:
            self.result.emit(updater.check_remote(), "")
        except Exception as e:
            self.result.emit({}, str(e))


class UpdateInstallThread(QThread):
    log = Signal(str)
    done = Signal(bool, str)

    def __init__(self, remote):
        super().__init__()
        self.remote = remote

    def run(self):
        try:
            updater.download_and_install(self.remote, log=self.log.emit)
            self.done.emit(True, "")
        except Exception as e:
            self.done.emit(False, str(e))


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Asset Render: default camera angles + camera-fit maths
# (keep in sync with VIEWS / fit_camera in asset_render_core.py)
# ---------------------------------------------------------------------------
ASSET_VIEWS = {
    "object": {"three_quarter": (-35.0, 20.0), "front": (0.0, 8.0)},
    "skin": {"three_quarter": (-22.0, 6.0), "front": (0.0, 4.0)},
}
ASSET_FOCAL = 50.0
ASSET_SENSOR = 36.0


def norm_angle(a):
    a = float(a) % 360.0
    return a - 360.0 if a > 180.0 else a


def _v_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _v_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _v_norm(a):
    ln = math.sqrt(_v_dot(a, a)) or 1.0
    return (a[0] / ln, a[1] / ln, a[2] / ln)


def asset_direction(az, el):
    a, e = math.radians(az), math.radians(el)
    return _v_norm((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))


def asset_tan_v(aspect):
    """tan(half vertical fov) of the render camera (sensor_fit AUTO, full frame)."""
    t = (ASSET_SENSOR / 2.0) / ASSET_FOCAL
    return t / aspect if aspect >= 1 else t


def asset_basis(az, el, roll=0.0):
    """(right, up, back) of the render camera - same as camera_basis() in asset_render_core.py."""
    back = asset_direction(az, el)
    fwd = (-back[0], -back[1], -back[2])
    right = (fwd[1], -fwd[0], 0.0)                     # fwd x (0,0,1)
    if math.sqrt(_v_dot(right, right)) < 1e-6:
        right = (1.0, 0.0, 0.0)
    right = _v_norm(right)
    up = _v_norm((right[1] * fwd[2] - right[2] * fwd[1],
                  right[2] * fwd[0] - right[0] * fwd[2],
                  right[0] * fwd[1] - right[1] * fwd[0]))
    if roll:
        r = math.radians(roll)
        c, s_ = math.cos(r), math.sin(r)
        right, up = (_v_norm(tuple(right[i] * c + up[i] * s_ for i in range(3))),
                     _v_norm(tuple(up[i] * c - right[i] * s_ for i in range(3))))
    return right, up, back


def _b2g(v):
    """Blender (x, y, z) Z-up -> glTF / Qt Quick 3D (x, z, -y) Y-up."""
    return (v[0], v[2], -v[1])


def _g2b(v):
    return (v[0], -v[2], v[1])


def view_to_quat(az, el, roll=0.0):
    """Camera rig quaternion (w, x, y, z) for the 3D preview (glTF space)."""
    right, up, back = (_b2g(v) for v in asset_basis(az, el, roll))
    # rotation matrix with columns right, up, back
    m00, m01, m02 = right[0], up[0], back[0]
    m10, m11, m12 = right[1], up[1], back[1]
    m20, m21, m22 = right[2], up[2], back[2]
    tr = m00 + m11 + m22
    if tr > 0:
        k = math.sqrt(tr + 1.0) * 2
        q = (0.25 * k, (m21 - m12) / k, (m02 - m20) / k, (m10 - m01) / k)
    elif m00 > m11 and m00 > m22:
        k = math.sqrt(1.0 + m00 - m11 - m22) * 2
        q = ((m21 - m12) / k, 0.25 * k, (m01 + m10) / k, (m02 + m20) / k)
    elif m11 > m22:
        k = math.sqrt(1.0 + m11 - m00 - m22) * 2
        q = ((m02 - m20) / k, (m01 + m10) / k, 0.25 * k, (m12 + m21) / k)
    else:
        k = math.sqrt(1.0 + m22 - m00 - m11) * 2
        q = ((m10 - m01) / k, (m02 + m20) / k, (m12 + m21) / k, 0.25 * k)
    n = math.sqrt(sum(c * c for c in q)) or 1.0
    return tuple(c / n for c in q)


def _q_rot(q, v):
    w, x, y, z = q
    # v' = v + 2w (u x v) + 2 u x (u x v), u = (x, y, z)
    cx = y * v[2] - z * v[1]
    cy = z * v[0] - x * v[2]
    cz = x * v[1] - y * v[0]
    return (v[0] + 2 * (w * cx + y * cz - z * cy),
            v[1] + 2 * (w * cy + z * cx - x * cz),
            v[2] + 2 * (w * cz + x * cy - y * cx))


def quat_to_view(q):
    """Inverse of view_to_quat: (azimuth, elevation, roll) in degrees."""
    back = _g2b(_q_rot(q, (0.0, 0.0, 1.0)))
    up = _g2b(_q_rot(q, (0.0, 1.0, 0.0)))
    el = math.degrees(math.asin(max(-1.0, min(1.0, back[2]))))
    az = math.degrees(math.atan2(back[0], -back[1]))
    r0, u0, _ = asset_basis(az, el, 0.0)
    roll = math.degrees(math.atan2(-_v_dot(up, r0), _v_dot(up, u0)))
    return norm_angle(az), el, norm_angle(roll)


def asset_fit(pts, az, el, margin_pct, aspect, roll=0.0):
    """Same maths as fit_camera() in asset_render_core.py, Blender coordinates (Z up).
    Returns (target, distance)."""
    right, up, d_dir = asset_basis(az, el, roll)
    fwd = (-d_dir[0], -d_dir[1], -d_dir[2])
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    center = tuple((lo[i] + hi[i]) / 2 for i in range(3))
    size = max(math.sqrt(sum((hi[i] - lo[i]) ** 2 for i in range(3))), 1e-4)
    fov_big = 2 * math.atan(ASSET_SENSOR / (2 * ASSET_FOCAL))
    if aspect >= 1:
        tan_h = math.tan(fov_big / 2)
        tan_v = tan_h / aspect
    else:
        tan_v = math.tan(fov_big / 2)
        tan_h = tan_v * aspect
    k = max(0.05, 1.0 - 2 * margin_pct / 100.0)
    tan_h *= k
    tan_v *= k
    target = center
    dist = size
    for _ in range(4):
        rel = [_v_sub(p, target) for p in pts]
        proj = [(_v_dot(v, right), _v_dot(v, up), _v_dot(v, fwd)) for v in rel]
        need = 0.0
        for x, y, z in proj:
            need = max(need, abs(x) / tan_h - z, abs(y) / tan_v - z)
        dist = max(need, size * 0.05)
        xs, ys = [], []
        for x, y, z in proj:
            depth = dist + z
            if depth <= 1e-6:
                continue
            xs.append(x / depth)
            ys.append(y / depth)
        if not xs:
            break
        cx = (min(xs) + max(xs)) / 2
        cy = (min(ys) + max(ys)) / 2
        if abs(cx) < 1e-4 and abs(cy) < 1e-4:
            break
        target = tuple(target[i] + right[i] * (cx * dist) + up[i] * (cy * dist) for i in range(3))
    return target, dist


class _ViewerBridge(QObject):
    viewEdited = Signal()

    @Slot(float, float, float, float)
    def view(self, qw, qx, qy, qz):
        self.viewEdited.emit()


class AssetViewer(QWidget):
    """3D preview of one asset (Qt Quick 3D). Created lazily; if Qt Quick 3D is missing the
    widget shows a message instead and the rest of the app keeps working."""

    viewEdited = Signal()

    def __init__(self):
        super().__init__()
        self.setMinimumSize(200, 150)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.quick = None
        self.root = None
        self.error = ""
        self.bridge = _ViewerBridge()
        self.bridge.viewEdited.connect(self.viewEdited)
        self._placeholder = QLabel("3D preview")
        self._placeholder.setAlignment(Qt.AlignCenter)
        self._placeholder.setObjectName("sub")
        self.lay.addWidget(self._placeholder)

    def ensure(self):
        """Create the Qt Quick 3D view. Returns True when it is usable."""
        if self.root is not None:
            return True
        if self.error:
            return False
        try:
            from PySide6.QtQuickWidgets import QQuickWidget
            import PySide6.QtQuick3D  # noqa: F401  (makes sure the module is shipped)
            if not os.path.isfile(ASSET_VIEWER_QML):
                raise RuntimeError(f"missing {ASSET_VIEWER_QML}")
            q = QQuickWidget(self)
            q.setResizeMode(QQuickWidget.SizeRootObjectToView)
            q.rootContext().setContextProperty("bridge", self.bridge)
            q.setClearColor(QColor("#f3f5fa"))
            q.setSource(QUrl.fromLocalFile(ASSET_VIEWER_QML))
            if q.status() == QQuickWidget.Error or q.rootObject() is None:
                raise RuntimeError("; ".join(e.toString() for e in q.errors()) or "QML did not load")
            self.quick = q
            self.root = q.rootObject()
            self._placeholder.hide()
            self.lay.addWidget(q)
            return True
        except Exception as e:
            self.error = str(e) or e.__class__.__name__
            self._placeholder.setText("3D preview is not available on this PC.\n" + self.error)
            self._placeholder.setWordWrap(True)
            print("3D preview unavailable:", self.error)
            return False

    def set(self, **props):
        if not self.ensure():
            return
        for k, v in props.items():
            self.root.setProperty(k, v)

    def get(self, name, default=None):
        if self.root is None:
            return default
        v = self.root.property(name)
        return default if v is None else v

    def view(self):
        """Current (azimuth, elevation, roll) of the viewer."""
        q = tuple(float(self.get(k, d)) for k, d in (("qw", 1.0), ("qx", 0.0), ("qy", 0.0), ("qz", 0.0)))
        return quat_to_view(q)

    def set_view(self, az, el, roll=0.0, **extra):
        qw, qx, qy, qz = view_to_quat(az, el, roll)
        self.set(qw=qw, qx=qx, qy=qy, qz=qz, **extra)

    def show_message(self, text, busy=False):
        if not self.ensure():
            return
        self.root.setProperty("busy", busy)
        self.root.setProperty("message", text)
        self.root.setProperty("source", QUrl())


class MainWindow(QMainWindow):
    RE_SAMPLE = re.compile(r"Sample (\d+)/(\d+)")
    RE_REMAIN = re.compile(r"Remaining:\s*([\d:.]+)")

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME}  v{APP_VERSION}")
        self.resize(1460, 940)
        self.setMinimumSize(1180, 760)
        self.setAcceptDrops(True)

        self.settings = load_settings()
        self.proc = None
        self.proc_mode = None
        self.proc_buffer = ""
        self.scan_json_path = None
        self.select_json_path = None
        self.scan_data = None
        self.key_to_item = {}
        self.stop_requested = False
        self.render_start = 0.0
        self.item_start = 0.0
        self.done_count = 0
        self.error_count = 0
        self.done_secs = []
        self.total = 0
        self.threads = []
        self.finish_info = None
        self.item_remaining = ""
        self.last_paths = {}
        self.last_image = None
        self.recent = []

        self._build_ui()
        self._load_into_ui()

        self.tick = QTimer(self)
        self.tick.timeout.connect(self._on_tick)
        self.tick.start(1000)

        self.find_blenders()
        if self.settings.get("auto_check_update", True):
            QTimer.singleShot(1500, lambda: self.check_update(silent=True))

    # ================================================================== UI
    def _btn(self, text, slot=None, obj_name=None, tip=None, icon=None, icon_color=None):
        b = QPushButton(text)
        if obj_name:
            b.setObjectName(obj_name)
        if slot:
            b.clicked.connect(slot)
        if tip:
            b.setToolTip(tip)
        if icon:
            b.setIcon(make_icon(icon, icon_color or SUB))
            b.setIconSize(QSize(16, 16))
        b.setCursor(Qt.PointingHandCursor)
        return b

    def _build_ui(self):
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._build_sidebar())

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_icon_page())        # 0 Icon & SCS
        self.stack.addWidget(self._build_asset_page())       # 1 Asset Render
        self.stack.addWidget(self._build_settings_page())    # 2 Settings
        self.stack.addWidget(self._build_info_page())        # 3 Info
        outer.addWidget(self.stack, 1)

    # ------------------------------------------------------------------ sidebar
    def _build_sidebar(self):
        sb = QFrame()
        sb.setObjectName("sidebar")
        sb.setFixedWidth(220)
        v = QVBoxLayout(sb)
        v.setContentsMargins(16, 20, 16, 16)
        v.setSpacing(4)

        brand = QHBoxLayout()
        logo = QLabel()
        ico = os.path.join(RES_DIR, "ui", "icon.png")
        if os.path.isfile(ico):
            logo.setPixmap(QPixmap(ico).scaled(34, 34, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        brand.addWidget(logo)
        bc = QVBoxLayout()
        bc.setSpacing(0)
        b1 = QLabel("RENDER BATCH")
        b1.setObjectName("brand")
        bc.addWidget(b1)
        b2 = QLabel("Batch render tool")
        b2.setObjectName("brandSub")
        bc.addWidget(b2)
        brand.addLayout(bc)
        brand.addStretch(1)
        v.addLayout(brand)
        v.addSpacing(22)

        self.nav_buttons = {}
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)

        def section(text):
            s = QLabel(text)
            s.setObjectName("section")
            v.addSpacing(6)
            v.addWidget(s)
            v.addSpacing(2)

        def nav(key, text, icon):
            b = self._btn("  " + text, lambda: self.show_page(key), "nav", icon=icon)
            b.setIconSize(QSize(18, 18))
            b.setCheckable(True)
            b.setProperty("icon_name", icon)
            self.nav_group.addButton(b)
            self.nav_buttons[key] = b
            v.addWidget(b)
            return b

        section("WORKSPACES")
        nav("icon", "Icon && SCS", "dashboard")
        nav("asset", "Asset Render", "image")
        v.addSpacing(10)
        section("GENERAL")
        nav("settings", "Settings", "settings")
        self.nav_info = nav("info", "Info && Update", "info")
        self.nav_buttons["icon"].setChecked(True)
        self._refresh_nav_icons()
        v.addStretch(1)

        prof = QFrame()
        prof.setObjectName("profile")
        ph = QHBoxLayout(prof)
        ph.setContentsMargins(10, 10, 10, 10)
        av = QLabel(APP_AUTHOR[:1].upper())
        av.setObjectName("avatarBig")
        av.setFixedSize(36, 36)
        av.setAlignment(Qt.AlignCenter)
        ph.addWidget(av)
        pc = QVBoxLayout()
        pc.setSpacing(0)
        n = QLabel(APP_AUTHOR)
        n.setStyleSheet("font-weight:800;")
        pc.addWidget(n)
        r = QLabel("App Creator")
        r.setObjectName("recentSub")
        pc.addWidget(r)
        ph.addLayout(pc)
        ph.addStretch(1)
        v.addWidget(prof)
        return sb

    @staticmethod
    def _elide(text, n):
        return text if len(text) <= n else text[: n - 1] + "…"

    # ------------------------------------------------------------------ shared builders
    def _workspace(self, title, subtitle, start_slot, test_slot=None):
        """Page skeleton shared by both workspaces: header (title + Start/Stop) and a body layout."""
        page = QWidget()
        pv = QVBoxLayout(page)
        pv.setContentsMargins(26, 20, 26, 20)
        pv.setSpacing(14)
        hrow = QHBoxLayout()
        hrow.setSpacing(10)
        col = QVBoxLayout()
        col.setSpacing(0)
        h = QLabel(title)
        h.setObjectName("h1")
        col.addWidget(h)
        status = QLabel(subtitle)
        status.setObjectName("sub")
        col.addWidget(status)
        hrow.addLayout(col)
        hrow.addStretch(1)
        stop = self._btn("  Stop Now", self.stop_now, "danger", icon="stop", icon_color=RED)
        stop.setEnabled(False)
        start = self._btn("  Start Render", start_slot, "primary", icon="play", icon_color="#ffffff")
        start.setMinimumWidth(170)
        self._ws_test = None
        if test_slot:
            self._ws_test = self._btn("  Test 1 file", test_slot, "test", icon="image", icon_color=PURPLE,
                                      tip="Render only the selected file (or the first ticked one) to check the look")
            hrow.addWidget(self._ws_test)
        hrow.addWidget(stop)
        hrow.addWidget(start)
        pv.addLayout(hrow)
        return page, pv, status, start, stop

    def _stats(self, pv, specs):
        row = QHBoxLayout()
        row.setSpacing(14)
        cards = []
        for title, bg, accent, value, sub in specs:
            c = StatCard(title, bg, accent)
            c.set(value, sub)
            row.addWidget(c)
            cards.append(c)
        pv.addLayout(row)
        return cards

    def _field(self, text):
        l = QLabel(text)
        l.setObjectName("fieldLabel")
        return l

    def _progress_card(self):
        """Shared by both workspaces: a Preview card (current item + big last image) and a Log card."""
        w = {}
        card = Card("Preview")
        card.lay.setSpacing(6)
        tr = QHBoxLayout()
        w["now"] = QLabel("Idle")
        w["now"].setObjectName("nowTitle")
        tr.addWidget(w["now"], 1)
        w["sample"] = QLabel("")
        w["sample"].setObjectName("sub")
        w["sample"].setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        tr.addWidget(w["sample"])
        card.lay.addLayout(tr)
        w["info"] = QLabel("Press Start Render to begin.")
        w["info"].setObjectName("sub")
        w["info"].setWordWrap(True)
        card.lay.addWidget(w["info"])
        w["bar"] = QProgressBar()
        w["bar"].setRange(0, 100)
        w["bar"].setValue(0)
        w["bar"].setFixedHeight(8)
        card.lay.addWidget(w["bar"])
        w["img"] = PreviewImage("No image yet  ·  2796 × 2048 preview")
        w["img"].setToolTip("Click to open the image")
        card.lay.addWidget(w["img"], 1)
        br = QHBoxLayout()
        br.setSpacing(16)
        w["cap"] = QLabel("Last finished image")
        w["cap"].setObjectName("sub")
        br.addWidget(w["cap"], 1)
        w["time"] = QLabel("")
        w["time"].setObjectName("sub")
        w["time"].setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        br.addWidget(w["time"])
        card.lay.addLayout(br)
        w["card"] = card

        lc = Card("Log", "Blender output")
        w["log"] = QPlainTextEdit()
        w["log"].setObjectName("log")
        w["log"].setReadOnly(True)
        w["log"].setMaximumBlockCount(30000)
        log = w["log"]
        lc.head.addWidget(self._btn("Save", lambda: self.save_log(log), "pill"))
        lc.head.addWidget(self._btn("Clear", log.clear, "pill"))
        lc.lay.addWidget(log, 1)
        w["verbose"] = QCheckBox("Show Blender sample lines")
        lc.lay.addWidget(w["verbose"])
        w["log_card"] = lc
        return w

    # ================================================================== Icon & SCS workspace
    def _build_icon_page(self):
        page, pv, self.lbl_status, self.btn_render, self.btn_stop = self._workspace(
            "Icon & SCS", "Batch render the Scs_N / Icon_N collections of a prepared .blend file.",
            self.start_render)

        self.st_total, self.st_selected, self.st_done, self.st_time = self._stats(pv, [
            ("Images In Scene", "#eaf3ff", BLUE, "0", "Scan a scene to count"),
            ("Will Render", "#fff3e6", ORANGE, "0", "Mode: render all"),
            ("Rendered", "#f1edff", PURPLE, "0 / 0", "No errors"),
            ("Elapsed Time", "#ffeef2", PINK, "00:00", "ETA --:--"),
        ])

        row1 = QHBoxLayout()
        row1.setSpacing(14)
        # --- source
        src = Card("Source", "Prepared .blend file and output folder")
        g = QGridLayout()
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(10)
        g.setColumnStretch(1, 1)
        g.addWidget(self._field("Blend file"), 0, 0)
        self.ed_blend = QLineEdit()
        self.ed_blend.setPlaceholderText("Drop your prepared .blend here or click Browse")
        g.addWidget(self.ed_blend, 0, 1)
        g.addWidget(self._btn("Browse", self.browse_blend), 0, 2)
        self.btn_scan = self._btn("Scan", self.start_scan, tip="Read the .blend and list Scs_N / Icon_N", icon="scan")
        g.addWidget(self.btn_scan, 0, 3)
        g.addWidget(self._field("Output folder"), 1, 0)
        self.ed_out = QLineEdit()
        self.ed_out.setPlaceholderText("Folder for the PNG images")
        g.addWidget(self.ed_out, 1, 1)
        g.addWidget(self._btn("Browse", self.browse_out), 1, 2)
        g.addWidget(self._btn("Open", self.open_out, icon="folder"), 1, 3)
        src.lay.addLayout(g)
        note = QLabel("Each root object in Scs_N / Icon_N → one image (children included). Setup is always "
                      "visible; Map renders as its own image; scs_render_separate objects render last.")
        note.setObjectName("sub")
        note.setWordWrap(True)
        src.lay.addWidget(note)
        src.lay.addStretch(1)
        row1.addWidget(src, 5)

        # --- options
        opt = Card("Render Options", "Applied to every Scs_N / Icon_N collection")
        g = QGridLayout()
        g.setHorizontalSpacing(10)
        g.setVerticalSpacing(10)
        g.addWidget(self._field("Scs_N size"), 0, 0)
        self.sp_scs_w = self._size_spin(DEFAULT_RES["Scs"][0])
        self.sp_scs_h = self._size_spin(DEFAULT_RES["Scs"][1])
        g.addWidget(self.sp_scs_w, 0, 1)
        g.addWidget(self._x_label(), 0, 2)
        g.addWidget(self.sp_scs_h, 0, 3)
        g.addWidget(self._field("Icon_N size"), 1, 0)
        self.sp_icon_w = self._size_spin(DEFAULT_RES["Icon"][0])
        self.sp_icon_h = self._size_spin(DEFAULT_RES["Icon"][1])
        g.addWidget(self.sp_icon_w, 1, 1)
        g.addWidget(self._x_label(), 1, 2)
        g.addWidget(self.sp_icon_h, 1, 3)
        g.addWidget(self._field("Resolution scale"), 2, 0)
        self.sp_percent = QSpinBox()
        self.sp_percent.setRange(1, 100)
        self.sp_percent.setValue(100)
        self.sp_percent.setSuffix(" %")
        self.sp_percent.setToolTip("100% = exact size. Use 10-25% for quick test renders.")
        self.sp_percent.valueChanged.connect(self._on_size_changed)
        g.addWidget(self.sp_percent, 2, 1)
        g.addWidget(self._field("Start frame"), 2, 2, Qt.AlignRight)
        self.sp_frame = QSpinBox()
        self.sp_frame.setRange(-100000, 100000)
        self.sp_frame.setValue(2)
        self.sp_frame.setToolTip("Collection N renders at frame Start + (N - 1)")
        self.sp_frame.valueChanged.connect(self._on_size_changed)
        g.addWidget(self.sp_frame, 2, 3)
        self.lbl_size_preview = QLabel("")
        self.lbl_size_preview.setObjectName("sub")
        g.addWidget(self.lbl_size_preview, 3, 1, 1, 3)
        opt.head.addWidget(self._btn("Reset to default", self.reset_sizes, "pill",
                                     tip="Scs 2796×2048, Icon 2048×2048, 100%, start frame 2"))
        g.setColumnStretch(1, 1)
        g.setColumnStretch(3, 1)
        opt.lay.addLayout(g)
        opt.lay.addStretch(1)
        row1.addWidget(opt, 6)
        pv.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(14)
        row2.addWidget(self._build_items_card(), 8)
        p = self._progress_card()
        self.lbl_now, self.lbl_now_info, self.lbl_sample = p["now"], p["info"], p["sample"]
        self.pb_item, self.lbl_time, self.img, self.lbl_img = p["bar"], p["time"], p["img"], p["cap"]
        self.log, self.chk_verbose = p["log"], p["verbose"]
        self.img.mousePressEvent = lambda e: self.open_last_image()
        row2.addWidget(p["log_card"], 6)
        row2.addWidget(p["card"], 9)
        pv.addLayout(row2, 1)
        return page

    def _x_label(self):
        x = QLabel("×")
        x.setObjectName("sub")
        x.setAlignment(Qt.AlignCenter)
        return x

    def _build_items_card(self):
        card = Card("Scene Items")
        card.lay.setSpacing(8)
        sr = QHBoxLayout()
        sr.setSpacing(6)
        self.ed_search = QLineEdit()
        self.ed_search.setObjectName("search")
        self.ed_search.setPlaceholderText("Search...")
        self.ed_search.addAction(make_icon("search", SUB), QLineEdit.LeadingPosition)
        self.ed_search.setClearButtonEnabled(True)
        self.ed_search.textChanged.connect(self.apply_filter)
        sr.addWidget(self.ed_search, 1)
        self.cmb_filter = QComboBox()
        self.cmb_filter.addItems(["Show: all", "Show: Scs", "Show: Icon", "Show: Custom",
                                  "Show: maps", "Show: objects"])
        self.cmb_filter.setFixedWidth(130)
        self.cmb_filter.currentIndexChanged.connect(self.apply_filter)
        sr.addWidget(self.cmb_filter)
        card.lay.addLayout(sr)

        row = QHBoxLayout()
        row.setSpacing(6)
        self.rb_all = QRadioButton("Render all")
        self.rb_checked = QRadioButton("Checked only")
        for rb in (self.rb_all, self.rb_checked):
            rb.setObjectName("mode")
            rb.setCursor(Qt.PointingHandCursor)
        self.mode_group = QButtonGroup(self)
        self.mode_group.addButton(self.rb_all)
        self.mode_group.addButton(self.rb_checked)
        self.rb_all.setChecked(True)
        self.rb_all.toggled.connect(lambda *_: self._update_stats())
        row.addWidget(self.rb_all)
        row.addWidget(self.rb_checked)
        row.addStretch(1)
        card.lay.addLayout(row)
        row = QHBoxLayout()
        row.setSpacing(6)
        tick = QLabel("Tick:")
        tick.setObjectName("sub")
        row.addWidget(tick)
        for text, slot in (("All", lambda: self.set_all_checked(True)),
                           ("None", lambda: self.set_all_checked(False)),
                           ("Scs only", lambda: self.check_prefix("Scs")),
                           ("Icon only", lambda: self.check_prefix("Icon"))):
            row.addWidget(self._btn(text, slot, "pill"))
        row.addStretch(1)
        card.lay.addLayout(row)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Name", "Type", "Status"])
        self.tree.setAlternatingRowColors(True)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tree.header().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.tree.itemChanged.connect(self._on_tree_changed)
        self.tree.itemDoubleClicked.connect(self._on_tree_double)
        card.lay.addWidget(self.tree, 1)

        self.lbl_scene = QLabel("No scene scanned yet. Choose a .blend file in Source.")
        self.lbl_scene.setObjectName("sub")
        self.lbl_scene.setWordWrap(True)
        card.lay.addWidget(self.lbl_scene)
        return card

    # ================================================================== dialogs
    def _size_spin(self, val):
        sp = QSpinBox()
        sp.setRange(16, 16384)
        sp.setSingleStep(2)
        sp.setValue(val)
        sp.setSuffix(" px")
        sp.setMinimumWidth(120)
        sp.valueChanged.connect(self._on_size_changed)
        return sp

    def _page(self, title, subtitle):
        """A page in the main area (same header style as the Dashboard)."""
        page = QWidget()
        pv = QVBoxLayout(page)
        pv.setContentsMargins(26, 20, 26, 20)
        pv.setSpacing(16)
        col = QVBoxLayout()
        col.setSpacing(0)
        h = QLabel(title)
        h.setObjectName("h1")
        col.addWidget(h)
        sub = QLabel(subtitle)
        sub.setObjectName("sub")
        col.addWidget(sub)
        pv.addLayout(col)
        outer = QVBoxLayout()
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)
        pv.addLayout(outer, 1)
        return page, outer

    def _dlg_card(self, title):
        f = QFrame()
        f.setObjectName("dlgCard")
        shadow(f, 20, 16, 4)
        v = QVBoxLayout(f)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(10)
        t = QLabel(title)
        t.setObjectName("h2")
        v.addWidget(t)
        v.setAlignment(Qt.AlignTop)
        return f, v

    def _build_settings_page(self):
        page, outer = self._page("Settings", "General settings shared by Icon & SCS and Asset Render. "
                                             "Changes are saved automatically.")

        f, v = self._dlg_card("Blender executable")
        row = QHBoxLayout()
        self.cmb_blender = QComboBox()
        self.cmb_blender.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.cmb_blender.setToolTip("Blender installs found automatically (registry, Program Files, Steam, PATH...)")
        row.addWidget(self.cmb_blender, 1)
        self.btn_find = self._btn("Detect again", self.find_blenders, icon="scan")
        row.addWidget(self.btn_find)
        row.addWidget(self._btn("Browse...", self.browse_blender))
        v.addLayout(row)
        hint = QLabel("Blender is detected automatically and the newest version is listed first. "
                      "Use Browse... if your version is not in the list.")
        hint.setObjectName("sub")
        hint.setWordWrap(True)
        v.addWidget(hint)
        outer.addWidget(f)

        f, v = self._dlg_card("Render device")
        self.chk_gpu = QCheckBox("Force GPU rendering (Cycles)")
        self.chk_gpu.setToolTip("Tries OptiX, CUDA, HIP, Metal and oneAPI in that order")
        v.addWidget(self.chk_gpu)
        gh = QLabel("When off, the device saved in the .blend file is used (Icon & SCS) or the CPU (Asset Render). "
                    "The first GPU render can take a few minutes while shaders compile.")
        gh.setObjectName("sub")
        gh.setWordWrap(True)
        v.addWidget(gh)
        outer.addWidget(f)
        outer.addStretch(1)
        return page

    def _build_info_page(self):
        page, outer = self._page("Info & Update", "About this app and software updates")

        f = QFrame()
        f.setObjectName("dlgCard")
        shadow(f, 20, 16, 4)
        hh = QHBoxLayout(f)
        hh.setContentsMargins(16, 14, 16, 14)
        hh.setSpacing(14)
        logo = QLabel()
        ico = os.path.join(RES_DIR, "ui", "icon.png")
        if os.path.isfile(ico):
            logo.setPixmap(QPixmap(ico).scaled(64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        hh.addWidget(logo)
        tc = QVBoxLayout()
        tc.setSpacing(0)
        t = QLabel("Render Batch")
        t.setObjectName("h1")
        tc.addWidget(t)
        ver = QLabel(f"Version {APP_VERSION}")
        ver.setObjectName("sub")
        tc.addWidget(ver)
        hh.addLayout(tc)
        hh.addStretch(1)
        outer.addWidget(f)

        row2 = QHBoxLayout()
        row2.setSpacing(14)
        outer.addLayout(row2)

        f, v = self._dlg_card("About")
        g = QGridLayout()
        g.setColumnStretch(1, 1)
        g.setVerticalSpacing(8)
        a = QLabel("Created by")
        a.setObjectName("fieldLabel")
        g.addWidget(a, 0, 0)
        au = QLabel(APP_AUTHOR)
        au.setObjectName("author")
        g.addWidget(au, 0, 1)
        d = QLabel("Description")
        d.setObjectName("fieldLabel")
        g.addWidget(d, 1, 0, Qt.AlignTop)
        desc = QLabel("Batch renders Icon / SCS images (Scs_N, Icon_N, Map, Custom) from a prepared "
                      "Blender file, running Blender in the background.")
        desc.setWordWrap(True)
        desc.setMinimumHeight(58)
        g.addWidget(desc, 1, 1)
        gh = QLabel("GitHub")
        gh.setObjectName("fieldLabel")
        g.addWidget(gh, 2, 0)
        link = QLabel(f'<a style="color:{PURPLE}; text-decoration:none" href="{updater.REPO_URL}">'
                      f'{updater.REPO_URL.replace("https://", "")}</a>')
        link.setOpenExternalLinks(True)
        g.addWidget(link, 2, 1)
        v.addLayout(g)
        row2.addWidget(f, 1)

        f, v = self._dlg_card("Update")
        self.lbl_update_status = QLabel(f"You are on v{APP_VERSION}. Not checked yet.")
        self.lbl_update_status.setWordWrap(True)
        v.addWidget(self.lbl_update_status)
        row = QHBoxLayout()
        self.btn_update = self._btn("  Check for updates", lambda: self.check_update(silent=False), "primary",
                                    f"Check {updater.RELEASES_URL}", icon="update", icon_color="#ffffff")
        self.btn_update.setMinimumHeight(42)
        row.addWidget(self.btn_update)
        rel = QLabel(f'<a style="color:{PURPLE}; text-decoration:none" href="{updater.RELEASES_URL}">'
                     f'View all releases</a>')
        rel.setOpenExternalLinks(True)
        row.addWidget(rel)
        row.addStretch(1)
        v.addLayout(row)
        self.chk_auto_update = QCheckBox("Check for updates when the app starts")
        v.addWidget(self.chk_auto_update)
        row2.addWidget(f, 1)

        f, v = self._dlg_card("What's new in this version")
        self.lbl_whats_new = QLabel(self._read_release_notes())
        self.lbl_whats_new.setWordWrap(True)
        self.lbl_whats_new.setTextFormat(Qt.MarkdownText)
        v.addWidget(self.lbl_whats_new)
        outer.addWidget(f)
        outer.addStretch(1)

        foot = QLabel(f"© {time.strftime('%Y')} {APP_AUTHOR}. All rights reserved.")
        foot.setObjectName("sub")
        outer.addWidget(foot)
        return page

    @staticmethod
    def _read_release_notes():
        try:
            with open(os.path.join(RES_DIR, "release_notes.md"), "r", encoding="utf-8") as f:
                lines = [l for l in f.read().strip().splitlines() if not l.startswith("**Render Batch v")]
            return "\n".join(lines).strip() or "No release notes."
        except Exception:
            return 'No release notes.'

    # ================================================================== Asset Render page
    @staticmethod
    def asset_output_name(stem):
        """Boy-Loop-Idle -> Boy ; anything after '-Loop' is removed."""
        idx = stem.lower().find("-loop")
        name = stem[:idx] if idx > 0 else stem
        name = re.sub(r'[<>:"/\\|?*]+', "_", name).strip(" .") or "unnamed"
        return name

    def _build_asset_page(self):
        page, pv, self.a_status, self.a_btn_start, self.a_btn_stop = self._workspace(
            "Asset Render", "Render a folder of FBX files - camera, lights and framing are set up automatically.",
            self.asset_start, test_slot=lambda: self.asset_start(test=True))
        self.a_btn_test = self._ws_test

        self.a_st_total, self.a_st_selected, self.a_st_done, self.a_st_time = self._stats(pv, [
            ("FBX Files", "#eaf3ff", BLUE, "0", "Choose a folder"),
            ("Will Render", "#fff3e6", ORANGE, "0", "Ticked files"),
            ("Rendered", "#f1edff", PURPLE, "0 / 0", "No errors"),
            ("Elapsed Time", "#ffeef2", PINK, "00:00", "ETA --:--"),
        ])

        row1 = QHBoxLayout()
        row1.setSpacing(14)
        # --- source
        src = Card("Source", "FBX folder and output folder")
        g = QGridLayout()
        g.setHorizontalSpacing(8)
        g.setVerticalSpacing(10)
        g.setColumnStretch(1, 1)
        g.addWidget(self._field("FBX folder"), 0, 0)
        self.a_ed_dir = QLineEdit()
        self.a_ed_dir.setPlaceholderText("Drop a folder here or click Browse")
        self.a_ed_dir.editingFinished.connect(self.asset_scan)
        g.addWidget(self.a_ed_dir, 0, 1)
        g.addWidget(self._btn("Browse", self.asset_browse_dir), 0, 2)
        g.addWidget(self._btn("Refresh", self.asset_scan, icon="scan"), 0, 3)
        g.addWidget(self._field("Output folder"), 1, 0)
        self.a_ed_out = QLineEdit()
        self.a_ed_out.setPlaceholderText("Folder for the PNG images")
        g.addWidget(self.a_ed_out, 1, 1)
        g.addWidget(self._btn("Browse", self.asset_browse_out), 1, 2)
        g.addWidget(self._btn("Open", self.asset_open_out, icon="folder"), 1, 3)
        src.lay.addLayout(g)
        self.a_chk_sub = QCheckBox("Include subfolders")
        self.a_chk_sub.toggled.connect(lambda *_: self.asset_scan())
        src.lay.addWidget(self.a_chk_sub)
        note = QLabel("Image name = FBX name, everything from “-Loop” removed (Boy-Loop-Idle.fbx → Boy.png). "
                      "Parents are rendered together with all their children.")
        note.setObjectName("sub")
        note.setWordWrap(True)
        src.lay.addWidget(note)
        src.lay.addStretch(1)
        row1.addWidget(src, 5)

        # --- options
        opt = Card("Render Options", "Camera, lights and framing are automatic")
        g = QGridLayout()
        g.setHorizontalSpacing(10)
        g.setVerticalSpacing(10)
        g.addWidget(self._field("Camera angle"), 0, 0)
        vrow = QHBoxLayout()
        vrow.setSpacing(6)
        self.a_rb_34 = QRadioButton("3/4 view")
        self.a_rb_front = QRadioButton("Front view")
        self.a_view_group = QButtonGroup(self)
        for rb in (self.a_rb_34, self.a_rb_front):
            rb.setObjectName("mode")
            rb.setCursor(Qt.PointingHandCursor)
            self.a_view_group.addButton(rb)
            vrow.addWidget(rb)
        self.a_rb_34.setChecked(True)
        vrow.addStretch(1)
        g.addLayout(vrow, 0, 1)
        g.addWidget(self._field("Asset type"), 0, 2, Qt.AlignRight)
        self.a_cmb_kind = QComboBox()
        self.a_cmb_kind.addItems(["Auto", "Object / prop", "Skin / character"])
        self.a_cmb_kind.setToolTip("Auto: a file with a rig (armature) or '-Loop' in its name is treated as a skin.\n"
                                   "Object: camera a bit from above, sharp pixel textures (eggs, blocks...).\n"
                                   "Skin: camera at eye level, gentle 3/4 turn, soft light, smooth textures.")
        g.addWidget(self.a_cmb_kind, 0, 3)

        g.addWidget(self._field("Image size"), 1, 0)
        self.a_sp_w = QSpinBox()
        self.a_sp_h = QSpinBox()
        for sp in (self.a_sp_w, self.a_sp_h):
            sp.setRange(16, 16384)
            sp.setValue(2048)
            sp.setSuffix(" px")
        g.addWidget(self.a_sp_w, 1, 1)
        g.addWidget(self._x_label(), 1, 2)
        g.addWidget(self.a_sp_h, 1, 3)

        g.addWidget(self._field("Camera height"), 2, 0)
        self.a_sp_elev = QSpinBox()
        self.a_sp_elev.setRange(-46, 89)
        self.a_sp_elev.setSuffix(" °")
        self.a_sp_elev.setSpecialValueText("Auto")
        self.a_sp_elev.setValue(-46)
        self.a_sp_elev.setToolTip("Angle of the camera above the asset.\n"
                                  "Auto: objects 20° (3/4) / 8° (front), skins 6° (3/4) / 4° (front).")
        g.addWidget(self.a_sp_elev, 2, 1)
        g.addWidget(self._field("Margin"), 2, 2, Qt.AlignRight)
        self.a_sp_margin = QSpinBox()
        self.a_sp_margin.setRange(0, 40)
        self.a_sp_margin.setSuffix(" %")
        self.a_sp_margin.setValue(6)
        self.a_sp_margin.setToolTip("Empty space kept around the asset")
        g.addWidget(self.a_sp_margin, 2, 3)

        g.addWidget(self._field("Engine"), 3, 0)
        self.a_cmb_engine = QComboBox()
        self.a_cmb_engine.addItems(["Cycles (best look)", "EEVEE (fastest)"])
        g.addWidget(self.a_cmb_engine, 3, 1)
        g.addWidget(self._field("Samples"), 3, 2, Qt.AlignRight)
        self.a_sp_samples = QSpinBox()
        self.a_sp_samples.setRange(1, 4096)
        self.a_sp_samples.setValue(64)
        g.addWidget(self.a_sp_samples, 3, 3)

        g.addWidget(self._field("Light strength"), 4, 0)
        self.a_sp_light = QSpinBox()
        self.a_sp_light.setRange(10, 400)
        self.a_sp_light.setValue(100)
        self.a_sp_light.setSuffix(" %")
        self.a_sp_light.setToolTip("Changing it shows a quick render of the selected file in the Preview")
        lrow = QHBoxLayout()
        lrow.setSpacing(6)
        lrow.addWidget(self.a_sp_light, 1)
        self.a_btn_lp = self._btn("Preview", lambda: self._lp_render(show=True), "pill")
        self.a_btn_lp.setToolTip("Quick render of the selected file with the current light (small size, few samples)")
        lrow.addWidget(self.a_btn_lp)
        g.addLayout(lrow, 4, 1)
        chk = QHBoxLayout()
        self.a_chk_transparent = QCheckBox("Transparent bg")
        self.a_chk_transparent.setChecked(True)
        self.a_chk_pixel = QCheckBox("Sharp pixel textures")
        self.a_chk_pixel.setChecked(True)
        self.a_chk_pixel.setToolTip("Closest filtering, keeps voxel / pixel-art textures crisp.\n"
                                    "Only used for objects - skins always keep smooth textures.")
        chk.addWidget(self.a_chk_transparent)
        chk.addWidget(self.a_chk_pixel)
        chk.addStretch(1)
        g.addLayout(chk, 4, 2, 1, 2)
        g.setColumnStretch(1, 1)
        g.setColumnStretch(3, 1)
        opt.lay.addLayout(g)
        opt.lay.addStretch(1)
        row1.addWidget(opt, 6)
        pv.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(14)
        c3 = Card("FBX Files", "Tick the files to render")
        tick = QLabel("Tick:")
        tick.setObjectName("sub")
        c3.head.addWidget(tick)
        c3.head.addWidget(self._btn("All", lambda: self.asset_check_all(True), "pill"))
        c3.head.addWidget(self._btn("None", lambda: self.asset_check_all(False), "pill"))
        self.a_tree = QTreeWidget()
        self.a_tree.setRootIsDecorated(False)
        self.a_tree.setHeaderLabels(["FBX file", "Image name", "Angle", "Status"])
        self.a_tree.setAlternatingRowColors(True)
        self.a_tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.a_tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.a_tree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.a_tree.header().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.a_tree.header().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.a_tree.headerItem().setToolTip(2, "Camera angle for this file.\n"
                                               "Default = Camera angle / Camera height of the Render Options.\n"
                                               "Click the cell to flip the asset 180°, right-click for more.\n"
                                               "Pick any angle in the 3D preview → Use for this file.")
        self.a_tree.itemChanged.connect(lambda *_: self._asset_count())
        self.a_tree.itemDoubleClicked.connect(self._asset_open_item)
        self.a_tree.itemClicked.connect(self._asset_item_clicked)
        self.a_tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.a_tree.customContextMenuRequested.connect(self._asset_turn_menu)
        self.a_tree.currentItemChanged.connect(lambda *_: self._pv_schedule())
        c3.lay.addWidget(self.a_tree, 1)
        turn_note = QLabel("Select a file to see it in 3D in the Preview, rotate it and press “Use for this file” "
                           "or “Apply to ticked”. Click the Angle cell to flip an asset 180°. Saved per file.")
        turn_note.setObjectName("sub")
        turn_note.setWordWrap(True)
        c3.lay.addWidget(turn_note)
        self.a_lbl_count = QLabel("No folder selected.")
        self.a_lbl_count.setObjectName("sub")
        c3.lay.addWidget(self.a_lbl_count)
        row2.addWidget(c3, 7)

        p = self._progress_card()
        self.a_lbl_now, self.a_lbl_info, self.a_lbl_sample = p["now"], p["info"], p["sample"]
        self.a_bar, self.a_lbl_time, self.a_img, self.a_lbl_img = p["bar"], p["time"], p["img"], p["cap"]
        self.a_log, self.a_chk_verbose = p["log"], p["verbose"]
        self.a_img.mousePressEvent = lambda e: self._asset_open_path(self.a_last_image)
        self._asset_build_viewer(p)
        row2.addWidget(p["log_card"], 6)
        row2.addWidget(p["card"], 9)
        pv.addLayout(row2, 1)

        self.a_items = {}
        self.a_paths = {}
        self.a_last_image = None
        self.a_jobs_path = None
        self.a_total = 0
        self.a_done = 0
        self.a_errors = 0
        self.a_secs = []
        self.a_start_time = 0.0
        self.a_finish = None
        return page

    # ---- asset helpers
    def asset_browse_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Select FBX folder", self.a_ed_dir.text())
        if d:
            self.a_ed_dir.setText(os.path.abspath(d))
            if not self.a_ed_out.text().strip():
                self.a_ed_out.setText(os.path.join(os.path.abspath(d), "Render"))
            self.asset_scan()

    def asset_browse_out(self):
        d = QFileDialog.getExistingDirectory(self, "Select output folder", self.a_ed_out.text())
        if d:
            self.a_ed_out.setText(os.path.abspath(d))

    def asset_open_out(self):
        d = self.a_ed_out.text().strip()
        if d and os.path.isdir(d):
            QDesktopServices.openUrl(QUrl.fromLocalFile(d))
        else:
            QMessageBox.information(self, APP_NAME, "The output folder does not exist yet.")

    def _asset_open_path(self, p):
        if p and os.path.isfile(p):
            QDesktopServices.openUrl(QUrl.fromLocalFile(p))

    def _asset_open_item(self, item, col):
        self._asset_open_path(self.a_paths.get(item.data(0, Qt.UserRole)))

    def _asset_key(self):
        return os.path.normcase(os.path.abspath(self.a_ed_dir.text().strip().strip('"') or "_"))

    def _asset_remember_unchecked(self):
        """Remember the ticks the user changed by hand (compared with the default tick of each file)."""
        if not self.a_items:
            return
        un, on = [], []
        for k, it in self.a_items.items():
            ticked = it.checkState(0) == Qt.Checked
            default = it.data(0, Qt.UserRole + 1) is not False
            if ticked != default:
                (on if ticked else un).append(k)
        self.settings.setdefault("asset_unchecked", {})[self._asset_key_dir] = un
        self.settings.setdefault("asset_checked", {})[self._asset_key_dir] = on

    @staticmethod
    def _is_loop_idle(rel):
        return "-loop-idle" in os.path.basename(rel).lower()

    def _asset_idle_rule(self, rels):
        """Skin folders: only the *-Loop-Idle files are ticked by default (Asset type Auto or Skin)."""
        return self.a_cmb_kind.currentIndex() != 1 and any(self._is_loop_idle(r) for r in rels)

    # ---- per-file camera angle
    # Each file has either a "turn" (0/90/180/270, relative to the default angle) or its own
    # absolute angle (azimuth, elevation) picked in the 3D preview. Setting one clears the other.
    def _asset_turn_of(self, it):
        try:
            return int(it.data(2, Qt.UserRole) or 0) % 360
        except (TypeError, ValueError):
            return 0

    def _asset_angle_of(self, it):
        a = it.data(2, Qt.UserRole + 1)
        if isinstance(a, (list, tuple)) and len(a) in (2, 3):
            try:
                return float(a[0]), float(a[1]), float(a[2]) if len(a) == 3 else 0.0
            except (TypeError, ValueError):
                return None
        return None

    def _asset_set_pose(self, it, turn=0, angle=None, save=True):
        turn = int(turn) % 360
        if angle is not None:
            roll = float(angle[2]) if len(angle) > 2 else 0.0
            angle = (round(norm_angle(angle[0]), 2), round(max(-90.0, min(90.0, float(angle[1]))), 2),
                     round(norm_angle(roll), 2))
            if abs(angle[2]) < 0.05:
                angle = angle[:2] + (0.0,)
            turn = 0
        self.a_tree.blockSignals(True)
        it.setData(2, Qt.UserRole, turn)
        it.setData(2, Qt.UserRole + 1, list(angle) if angle else None)
        if angle:
            it.setText(2, f"{angle[0]:.0f}° / {angle[1]:.0f}°" + (f" / {angle[2]:.0f}°" if angle[2] else ""))
            it.setToolTip(2, f"Horizontal {angle[0]:.1f}°, height {angle[1]:.1f}°"
                             + (f", tilt {angle[2]:.1f}°" if angle[2] else ""))
            it.setForeground(2, QBrush(C_PART))
        elif turn:
            it.setText(2, f"Turn {turn}°")
            it.setForeground(2, QBrush(C_RENDERING))
        else:
            it.setText(2, "Default")
            it.setForeground(2, QBrush(C_DIM))
        it.setTextAlignment(2, Qt.AlignCenter)
        self.a_tree.blockSignals(False)
        if not save:
            return
        key = it.data(0, Qt.UserRole)
        turns = self.settings.setdefault("asset_turn", {}).setdefault(self._asset_key_dir, {})
        angles = self.settings.setdefault("asset_angle", {}).setdefault(self._asset_key_dir, {})
        if turn:
            turns[key] = turn
        else:
            turns.pop(key, None)
        if angle:
            angles[key] = list(angle)
        else:
            angles.pop(key, None)

    def _asset_angle_job(self, it):
        ang = self._asset_angle_of(it)
        return {"azimuth": ang[0], "elevation": ang[1], "roll": ang[2]} if ang else {}

    def _asset_set_turn(self, it, deg):
        self._asset_set_pose(it, turn=deg)

    def _asset_rotate(self, it, delta):
        """Turn the asset by delta degrees (180 = show the other side)."""
        ang = self._asset_angle_of(it)
        if ang:
            # turning the asset by T == moving the camera by -T
            self._asset_set_pose(it, angle=(ang[0] - delta, ang[1], ang[2]))
        else:
            self._asset_set_pose(it, turn=self._asset_turn_of(it) + delta)

    def _asset_item_clicked(self, it, col):
        if col == 2 and not self._busy():
            self._asset_rotate(it, 180)
            save_settings(self._collect_settings())
            self._pv_after_pose_change(it)

    def _asset_turn_menu(self, pos):
        it = self.a_tree.itemAt(pos)
        if it is None or self._busy():
            return
        sel = self.a_tree.selectedItems()
        if it not in sel:
            self.a_tree.clearSelection()
            it.setSelected(True)
            sel = [it]
        menu = QMenu(self)
        n = len(sel)
        head = menu.addAction(f"Angle of {n} file(s)" if n > 1 else "Angle of this asset")
        head.setEnabled(False)
        menu.addSeparator()
        acts = {}
        for key, text in (("flip", "Flip 180°  (show the other side)"), ("left", "Turn +90°"),
                          ("right", "Turn −90°"), ("reset", "Back to default")):
            acts[menu.addAction(text)] = key
        pv_angle = self._pv_current_angle()
        if pv_angle is not None:
            menu.addSeparator()
            acts[menu.addAction(f"Use the 3D preview angle ({pv_angle[0]:.0f}° / {pv_angle[1]:.0f}°)")] = "pv"
        chosen = menu.exec(self.a_tree.viewport().mapToGlobal(pos))
        if chosen not in acts:
            return
        what = acts[chosen]
        for i in sel:
            if what == "flip":
                self._asset_rotate(i, 180)
            elif what == "left":
                self._asset_rotate(i, 90)
            elif what == "right":
                self._asset_rotate(i, -90)
            elif what == "reset":
                self._asset_set_pose(i)
            elif what == "pv":
                self._asset_set_pose(i, angle=pv_angle)
        save_settings(self._collect_settings())
        cur = self.a_tree.currentItem()
        if cur in sel:
            self._pv_after_pose_change(cur)

    # ================================================================== 3D preview
    def _asset_build_viewer(self, p):
        card = p["card"]
        # Qt limitation: a QQuickWidget inside a QGraphicsEffect (the card shadow) draws once and
        # never refreshes -> no rotation. This card gets a border instead of a shadow.
        card.setGraphicsEffect(None)
        card.setStyleSheet("QFrame#card { border: 1px solid #e3e7f0; }")
        idx = card.lay.indexOf(self.a_img)
        card.lay.removeWidget(self.a_img)
        self.a_view_stack = QStackedWidget()
        self.a_viewer = AssetViewer()
        self.a_viewer.viewEdited.connect(self._pv_angle_dragged)
        self.a_view_stack.addWidget(self.a_viewer)
        self.a_view_stack.addWidget(self.a_img)
        card.lay.insertWidget(idx, self.a_view_stack, 1)

        self.a_btn_3d = self._btn("3D view", lambda: self._pv_show(True), "pill")
        self.a_btn_lastimg = self._btn("Last image", lambda: self._pv_show(False), "pill")
        for b in (self.a_btn_3d, self.a_btn_lastimg):
            b.setCheckable(True)
            card.head.addWidget(b)

        bar = QHBoxLayout()
        bar.setSpacing(6)
        self.a_pv_bar = QWidget()
        self.a_pv_bar.setLayout(bar)
        bar.setContentsMargins(0, 0, 0, 0)
        self.a_btn_pv_reset = self._btn("Reset view", self._pv_reset, "pill")
        self.a_btn_pv_reset.setToolTip("Back to the angle saved for this file (or the default)")
        self.a_btn_pv_use = self._btn("Use for this file", self._pv_use_this)
        self.a_btn_pv_use.setToolTip("Save the current 3D angle for the selected file(s)")
        self.a_btn_pv_all = self._btn("Apply to ticked", self._pv_apply_ticked)
        self.a_btn_pv_all.setToolTip("Save the current 3D angle for every ticked file")
        self.a_btn_pv_clear = self._btn("Default", self._pv_clear, "pill")
        self.a_btn_pv_clear.setToolTip("Remove the saved angle of the selected file(s): use Camera angle / height")
        bar.addWidget(self.a_btn_pv_reset)
        bar.addWidget(self.a_btn_pv_clear)
        bar.addStretch(1)
        bar.addWidget(self.a_btn_pv_use)
        bar.addWidget(self.a_btn_pv_all)
        card.lay.insertWidget(idx + 1, self.a_pv_bar)

        self.pv_proc = None
        self.pv_pending = None          # rel of the file waiting for an export
        self.pv_running_rel = None
        self.pv_meta = {}               # rel -> {"glb", "kind", "points"}
        self.pv_rel = None              # file shown in the viewer
        self.pv_fit_args = None
        self.pv_timer = QTimer(self)
        self.pv_timer.setSingleShot(True)
        self.pv_timer.timeout.connect(self._pv_request_current)
        self.pv_fit_timer = QTimer(self)
        self.pv_fit_timer.setSingleShot(True)
        self.pv_fit_timer.timeout.connect(self._pv_refit)
        self._pv_show(True, auto=True)
        self._pv_buttons()
        self._pv_cleanup_cache()
        for rb in (self.a_rb_34, self.a_rb_front):
            rb.toggled.connect(self._pv_options_changed)
        for sp in (self.a_sp_elev, self.a_sp_margin, self.a_sp_w, self.a_sp_h):
            sp.valueChanged.connect(self._pv_options_changed)
        # these change the exported preview itself (asset type / texture filtering)
        self.a_cmb_kind.currentIndexChanged.connect(lambda *_: (self.asset_scan(), self._pv_schedule()))
        self.a_chk_pixel.toggled.connect(lambda *_: self._pv_schedule())
        # light strength: live in the 3D view + quick real render after a short pause
        self.lp_proc = None
        self.lp_show_when_done = False
        self.lp_timer = QTimer(self)
        self.lp_timer.setSingleShot(True)
        self.lp_timer.timeout.connect(self._lp_render)
        self.a_sp_light.valueChanged.connect(self._lp_changed)

    def _pv_show(self, three_d, auto=False):
        self.a_view_stack.setCurrentIndex(0 if three_d else 1)
        self.a_btn_3d.setChecked(three_d)
        self.a_btn_lastimg.setChecked(not three_d)
        self.a_pv_bar.setVisible(three_d)
        if three_d:
            rel = getattr(self, "pv_rel", None)
            self.a_lbl_img.setText(f"3D preview  ·  {self._elide(rel, 40)}" if rel else "3D preview")
        else:
            self.a_lbl_img.setText(getattr(self, "a_last_caption", "") or "Last finished image")
        if three_d and not auto:
            self._pv_schedule(0)

    def _pv_buttons(self):
        ok = self.pv_rel is not None and self.pv_rel in self.pv_meta and not self._busy()
        for b in (self.a_btn_pv_use, self.a_btn_pv_all, self.a_btn_pv_reset, self.a_btn_pv_clear):
            b.setEnabled(ok)

    @staticmethod
    def _pv_cleanup_cache():
        try:
            if not os.path.isdir(PREVIEW_CACHE):
                return
            old = time.time() - 3 * 86400
            for f in os.listdir(PREVIEW_CACHE):
                fp = os.path.join(PREVIEW_CACHE, f)
                if os.path.isfile(fp) and os.path.getmtime(fp) < old:
                    os.remove(fp)
        except Exception:
            pass

    def _pv_kind_arg(self):
        return ["auto", "object", "skin"][self.a_cmb_kind.currentIndex()]

    def _pv_smooth(self):
        return not self.a_chk_pixel.isChecked()

    def _pv_cache_base(self, path):
        st = os.stat(path)
        sig = "|".join([os.path.normcase(os.path.abspath(path)), str(st.st_mtime_ns), str(st.st_size),
                        self._pv_kind_arg(), str(self._pv_smooth()), "v4"])
        return os.path.join(PREVIEW_CACHE, hashlib.sha1(sig.encode("utf-8")).hexdigest()[:20])

    def _pv_schedule(self, delay=250):
        if not hasattr(self, "pv_timer"):
            return
        self.pv_timer.start(delay)

    def _pv_current_angle(self):
        if getattr(self, "pv_rel", None) is None or self.pv_rel not in self.pv_meta or self.a_viewer.root is None:
            return None
        return self.a_viewer.view()

    def _pv_request_current(self):
        if self.a_view_stack.currentIndex() != 0:
            return
        it = self.a_tree.currentItem()
        if it is None:
            self.pv_rel = None
            self.a_viewer.show_message("Select an FBX file in the list to preview it in 3D")
            self._pv_buttons()
            return
        rel = it.data(0, Qt.UserRole)
        folder = self.a_ed_dir.text().strip().strip('"')
        path = os.path.join(folder, rel)
        if not os.path.isfile(path):
            return
        if not self.a_viewer.ensure():
            return
        try:
            base = self._pv_cache_base(path)
        except OSError:
            return
        meta = self._pv_read_meta(base)
        if meta:
            self._pv_display(rel, meta)
            return
        exe = self.blender_exe()
        if not exe or not os.path.isfile(exe):
            self.a_viewer.show_message("Choose blender.exe on the Settings page to see the 3D preview.")
            return
        if not os.path.isfile(ASSET_PREVIEW):
            self.a_viewer.show_message("Missing asset_preview_export.py - please update the app.")
            return
        self.pv_rel = rel
        self.a_viewer.show_message("Loading 3D preview…", busy=True)
        self._pv_buttons()
        if self.pv_proc is not None and self.pv_proc.state() != QProcess.NotRunning:
            self.pv_pending = rel           # start when the current export ends
            return
        self._pv_start_export(rel, path, base)

    @staticmethod
    def _pv_read_meta(base):
        try:
            if not os.path.isfile(base + ".glb"):
                return None
            with open(base + ".json", "r", encoding="utf-8") as f:
                meta = json.load(f)
            if not meta.get("ok") or not meta.get("points"):
                return None
            meta["glb"] = base + ".glb"
            return meta
        except Exception:
            return None

    def _pv_start_export(self, rel, path, base):
        os.makedirs(PREVIEW_CACHE, exist_ok=True)
        for ext in (".glb", ".json"):
            try:
                os.remove(base + ext)
            except OSError:
                pass
        args = ["--background", "--factory-startup", "--python", ASSET_PREVIEW, "--python-exit-code", "1", "--",
                "--fbx", path, "--out", base, "--kind", self._pv_kind_arg()]
        if self._pv_smooth():
            args.append("--smooth-textures")
        self.pv_running_rel = rel
        self.pv_running_base = base
        self.pv_t0 = time.time()
        self.pv_out = ""
        proc = QProcess(self)
        proc.setWorkingDirectory(PREVIEW_CACHE)     # never the app folder (its Python files)
        env = QProcessEnvironment.systemEnvironment()
        for var in ("PYTHONPATH", "PYTHONHOME"):
            env.remove(var)
        proc.setProcessEnvironment(env)
        proc.setProcessChannelMode(QProcess.MergedChannels)
        proc.readyReadStandardOutput.connect(lambda: self._pv_read(proc))
        proc.finished.connect(lambda code, status: self._pv_export_done(proc, code))
        self.pv_proc = proc
        proc.start(self.blender_exe(), args)

    def _pv_read(self, proc):
        try:
            self.pv_out += bytes(proc.readAllStandardOutput()).decode("utf-8", "replace")
            self.pv_out = self.pv_out[-8000:]
        except Exception:
            pass

    def _pv_export_done(self, proc, code):
        if proc is not self.pv_proc:
            return
        rel, base = self.pv_running_rel, self.pv_running_base
        self.pv_proc = None
        meta = self._pv_read_meta(base)
        if meta:
            print(f"3D preview ready in {time.time() - self.pv_t0:.1f}s: {rel}")
        pending, self.pv_pending = self.pv_pending, None
        if pending and pending != rel:
            self._pv_request_current()
            return
        if self.pv_rel != rel:
            return
        if meta:
            self._pv_display(rel, meta)
        else:
            err = ""
            try:
                with open(base + ".json", "r", encoding="utf-8") as f:
                    err = json.load(f).get("error", "")
            except Exception:
                err = self.pv_out
            # full text goes to the Log card, the preview shows only the last line
            self.a_log.appendPlainText(f"\n=== 3D preview failed: {rel} ===\n{err or self.pv_out}")
            lines = [ln.strip() for ln in (err or "").splitlines() if ln.strip()]
            short = self._elide(lines[-1], 160) if lines else ""
            self.a_viewer.show_message("Could not make the 3D preview of this file."
                                       + (f"\n{short}" if short else "") + "\n(details in the Log)")
            self.pv_meta.pop(rel, None)
            self._pv_buttons()

    def _pv_default_angle(self, kind):
        view = "front" if self.a_rb_front.isChecked() else "three_quarter"
        az, el = ASSET_VIEWS.get(kind, ASSET_VIEWS["object"])[view]
        if self.a_sp_elev.value() != self.a_sp_elev.minimum():
            el = float(self.a_sp_elev.value())
        return az, el

    def _pv_file_angle(self, rel):
        """The angle this file will be rendered with."""
        it = self.a_items.get(rel)
        meta = self.pv_meta.get(rel, {})
        az, el = self._pv_default_angle(meta.get("kind", "object"))
        if it is None:
            return az, el, 0.0
        ang = self._asset_angle_of(it)
        if ang:
            return ang
        return norm_angle(az - self._asset_turn_of(it)), el, 0.0

    def _pv_display(self, rel, meta):
        self.pv_meta[rel] = meta
        self.pv_rel = rel
        self.pv_points = [tuple(p) for p in meta["points"]]
        az, el, roll = self._pv_file_angle(rel)
        aspect = self.a_sp_w.value() / float(max(1, self.a_sp_h.value()))
        # new file: jump straight to its framing (no glide from the previous asset)
        self.a_viewer.set(busy=False, dragging=True)
        self.a_viewer.set_view(az, el, roll, zoom=1.0, panX=0.0, panY=0.0,
                               frameAspect=aspect, tanV=asset_tan_v(aspect),
                               lightMult=(self.a_sp_light.value() / 100.0) ** 2.2)
        self._pv_refit()
        self.a_viewer.set(dragging=False)
        if self.a_view_stack.currentIndex() == 0:
            self.a_lbl_img.setText(f"3D preview  ·  {self._elide(rel, 40)}  ·  {meta.get('kind', '')}")
        url = QUrl.fromLocalFile(meta["glb"])
        if self.a_viewer.get("source") != url:
            self.a_viewer.set(source=url)
        self._pv_buttons()

    def _pv_angle_dragged(self):
        # called when a tumble ends: re-fit the render frame for the new angle
        if not self.pv_fit_timer.isActive():
            self.pv_fit_timer.start(0)

    def _pv_refit(self):
        if self.pv_rel is None or self.pv_rel not in self.pv_meta or self.a_viewer.root is None:
            return
        az, el, roll = self.a_viewer.view()
        aspect = self.a_sp_w.value() / float(max(1, self.a_sp_h.value()))
        try:
            t, dist = asset_fit(self.pv_points, az, el, self.a_sp_margin.value(), aspect, roll)
        except Exception as e:
            print("fit error:", e)
            return
        from PySide6.QtGui import QVector3D
        # Blender (x, y, z) Z-up -> glTF / Qt Quick 3D (x, z, -y) Y-up
        self.a_viewer.set(target=QVector3D(t[0], t[2], -t[1]), dist=float(dist),
                          frameAspect=aspect, tanV=asset_tan_v(aspect))

    def _pv_after_pose_change(self, it):
        if it is not None and it.data(0, Qt.UserRole) == self.pv_rel and self.pv_rel in self.pv_meta:
            self._pv_reset()

    def _pv_options_changed(self, *_):
        """Camera angle / height / size / margin changed: refresh the preview."""
        if getattr(self, "pv_rel", None) in getattr(self, "pv_meta", {}):
            self._pv_reset()

    def _pv_reset(self):
        if self.pv_rel is None or self.pv_rel not in self.pv_meta:
            return
        az, el, roll = self._pv_file_angle(self.pv_rel)
        self.a_viewer.set_view(az, el, roll, zoom=1.0, panX=0.0, panY=0.0)
        self._pv_refit()

    def _pv_targets_selected(self):
        sel = [i for i in self.a_tree.selectedItems()]
        cur = self.a_items.get(self.pv_rel)
        if cur is not None and cur not in sel:
            sel = [cur]
        return sel

    def _pv_use_this(self):
        ang = self._pv_current_angle()
        if ang is None:
            return
        for it in self._pv_targets_selected():
            self._asset_set_pose(it, angle=ang)
        save_settings(self._collect_settings())

    def _pv_apply_ticked(self):
        ang = self._pv_current_angle()
        if ang is None:
            return
        ticked = [it for it in self.a_items.values() if it.checkState(0) == Qt.Checked]
        cur = self.a_items.get(self.pv_rel)
        if cur is not None and cur not in ticked:
            ticked.append(cur)
        if len(ticked) > 1:
            r = QMessageBox.question(self, APP_NAME, f"Use the angle {ang[0]:.0f}° / {ang[1]:.0f}° "
                                     f"for {len(ticked)} ticked file(s)?\nTheir own saved angles are replaced.")
            if r != QMessageBox.Yes:
                return
        for it in ticked:
            self._asset_set_pose(it, angle=ang)
        save_settings(self._collect_settings())
        self.a_status.setText(f"Angle {ang[0]:.0f}° / {ang[1]:.0f}° saved for {len(ticked)} file(s).")

    def _pv_clear(self):
        for it in self._pv_targets_selected():
            self._asset_set_pose(it)
        save_settings(self._collect_settings())
        self._pv_reset()

    def asset_scan(self, *_):
        if hasattr(self, "_asset_key_dir"):
            self._asset_remember_unchecked()
        folder = self.a_ed_dir.text().strip().strip('"')
        self.a_tree.clear()
        self.a_items = {}
        self.a_paths = {}
        self._asset_key_dir = self._asset_key()
        if not folder or not os.path.isdir(folder):
            self.a_lbl_count.setText("Folder not found." if folder else "No folder selected.")
            return
        files = []
        if self.a_chk_sub.isChecked():
            for rootd, dirs, fs in os.walk(folder):
                dirs[:] = [d for d in dirs if d.lower() != "render"]
                for f in fs:
                    if f.lower().endswith(".fbx"):
                        files.append(os.path.join(rootd, f))
        else:
            files = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".fbx")]
        files.sort(key=lambda p: os.path.relpath(p, folder).lower())

        unchecked = set(self.settings.get("asset_unchecked", {}).get(self._asset_key_dir, []))
        checked = set(self.settings.get("asset_checked", {}).get(self._asset_key_dir, []))
        rels = [os.path.relpath(p, folder) for p in files]
        idle_rule = self._asset_idle_rule(rels)
        self.a_idle_rule = idle_rule
        # image names: *-Loop-Idle files get the plain name first (Boy-Loop-Idle -> Boy.png,
        # Boy-Loop-Walk -> Boy_2.png), whatever their place in the list
        out_names, used = {}, {}
        for rel in sorted(rels, key=lambda r: (not self._is_loop_idle(r), r.lower())):
            name = self.asset_output_name(os.path.splitext(os.path.basename(rel))[0])
            n = used.get(name.lower(), 0) + 1
            used[name.lower()] = n
            out_names[rel] = (name, n, name if n == 1 else f"{name}_{n}")
        turns = dict(self.settings.get("asset_turn", {}).get(self._asset_key_dir, {}))
        angles = dict(self.settings.get("asset_angle", {}).get(self._asset_key_dir, {}))
        if hasattr(self, "pv_meta"):
            self.pv_meta = {}
            self.pv_rel = None
        self.a_tree.blockSignals(True)
        for p in files:
            rel = os.path.relpath(p, folder)
            name, n, out_name = out_names[rel]
            it = QTreeWidgetItem([rel, out_name + ".png", "", ""])
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            default = self._is_loop_idle(rel) if idle_rule else True
            ticked = (default and rel not in unchecked) or (not default and rel in checked)
            it.setCheckState(0, Qt.Checked if ticked else Qt.Unchecked)
            it.setData(0, Qt.UserRole + 1, default)
            it.setData(0, Qt.UserRole, rel)
            it.setData(1, Qt.UserRole, out_name)
            it.setToolTip(0, p)
            if n > 1:
                it.setToolTip(1, f"Another file also becomes {name}.png - this one is saved as {out_name}.png")
                it.setForeground(1, QBrush(C_RENDERING))
            self.a_tree.addTopLevelItem(it)
            self.a_items[rel] = it
            ang = angles.get(rel)
            ang = tuple(ang) if isinstance(ang, (list, tuple)) and len(ang) in (2, 3) else None
            self._asset_set_pose(it, turn=turns.get(rel, 0), angle=ang, save=False)
            self.a_tree.blockSignals(True)
        self.a_tree.blockSignals(False)
        self._asset_count()
        folder_name = os.path.basename(os.path.normpath(folder)) or folder
        self.a_st_total.set(len(files), f"in {folder_name}")
        self._pv_schedule()

    def asset_check_all(self, state):
        self.a_tree.blockSignals(True)
        for it in self.a_items.values():
            it.setCheckState(0, Qt.Checked if state else Qt.Unchecked)
        self.a_tree.blockSignals(False)
        self._asset_count()

    def _asset_count(self):
        n = len(self.a_items)
        c = sum(1 for it in self.a_items.values() if it.checkState(0) == Qt.Checked)
        for it in self.a_items.values():
            on = it.checkState(0) == Qt.Checked
            it.setForeground(0, QBrush(C_ON if on else C_DIM))
        txt = f"{n} FBX file(s) found  ·  {c} ticked" if n else "No FBX files in this folder."
        if n and getattr(self, "a_idle_rule", False):
            idle = [it for it in self.a_items.values() if self._is_loop_idle(it.data(0, Qt.UserRole))]
            idle_on = sum(1 for it in idle if it.checkState(0) == Qt.Checked)
            txt += f"  ·  skin folder: {idle_on}/{len(idle)} -Loop-Idle ticked, other files unticked by default"
        self.a_lbl_count.setText(txt)
        self.a_st_selected.set(c, f"{n - c} skipped" if n else "Ticked files")

    def _asset_set_status(self, key, text, color):
        it = self.a_items.get(key)
        if not it:
            return
        self.a_tree.blockSignals(True)
        it.setText(3, text)
        it.setForeground(3, QBrush(color))
        self.a_tree.blockSignals(False)
        self.a_tree.scrollToItem(it)

    def _asset_load(self, s):
        self.a_ed_dir.setText(s.get("asset_dir", ""))
        self.a_ed_out.setText(s.get("asset_out", ""))
        self.a_chk_sub.blockSignals(True)
        self.a_chk_sub.setChecked(s.get("asset_subfolders", False))
        self.a_chk_sub.blockSignals(False)
        (self.a_rb_front if s.get("asset_view") == "front" else self.a_rb_34).setChecked(True)
        self.a_sp_elev.setValue(int(s.get("asset_camera_height", -46)))
        self.a_cmb_kind.setCurrentIndex({"object": 1, "skin": 2}.get(s.get("asset_kind"), 0))
        self.a_sp_margin.setValue(int(s.get("asset_margin", 6)))
        self.a_sp_w.setValue(int(s.get("asset_w", 2048)))
        self.a_sp_h.setValue(int(s.get("asset_h", 2048)))
        self.a_cmb_engine.setCurrentIndex(1 if s.get("asset_engine") == "eevee" else 0)
        self.a_sp_samples.setValue(int(s.get("asset_samples", 64)))
        self.a_sp_light.setValue(int(s.get("asset_light", 100)))
        self.a_chk_transparent.setChecked(s.get("asset_transparent", True))
        self.a_chk_pixel.setChecked(s.get("asset_pixel", True))
        self.asset_scan()

    def _asset_collect(self, s):
        if self.a_items:
            self._asset_remember_unchecked()
        s["asset_dir"] = self.a_ed_dir.text().strip().strip('"')
        s["asset_out"] = self.a_ed_out.text().strip().strip('"')
        s["asset_subfolders"] = self.a_chk_sub.isChecked()
        s["asset_view"] = "front" if self.a_rb_front.isChecked() else "three_quarter"
        s["asset_camera_height"] = self.a_sp_elev.value()
        s["asset_kind"] = ["auto", "object", "skin"][self.a_cmb_kind.currentIndex()]
        s["asset_margin"] = self.a_sp_margin.value()
        s["asset_w"] = self.a_sp_w.value()
        s["asset_h"] = self.a_sp_h.value()
        s["asset_engine"] = "eevee" if self.a_cmb_engine.currentIndex() == 1 else "cycles"
        s["asset_samples"] = self.a_sp_samples.value()
        s["asset_light"] = self.a_sp_light.value()
        s["asset_transparent"] = self.a_chk_transparent.isChecked()
        s["asset_pixel"] = self.a_chk_pixel.isChecked()

    # ---- run
    def asset_start(self, test=False):
        if self._busy():
            return
        exe = self.blender_exe()
        if not exe or not os.path.isfile(exe):
            QMessageBox.warning(self, APP_NAME, "No valid blender.exe selected.\nPlease choose one on the Settings page.")
            self.show_page("settings")
            return
        if not os.path.isfile(ASSET_CORE):
            QMessageBox.critical(self, APP_NAME, f"Missing {ASSET_CORE}. Please update the app (Info > Update).")
            return
        folder = self.a_ed_dir.text().strip().strip('"')
        if not folder or not os.path.isdir(folder):
            QMessageBox.warning(self, APP_NAME, "Please select a folder with FBX files.")
            return
        out = self.a_ed_out.text().strip().strip('"')
        if not out:
            out = os.path.join(folder, "Render")
            self.a_ed_out.setText(out)
        jobs = []
        if test:
            it = self.a_tree.currentItem()
            if it is None:
                it = next((i for i in self.a_items.values() if i.checkState(0) == Qt.Checked), None)
            if it is None:
                QMessageBox.information(self, APP_NAME, "There is no FBX file to test. Choose a folder first.")
                return
            rel = it.data(0, Qt.UserRole)
            jobs.append(dict({"key": rel, "path": os.path.join(folder, rel), "name": it.data(1, Qt.UserRole),
                         "turn": self._asset_turn_of(it)}, **self._asset_angle_job(it)))
            out = os.path.join(out, "_Test")
        else:
            for rel, it in self.a_items.items():
                if it.checkState(0) == Qt.Checked:
                    jobs.append(dict({"key": rel, "path": os.path.join(folder, rel), "name": it.data(1, Qt.UserRole),
                                 "turn": self._asset_turn_of(it)}, **self._asset_angle_job(it)))
        self.a_is_test = test
        self.a_out_dir = out
        if not jobs:
            QMessageBox.information(self, APP_NAME, "No FBX file is ticked.")
            return
        os.makedirs(out, exist_ok=True)
        save_settings(self._collect_settings())

        fd, self.a_jobs_path = tempfile.mkstemp(prefix="rb_assets_", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(jobs, f, ensure_ascii=False)

        self.a_tree.blockSignals(True)
        for it in self.a_items.values():
            it.setText(3, "")
        self.a_tree.blockSignals(False)
        self.a_total = len(jobs)
        self.a_done = 0
        self.a_errors = 0
        self.a_secs = []
        self.a_finish = None
        self.a_start_time = time.time()
        self.item_start = 0
        self._asset_progress()
        self.a_st_time.set("00:00", "ETA --:--")
        self.a_bar.setRange(0, 100)
        self.a_bar.setValue(0)
        self.a_lbl_sample.setText("")
        self.a_lbl_info.setText("The first file can take a while (Blender start-up / shader compile).")
        self.a_lbl_now.setText("Starting Blender...")
        self.a_lbl_time.setText("")

        args = self._asset_render_args(self.a_jobs_path, out)
        if test:
            self.a_log.appendPlainText(f"\n=== TEST RENDER: {jobs[0]['key']} -> {out} ===")
            self.a_status.setText(f"Test render: {jobs[0]['key']}  (saved in the _Test folder)")
        else:
            self.a_log.appendPlainText(f"\n=== ASSET RENDER: {len(jobs)} FBX file(s) -> {out} ===")
        self._start_process(exe, args, "asset")

    def _asset_render_args(self, jobs_path, out, width=None, height=None, samples=None):
        args = ["--background", "--python", ASSET_CORE, "--python-exit-code", "1", "--",
                "--jobs", jobs_path, "--output", out,
                "--view", "front" if self.a_rb_front.isChecked() else "three_quarter",
                "--kind", ["auto", "object", "skin"][self.a_cmb_kind.currentIndex()],
                "--margin", str(self.a_sp_margin.value()),
                "--width", str(width or self.a_sp_w.value()), "--height", str(height or self.a_sp_h.value()),
                "--engine", "eevee" if self.a_cmb_engine.currentIndex() == 1 else "cycles",
                "--samples", str(samples or self.a_sp_samples.value()),
                "--light", f"{self.a_sp_light.value() / 100.0:.2f}"]
        if self.a_sp_elev.value() != self.a_sp_elev.minimum():
            args += ["--elevation", str(self.a_sp_elev.value())]
        if not self.a_chk_transparent.isChecked():
            args.append("--opaque")
        if not self.a_chk_pixel.isChecked():
            args.append("--smooth-textures")
        if self.chk_gpu.isChecked():
            args.append("--gpu")
        return args

    # ================================================================== light preview
    # Changing "Light strength" re-renders the selected file small and fast (same scene set-up as the
    # real render), so the brightness can be judged on the final look. The 3D view's lights follow at once.
    def _lp_changed(self, *_):
        if hasattr(self, "a_viewer"):
            self.a_viewer.set(lightMult=(self.a_sp_light.value() / 100.0) ** 2.2)
        # only for changes made by the user (not while settings load at start-up)
        if hasattr(self, "lp_timer") and self.a_sp_light.isVisible():
            self.lp_show_when_done = False      # auto: render in the background, stay on the 3D view
            self.lp_timer.start(900)

    def _lp_target(self):
        it = self.a_tree.currentItem()
        if it is None:
            ticked = [i for i in self.a_items.values() if i.checkState(0) == Qt.Checked]
            it = ticked[0] if ticked else None
        return it

    def _lp_render(self, show=None):
        if self._busy():
            return
        if show is not None:
            self.lp_show_when_done = show
        it = self._lp_target()
        exe = self.blender_exe()
        if it is None or not exe or not os.path.isfile(exe):
            self.a_lbl_img.setText("Select a file to see the light preview")
            return
        folder = self.a_ed_dir.text().strip().strip('"')
        rel = it.data(0, Qt.UserRole)
        path = os.path.join(folder, rel)
        if not os.path.isfile(path):
            return
        if self.lp_proc is not None and self.lp_proc.state() != QProcess.NotRunning:
            try:
                self.lp_proc.finished.disconnect()
            except Exception:
                pass
            self.lp_proc.kill()
            self.lp_proc.waitForFinished(2000)
        out = os.path.join(PREVIEW_CACHE, "light")
        os.makedirs(out, exist_ok=True)
        name = "light_preview"
        try:
            os.remove(os.path.join(out, name + ".png"))
        except OSError:
            pass
        job = dict({"key": rel, "path": path, "name": name, "turn": self._asset_turn_of(it)},
                   **self._asset_angle_job(it))
        jobs_path = os.path.join(out, "jobs.json")
        with open(jobs_path, "w", encoding="utf-8") as f:
            json.dump([job], f, ensure_ascii=False)
        w, h = self.a_sp_w.value(), self.a_sp_h.value()
        k = min(1.0, 480.0 / max(w, h))
        samples = min(self.a_sp_samples.value(), 24)
        args = self._asset_render_args(jobs_path, out, max(16, int(w * k)), max(16, int(h * k)), samples)
        self.lp_light = self.a_sp_light.value()
        self.lp_rel = rel
        self.lp_t0 = time.time()
        # never jump away from the view the user is looking at while the render runs
        self.a_lbl_img.setText(f"Rendering light preview ({self.lp_light} %)  ·  {self._elide(rel, 30)}…")
        proc = QProcess(self)
        proc.setProcessChannelMode(QProcess.MergedChannels)
        proc.finished.connect(lambda code, st: self._lp_done(proc, os.path.join(out, name + ".png")))
        self.lp_proc = proc
        proc.start(exe, args)

    def _lp_done(self, proc, png):
        if proc is not self.lp_proc:
            return
        self.lp_proc = None
        if not os.path.isfile(png):
            tail = bytes(proc.readAll()).decode("utf-8", "replace").strip().splitlines()[-3:]
            self.a_log.appendPlainText("\n=== Light preview failed ===\n" + "\n".join(tail))
            self.a_lbl_img.setText("Light preview failed (details in the Log)")
            return
        pm = QPixmap(png)
        if pm.isNull():
            return
        self.a_img.set_image(pm)
        self.a_img.setToolTip(png)
        self.a_last_image = png
        self.a_last_caption = (f"Light preview {self.lp_light} %  ·  {self._elide(self.lp_rel, 26)}  ·  "
                               f"{time.time() - self.lp_t0:.1f}s  ·  small & fast, final render is sharper")
        if getattr(self, "lp_show_when_done", False):
            self._pv_show(False, auto=True)          # the Preview button was pressed: show the image
            self.a_lbl_img.setText(self.a_last_caption)
        elif self.a_view_stack.currentIndex() == 1:
            self.a_lbl_img.setText(self.a_last_caption)
        else:
            self.a_lbl_img.setText(f"3D preview  ·  light {self.lp_light} %  ·  "
                                   f"quick render ready → Last image")

    def _asset_line(self, line):
        if line.startswith("@@SCS "):
            try:
                d = json.loads(line[6:])
            except Exception:
                return
            ev = d.get("ev")
            if ev == "item":
                self.item_start = time.time()
                self.a_lbl_now.setText(f"{d['label']}.png")
                res = d.get("res") or ["?", "?"]
                self.a_lbl_info.setText(f"File {d['i']} of {d['total']}   ·   {res[0]}×{res[1]}\n{d.get('collection')}")
                self.a_bar.setRange(0, 100)
                self.a_bar.setValue(0)
                self.a_lbl_sample.setText("Importing...")
                self.a_status.setText(f"Rendering {d['i']}/{d['total']}: {d.get('collection')}")
                self._asset_set_status(d["key"], "Rendering...", C_RENDERING)
            elif ev in ("done", "error"):
                self.a_done += 1
                if ev == "done":
                    self.a_bar.setValue(self.a_bar.maximum())
                    self.a_lbl_sample.setText("Saved")
                    self.a_secs.append(d.get("sec", 0))
                    self.a_paths[d["key"]] = d.get("path")
                    self._asset_set_status(d["key"], f"Done  {d.get('sec', 0)}s", C_DONE)
                    self._asset_show(d.get("path"))
                else:
                    self.a_errors += 1
                    self._asset_set_status(d["key"], "ERROR", C_ERROR)
                    self.a_log.appendPlainText(f"!!! ERROR {d.get('key')}: {d.get('msg')}")
                self._asset_progress()
            elif ev == "finish":
                self.a_finish = d
            return
        m = self.RE_SAMPLE.search(line)
        if m:
            cur, tot = int(m.group(1)), int(m.group(2))
            self.a_bar.setRange(0, max(1, tot))
            self.a_bar.setValue(cur)
            self.a_lbl_sample.setText(f"Sample {cur}/{tot}")
            if not self.a_chk_verbose.isChecked():
                return
        elif line.startswith("Fra:") and not self.a_chk_verbose.isChecked():
            return
        if line.strip():
            self.a_log.appendPlainText(line)

    def _asset_progress(self):
        t = self.a_total
        pct = int(100 * self.a_done / t) if t else 0
        self.a_st_done.set(f"{self.a_done} / {t}",
                           f"{pct}% complete  ·  " + (f"{self.a_errors} error(s)" if self.a_errors else "no errors"))

    def _asset_show(self, path):
        if not path or not os.path.isfile(path):
            return
        pm = QPixmap(path)
        if pm.isNull():
            return
        self.a_last_image = path
        self.a_img.set_image(pm)
        self.a_img.setToolTip(path)
        self.a_last_caption = self._elide(os.path.basename(path), 30) + f"  ·  {pm.width()}×{pm.height()}"
        self.a_lbl_img.setText(self.a_last_caption)

    def _asset_remove_test_folder(self):
        """After a real render, the _Test folder (made by 'Test 1 file') is no longer needed."""
        test_dir = os.path.join(getattr(self, "a_out_dir", "") or "", "_Test")
        if os.path.basename(os.path.normpath(test_dir)) == "_Test" and os.path.isdir(test_dir):
            try:
                shutil.rmtree(test_dir)
                self.a_log.appendPlainText(f"Removed test folder: {test_dir}")
            except Exception as e:
                self.a_log.appendPlainText(f"!!! Could not remove the test folder {test_dir}: {e}")

    def _asset_tick(self):
        el = time.time() - self.a_start_time
        txt = ""
        if self.item_start:
            txt = f"This file {human_time(time.time() - self.item_start)}"
        if self.a_secs:
            avg = sum(self.a_secs) / len(self.a_secs)
            eta = human_time(avg * (self.a_total - self.a_done))
            txt += f"  ·  avg {avg:.1f}s"
            self.a_st_time.set(human_time(el), f"ETA {eta}")
        else:
            self.a_st_time.set(human_time(el), "ETA --:--")
        self.a_lbl_time.setText(txt)

    def _asset_finished(self, code):
        el = human_time(time.time() - self.a_start_time)
        if self.stop_requested:
            msg = f"Stopped after {el}. {self.a_done}/{self.a_total} file(s) done."
            self.a_lbl_now.setText("Stopped")
            for it in self.a_items.values():
                if it.text(3) == "Rendering...":
                    it.setText(3, "Stopped")
                    it.setForeground(3, QBrush(C_ERROR))
        elif self.a_finish:
            ok, fail = self.a_finish.get("ok", 0), self.a_finish.get("fail", 0)
            msg = f"Finished: {ok} OK, {fail} failed, total {el}."
            if not getattr(self, "a_is_test", False):
                self._asset_remove_test_folder()
            self.a_lbl_now.setText("All done ✓" if not fail else "Finished with errors")
            QApplication.alert(self)
        else:
            msg = f"Blender exited (code {code}) before finishing - see the log."
            self.a_lbl_now.setText("Blender exited")
        self.a_status.setText(msg)
        self.a_lbl_info.setText(msg)
        self.a_lbl_time.setText("")
        self.a_lbl_sample.setText("")
        self.a_st_time.set(el, "Finished")
        self.a_log.appendPlainText("\n=== " + msg + " ===")
        if self.a_jobs_path and os.path.isfile(self.a_jobs_path):
            try:
                os.remove(self.a_jobs_path)
            except Exception:
                pass
        self.a_jobs_path = None

    # ------------------------------------------------------------------ page switching
    PAGES = {"icon": 0, "asset": 1, "settings": 2, "info": 3}

    def show_page(self, key):
        if self.stack.currentIndex() == self.PAGES["settings"] and key != "settings":
            save_settings(self._collect_settings())
        self.stack.setCurrentIndex(self.PAGES[key])
        self.nav_buttons[key].setChecked(True)
        self._refresh_nav_icons()

    def _refresh_nav_icons(self):
        for b in self.nav_buttons.values():
            b.setIcon(make_icon(b.property("icon_name"), PURPLE if b.isChecked() else SUB))

    def open_settings(self):
        self.show_page("settings")

    def open_info(self):
        self.show_page("info")

    # ------------------------------------------------------------------ sizes
    def res_for(self, prefix):
        if prefix == "Scs":
            return self.sp_scs_w.value(), self.sp_scs_h.value()
        if prefix == "Icon":
            return self.sp_icon_w.value(), self.sp_icon_h.value()
        return None

    def reset_sizes(self):
        self.sp_scs_w.setValue(DEFAULT_RES["Scs"][0])
        self.sp_scs_h.setValue(DEFAULT_RES["Scs"][1])
        self.sp_icon_w.setValue(DEFAULT_RES["Icon"][0])
        self.sp_icon_h.setValue(DEFAULT_RES["Icon"][1])
        self.sp_percent.setValue(100)
        self.sp_frame.setValue(2)

    def _on_size_changed(self, *_):
        if not hasattr(self, "sp_percent") or not hasattr(self, "sp_icon_h") or not hasattr(self, "sp_frame"):
            return
        p = self.sp_percent.value() / 100.0
        sw, sh = self.res_for("Scs")
        iw, ih = self.res_for("Icon")
        self.lbl_size_preview.setText(f"Output: Scs {int(sw * p)}×{int(sh * p)}, Icon {int(iw * p)}×{int(ih * p)}")
        self._refresh_tree_res()

    def _refresh_tree_res(self):
        if not hasattr(self, "tree"):
            return
        self.tree.blockSignals(True)
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            d = top.data(0, Qt.UserRole) or {}
            res = self.res_for(d.get("prefix"))
            if res and "number" in d:
                frame = self.sp_frame.value() + d["number"] - 1
                top.setText(1, f"{res[0]}×{res[1]}  ·  F{frame}")
        self.tree.blockSignals(False)

    def _res_args(self):
        sw, sh = self.res_for("Scs")
        iw, ih = self.res_for("Icon")
        return ["--scs-res", f"{sw}x{sh}", "--icon-res", f"{iw}x{ih}"]

    # ------------------------------------------------------------------ settings io
    def _load_into_ui(self):
        s = self.settings
        self.ed_blend.setText(s.get("blend_file", ""))
        self.ed_out.setText(s.get("output_dir", ""))
        self.chk_gpu.setChecked(s.get("gpu", True))
        self.sp_frame.setValue(int(s.get("start_frame", 2)))
        self.sp_percent.setValue(int(s.get("percent", 100)))
        sr = s.get("scs_res") or DEFAULT_RES["Scs"]
        ir = s.get("icon_res") or DEFAULT_RES["Icon"]
        self.sp_scs_w.setValue(int(sr[0]))
        self.sp_scs_h.setValue(int(sr[1]))
        self.sp_icon_w.setValue(int(ir[0]))
        self.sp_icon_h.setValue(int(ir[1]))
        self.chk_auto_update.setChecked(s.get("auto_check_update", True))
        (self.rb_checked if s.get("mode") == "checked" else self.rb_all).setChecked(True)
        if s.get("blender_exe") and os.path.isfile(s["blender_exe"]):
            self._add_blender_item(s["blender_exe"], s["blender_exe"], select=True)
        self._on_size_changed()
        self._asset_load(s)

    def _collect_settings(self):
        s = self.settings
        s["blender_exe"] = self.blender_exe()
        s["blend_file"] = self.ed_blend.text().strip().strip('"')
        s["output_dir"] = self.ed_out.text().strip().strip('"')
        s["gpu"] = self.chk_gpu.isChecked()
        s["start_frame"] = self.sp_frame.value()
        s["percent"] = self.sp_percent.value()
        s["scs_res"] = list(self.res_for("Scs"))
        s["icon_res"] = list(self.res_for("Icon"))
        s["auto_check_update"] = self.chk_auto_update.isChecked()
        s["mode"] = "checked" if self.rb_checked.isChecked() else "all"
        self._asset_collect(s)
        return s

    def closeEvent(self, e):
        if self._busy():
            r = QMessageBox.question(self, APP_NAME, "Blender is still running. Stop it and quit?")
            if r != QMessageBox.Yes:
                e.ignore()
                return
            self.stop_now()
        self._remember_unchecked()
        save_settings(self._collect_settings())
        super().closeEvent(e)

    # ------------------------------------------------------------------ log
    def write_log(self, text):
        (self.a_log if self.proc_mode == "asset" else self.log).appendPlainText(text)

    def save_log(self, log=None):
        log = log or self.log
        path, _ = QFileDialog.getSaveFileName(
            self, "Save log", os.path.join(self.ed_out.text() or os.path.expanduser("~"),
                                           f"render_log_{time.strftime('%Y%m%d_%H%M%S')}.txt"), "Text (*.txt)")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(log.toPlainText())

    # ------------------------------------------------------------------ blender exe
    def blender_exe(self):
        return self.cmb_blender.currentData() or ""

    def _add_blender_item(self, path, label, select=False):
        for i in range(self.cmb_blender.count()):
            if os.path.normcase(self.cmb_blender.itemData(i) or "") == os.path.normcase(path):
                if label and label != path:
                    self.cmb_blender.setItemText(i, label)
                if select:
                    self.cmb_blender.setCurrentIndex(i)
                return
        self.cmb_blender.addItem(label or path, path)
        if select:
            self.cmb_blender.setCurrentIndex(self.cmb_blender.count() - 1)

    def find_blenders(self):
        self.btn_find.setEnabled(False)
        self.btn_find.setText("Detecting...")
        self.write_log("Detecting Blender installs...")
        th = FindBlenderThread()
        th.found.connect(self._on_blenders_found)
        th.finished.connect(lambda: self.threads.remove(th) if th in self.threads else None)
        self.threads.append(th)
        th.start()

    def _on_blenders_found(self, items):
        self.btn_find.setEnabled(True)
        self.btn_find.setText("Detect again")
        keep = self.blender_exe() or self.settings.get("blender_exe", "")
        for b in items:
            self._add_blender_item(b["path"], b["label"])
        if items:
            self.write_log(f"Found {len(items)} Blender install(s):")
            for b in items:
                self.write_log("   " + b["label"])
        else:
            self.write_log("!!! No blender.exe found automatically - pick it in Settings > Browse...")
        if keep and os.path.isfile(keep):
            self._add_blender_item(keep, "", select=True)
        elif items:
            self._add_blender_item(items[0]["path"], items[0]["label"], select=True)

    def browse_blender(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select blender.exe", "",
                                              "blender.exe (blender.exe);;Programs (*.exe)")
        if path:
            path = os.path.abspath(path)
            v = blender_finder.get_blender_version(path)
            label = (f"Blender {'.'.join(map(str, v))}  -  " if v else "") + path
            self._add_blender_item(path, label, select=True)

    # ------------------------------------------------------------------ paths
    def browse_blend(self):
        start = os.path.dirname(self.ed_blend.text()) if self.ed_blend.text() else ""
        path, _ = QFileDialog.getOpenFileName(self, "Select .blend file", start, "Blender (*.blend)")
        if path:
            self.set_blend(path)

    def set_blend(self, path):
        self._remember_unchecked()
        self.ed_blend.setText(os.path.abspath(path))
        if not self.ed_out.text().strip():
            self.ed_out.setText(os.path.join(os.path.dirname(path), "Render"))
        self.start_scan()

    def browse_out(self):
        d = QFileDialog.getExistingDirectory(self, "Select output folder", self.ed_out.text())
        if d:
            self.ed_out.setText(os.path.abspath(d))

    def open_out(self):
        d = self.ed_out.text().strip()
        if d and os.path.isdir(d):
            QDesktopServices.openUrl(QUrl.fromLocalFile(d))
        else:
            QMessageBox.information(self, APP_NAME, "The output folder does not exist yet.")

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            p = u.toLocalFile()
            if self.stack.currentIndex() == self.PAGES["asset"]:
                if p.lower().endswith(".fbx"):
                    p = os.path.dirname(p)
                if os.path.isdir(p):
                    self.a_ed_dir.setText(os.path.abspath(p))
                    if not self.a_ed_out.text().strip():
                        self.a_ed_out.setText(os.path.join(os.path.abspath(p), "Render"))
                    self.asset_scan()
                    return
            if p.lower().endswith(".blend"):
                self.set_blend(p)
                return
            if os.path.isdir(p):
                self.ed_out.setText(p)
                return
            if os.path.basename(p).lower() == "blender.exe":
                self._add_blender_item(p, p, select=True)
                return

    # ------------------------------------------------------------------ validation
    def _check_inputs(self, need_out=True):
        exe = self.blender_exe()
        blend = self.ed_blend.text().strip().strip('"')
        out = self.ed_out.text().strip().strip('"')
        if not exe or not os.path.isfile(exe):
            QMessageBox.warning(self, APP_NAME, "No valid blender.exe selected.\nPlease choose one on the Settings page.")
            self.open_settings()
            return None
        if not blend or not os.path.isfile(blend):
            QMessageBox.warning(self, APP_NAME, "Please select a .blend file (the file was not found).")
            return None
        if need_out and not out:
            QMessageBox.warning(self, APP_NAME, "Please select an output folder.")
            return None
        if not os.path.isfile(CORE_SCRIPT):
            QMessageBox.critical(self, APP_NAME, f"Missing {CORE_SCRIPT}. Please update the app (Info > Update).")
            return None
        return exe, blend, out

    def _busy(self):
        return self.proc is not None and self.proc.state() != QProcess.NotRunning

    def _set_running(self, running):
        self.a_btn_start.setEnabled(not running)
        self.a_btn_test.setEnabled(not running)
        self.a_btn_stop.setEnabled(running)
        if hasattr(self, "a_pv_bar"):
            if running and self.proc_mode == "asset":
                self._pv_show(False, auto=True)
            self._pv_buttons()
        self.btn_render.setEnabled(not running)
        self.btn_scan.setEnabled(not running)
        self.btn_update.setEnabled(not running)
        self.btn_stop.setEnabled(running)

    # ------------------------------------------------------------------ process
    def _start_process(self, exe, args, mode):
        self.proc = QProcess(self)
        self.proc_mode = mode
        self.proc_buffer = ""
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONIOENCODING", "utf-8")
        env.insert("PYTHONUNBUFFERED", "1")
        self.proc.setProcessEnvironment(env)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self._on_output)
        self.proc.finished.connect(self._on_finished)
        self.proc.errorOccurred.connect(self._on_proc_error)
        self.write_log("> " + " ".join(f'"{a}"' if " " in a else a for a in [exe] + args))
        self.stop_requested = False
        self._set_running(True)
        self.proc.start(exe, args)

    def _on_proc_error(self, err):
        if err == QProcess.FailedToStart:
            self.write_log("!!! Could not start Blender (wrong path or blocked).")
            self._set_running(False)

    def _on_output(self):
        data = bytes(self.proc.readAllStandardOutput()).decode("utf-8", errors="replace")
        self.proc_buffer += data.replace("\r\n", "\n").replace("\r", "\n")
        while "\n" in self.proc_buffer:
            line, self.proc_buffer = self.proc_buffer.split("\n", 1)
            self._handle_line(line)

    def _handle_line(self, line):
        if self.proc_mode == "asset":
            self._asset_line(line)
            return
        if line.startswith("@@SCS "):
            try:
                self._handle_marker(json.loads(line[6:]))
            except Exception:
                pass
            return
        m = self.RE_SAMPLE.search(line)
        if m:
            cur, tot = int(m.group(1)), int(m.group(2))
            self.pb_item.setRange(0, max(1, tot))
            self.pb_item.setValue(cur)
            self.lbl_sample.setText(f"Sample {cur}/{tot}")
            r = self.RE_REMAIN.search(line)
            self.item_remaining = r.group(1) if r else ""
            if not self.chk_verbose.isChecked():
                return
        elif line.startswith("Fra:") and not self.chk_verbose.isChecked():
            return
        if line.strip():
            self.write_log(line)

    def _handle_marker(self, d):
        ev = d.get("ev")
        if ev == "total":
            self.total = d["total"]
            self._update_progress()
        elif ev == "item":
            self.item_start = time.time()
            self.item_remaining = ""
            self.pb_item.setRange(0, 100)
            self.pb_item.setValue(0)
            self.lbl_sample.setText("Preparing...")
            self.lbl_now.setText(f"{d['collection']}  ›  {d['label']}")
            res = d.get("res") or ["?", "?"]
            self.lbl_now_info.setText(f"Image {d['i']} of {d['total']}   ·   {res[0]}×{res[1]}   ·   "
                                      f"Frame {d.get('frame')}\n{os.path.basename(d.get('path', ''))}")
            self.lbl_status.setText(f"Rendering {d['i']}/{d['total']}: {d['collection']} › {d['label']}")
            self._mark_item(d["key"], "Rendering...", C_RENDERING, scroll=True)
        elif ev == "done":
            self.done_count += 1
            self.done_secs.append(d.get("sec", 0))
            self.pb_item.setValue(self.pb_item.maximum())
            self.lbl_sample.setText("Saved")
            self._mark_item(d["key"], f"Done  {d.get('sec', 0)}s", C_DONE)
            self.last_paths[d["key"]] = d.get("path")
            self.show_image(d.get("path"))
            self._update_progress()
        elif ev == "error":
            self.done_count += 1
            self.error_count += 1
            self._mark_item(d["key"], "ERROR", C_ERROR)
            self.write_log(f"!!! ERROR {d.get('key')}: {d.get('msg')}")
            self._update_progress()
        elif ev == "finish":
            self.finish_info = d

    def _update_progress(self):
        t = max(self.total, 0)
        pct = int(100 * self.done_count / t) if t else 0
        self.st_done.set(f"{self.done_count} / {t}",
                         f"{pct}% complete  ·  " + (f"{self.error_count} error(s)" if self.error_count else "no errors"))

    def _mark_item(self, key, text, color, scroll=False):
        it = self.key_to_item.get(key)
        if not it:
            return
        self.tree.blockSignals(True)
        it.setText(2, text)
        it.setForeground(2, QBrush(color))
        self.tree.blockSignals(False)
        if scroll:
            self.tree.scrollToItem(it)

    def _on_tick(self):
        if self._busy() and self.proc_mode == "asset":
            self._asset_tick()
            return
        if not self._busy() or self.proc_mode != "render":
            return
        el = time.time() - self.render_start
        it = time.time() - self.item_start if self.item_start else 0
        txt = f"This image {human_time(it)}"
        if self.item_remaining:
            txt += f" (~{self.item_remaining} left)"
        eta = "--:--"
        if self.done_secs and self.total:
            avg = sum(self.done_secs) / len(self.done_secs)
            eta = human_time(avg * (self.total - self.done_count))
            txt += f"  ·  avg {avg:.1f}s"
        self.lbl_time.setText(txt)
        self.st_time.set(human_time(el), f"ETA {eta}")

    def _on_finished(self, code, status):
        if self.proc_buffer.strip():
            self._handle_line(self.proc_buffer)
            self.proc_buffer = ""
        mode = self.proc_mode
        self.proc_mode = None
        self._set_running(False)

        if mode == "asset":
            self._asset_finished(code)
        elif mode == "scan":
            self._on_scan_finished(code)
        elif mode == "render":
            el = human_time(time.time() - self.render_start)
            self.st_time.set(el, "Finished")
            if self.stop_requested:
                self.lbl_now.setText("Stopped")
                self.lbl_now_info.setText(f"Stopped by user after {el}.")
                self.lbl_status.setText(f"Stopped after {el}. {self.done_count}/{self.total} images done.")
                self.write_log(f"\n=== STOPPED by user | {self.done_count}/{self.total} images | {el} ===")
                for key, it in self.key_to_item.items():
                    if it.text(2) == "Rendering...":
                        self._mark_item(key, "Stopped", C_ERROR)
            else:
                fi = self.finish_info or {}
                ok, fail = fi.get("ok", self.done_count), fi.get("fail", 0)
                if fi:
                    self.lbl_now.setText("All done ✓" if not fail else "Finished with errors")
                    msg = f"Finished: {ok} OK, {fail} failed, total {el}."
                else:
                    self.lbl_now.setText("Blender exited")
                    msg = f"Blender exited (code {code}) before finishing - see the log."
                self.lbl_now_info.setText(msg)
                self.lbl_status.setText(msg)
                self.write_log("\n=== " + msg + " ===")
                QApplication.alert(self)
        self._cleanup_temp()

    def _cleanup_temp(self):
        p = self.select_json_path
        if p and os.path.isfile(p):
            try:
                os.remove(p)
            except Exception:
                pass
        self.select_json_path = None

    def stop_now(self):
        if not self._busy():
            return
        self.stop_requested = True
        self.write_log("\n>>> STOP NOW - killing Blender...")
        kill_tree(self.proc.processId())
        self.proc.kill()

    # ------------------------------------------------------------------ scan
    def start_scan(self):
        if self._busy():
            return
        r = self._check_inputs(need_out=False)
        if not r:
            return
        exe, blend, _ = r
        save_settings(self._collect_settings())
        fd, self.scan_json_path = tempfile.mkstemp(prefix="scs_scan_", suffix=".json")
        os.close(fd)
        self.lbl_scene.setText("Scanning scene (Blender is opening the file)...")
        self.lbl_status.setText("Scanning scene...")
        self.write_log(f"\n=== SCAN SCENE: {blend} ===")
        args = ["--background", blend, "--python", CORE_SCRIPT, "--python-exit-code", "1", "--",
                "--scan-json", self.scan_json_path, "--start-frame", str(self.sp_frame.value())] + self._res_args()
        self._start_process(exe, args, "scan")

    def _on_scan_finished(self, code):
        data = None
        try:
            with open(self.scan_json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            pass
        try:
            os.remove(self.scan_json_path)
        except Exception:
            pass
        if not data:
            self.lbl_scene.setText("Scan failed - see the Render Log.")
            self.lbl_status.setText(f"Scan failed (code {code}).")
            return
        self.scan_data = data
        self.populate_tree(data)
        self.lbl_status.setText("Scan complete.")

    TYPE_NAMES = {"map": "Map", "map_event": "Map event", "object": "Object"}

    def populate_tree(self, data):
        self.tree.blockSignals(True)
        self.tree.clear()
        self.key_to_item = {}
        self.last_paths = {}
        unchecked = set(self.settings.get("unchecked", {}).get(self._blend_key(), []))

        n_scs = n_icon = img_scs = img_icon = 0
        for c in data.get("collections", []):
            res = self.res_for(c["prefix"]) or c["resolution"]
            frame = self.sp_frame.value() + c["number"] - 1
            top = QTreeWidgetItem([c["name"], f"{res[0]}×{res[1]}  ·  F{frame}", f"{len(c['items'])} image" + ("s" if len(c['items']) != 1 else "")])
            top.setFlags(top.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsAutoTristate)
            top.setData(0, Qt.UserRole, {"kind": "col", "prefix": c["prefix"], "name": c["name"],
                                         "number": c["number"]})
            f = top.font(0)
            f.setBold(True)
            top.setFont(0, f)
            top.setForeground(2, QBrush(QColor(SUB)))
            self.tree.addTopLevelItem(top)
            for i in c["items"]:
                ch = QTreeWidgetItem([i["label"], self.TYPE_NAMES.get(i["type"], i["type"]), ""])
                ch.setFlags(ch.flags() | Qt.ItemIsUserCheckable)
                ch.setData(0, Qt.UserRole, {"kind": "item", "key": i["key"], "prefix": c["prefix"],
                                            "type": i["type"]})
                ch.setCheckState(0, Qt.Unchecked if i["key"] in unchecked else Qt.Checked)
                top.addChild(ch)
                self.key_to_item[i["key"]] = ch
            if not c["items"]:
                top.setCheckState(0, Qt.Unchecked)
            if c["prefix"] == "Scs":
                n_scs += 1
                img_scs += len(c["items"])
            else:
                n_icon += 1
                img_icon += len(c["items"])

        custom = data.get("custom", [])
        if custom:
            top = QTreeWidgetItem(["Custom (scs_render_separate)", "original frame", f"{len(custom)} image" + ("s" if len(custom) != 1 else "")])
            top.setFlags(top.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsAutoTristate)
            top.setData(0, Qt.UserRole, {"kind": "col", "prefix": "Custom", "name": "Custom"})
            f = top.font(0)
            f.setBold(True)
            top.setFont(0, f)
            top.setForeground(2, QBrush(QColor(SUB)))
            self.tree.addTopLevelItem(top)
            for i in custom:
                ch = QTreeWidgetItem([i["label"], f"Custom ({i.get('collection', '')})", ""])
                ch.setFlags(ch.flags() | Qt.ItemIsUserCheckable)
                ch.setData(0, Qt.UserRole, {"kind": "item", "key": i["key"], "prefix": "Custom",
                                            "type": "custom"})
                ch.setCheckState(0, Qt.Unchecked if i["key"] in unchecked else Qt.Checked)
                top.addChild(ch)
                self.key_to_item[i["key"]] = ch

        if len(self.key_to_item) < 80:
            self.tree.expandAll()
        self.tree.blockSignals(False)
        self._refresh_check_colors()

        total = img_scs + img_icon + len(custom)
        self.scene_counts = (img_scs, img_icon, len(custom), total)
        self.st_total.set(total, f"Scs {img_scs}  ·  Icon {img_icon}  ·  Custom {len(custom)}")

        warn = []
        if not data.get("has_setup"):
            warn.append("no 'Setup' collection")
        if data.get("engine") != "CYCLES":
            warn.append(f"engine is {data.get('engine')} (GPU option only works with Cycles)")
        self.lbl_scene.setText(f"{os.path.basename(data.get('blend') or '')}  ·  scene '{data.get('scene')}'  ·  "
                               f"{n_scs} Scs + {n_icon} Icon collections  ·  Map: {'yes' if data.get('has_map') else 'no'}"
                               + ("   ⚠ " + ", ".join(warn) if warn else ""))
        self.write_log(f"Scan complete: Scs {n_scs} ({img_scs} images), Icon {n_icon} ({img_icon} images), "
                       f"Custom {len(custom)}, total {total} images.")
        if warn:
            self.write_log("!!! Warning: " + "; ".join(warn))
        self.apply_filter()
        self._update_stats()

    def _blend_key(self):
        return os.path.normcase(os.path.abspath(self.ed_blend.text().strip().strip('"') or "_"))

    def _remember_unchecked(self):
        if not self.key_to_item:
            return
        un = [k for k, it in self.key_to_item.items() if it.checkState(0) != Qt.Checked]
        self.settings.setdefault("unchecked", {})[self._blend_key()] = un

    def checked_keys(self):
        return [k for k, it in self.key_to_item.items() if it.checkState(0) == Qt.Checked]

    def _on_tree_changed(self, item, col):
        if col == 0:
            self._refresh_check_colors()
            self._update_stats()

    def _refresh_check_colors(self):
        self.tree.blockSignals(True)
        for it in self.key_to_item.values():
            col = C_ON if it.checkState(0) == Qt.Checked else C_DIM
            it.setForeground(0, QBrush(col))
            it.setForeground(1, QBrush(col if col == C_DIM else QColor(SUB)))
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            st = top.checkState(0)
            top.setForeground(0, QBrush(C_ON if st == Qt.Checked else C_PART if st == Qt.PartiallyChecked else C_DIM))
            top.setForeground(1, QBrush(QColor(SUB)))
        self.tree.blockSignals(False)

    def _on_tree_double(self, item, col):
        d = item.data(0, Qt.UserRole) or {}
        p = self.last_paths.get(d.get("key")) if d.get("kind") == "item" else None
        if p and os.path.isfile(p):
            QDesktopServices.openUrl(QUrl.fromLocalFile(p))

    def _update_stats(self):
        n_all = len(self.key_to_item)
        n_chk = len(self.checked_keys())
        if self.rb_checked.isChecked():
            self.st_selected.set(n_chk, f"Checked only  ·  {n_all - n_chk} skipped")
        else:
            self.st_selected.set(n_all, f"Render all  ·  {n_chk} of {n_all} ticked" if n_all else "Mode: render all")


    def set_all_checked(self, state):
        self.tree.blockSignals(True)
        for it in self.key_to_item.values():
            it.setCheckState(0, Qt.Checked if state else Qt.Unchecked)
        self.tree.blockSignals(False)
        self._refresh_check_colors()
        self._update_stats()

    def check_prefix(self, prefix):
        self.tree.blockSignals(True)
        for it in self.key_to_item.values():
            p = (it.data(0, Qt.UserRole) or {}).get("prefix")
            it.setCheckState(0, Qt.Checked if p == prefix else Qt.Unchecked)
        self.tree.blockSignals(False)
        self._refresh_check_colors()
        self.rb_checked.setChecked(True)
        self._update_stats()

    def apply_filter(self, *_):
        text = self.ed_search.text().strip().lower()
        mode = self.cmb_filter.currentIndex()
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            prefix = (top.data(0, Qt.UserRole) or {}).get("prefix")
            visible_children = 0
            for j in range(top.childCount()):
                ch = top.child(j)
                t = (ch.data(0, Qt.UserRole) or {}).get("type")
                ok = True
                if mode == 1:
                    ok = prefix == "Scs"
                elif mode == 2:
                    ok = prefix == "Icon"
                elif mode == 3:
                    ok = prefix == "Custom"
                elif mode == 4:
                    ok = t in ("map", "map_event")
                elif mode == 5:
                    ok = t == "object"
                if ok and text:
                    ok = text in ch.text(0).lower() or text in top.text(0).lower()
                ch.setHidden(not ok)
                visible_children += ok
            top.setHidden(visible_children == 0 and top.childCount() > 0)
            if text and visible_children:
                top.setExpanded(True)

    # ------------------------------------------------------------------ render
    def start_render(self):
        if self._busy():
            return
        r = self._check_inputs()
        if not r:
            return
        exe, blend, out = r
        only_checked = self.rb_checked.isChecked()
        keys = []
        if only_checked:
            if not self.key_to_item:
                QMessageBox.information(self, APP_NAME, "Please Scan the scene first to choose what to render.")
                return
            keys = self.checked_keys()
            if not keys:
                QMessageBox.information(self, APP_NAME, "Nothing is checked.")
                return
        os.makedirs(out, exist_ok=True)
        self._remember_unchecked()
        save_settings(self._collect_settings())

        for key in self.key_to_item:
            self._mark_item(key, "", C_NORMAL)
        self.done_count = 0
        self.error_count = 0
        self.done_secs = []
        self.total = 0
        self.finish_info = None
        self.item_start = 0
        self.render_start = time.time()
        self._update_progress()
        self.pb_item.setRange(0, 100)
        self.pb_item.setValue(0)
        self.lbl_sample.setText("")
        self.st_time.set("00:00", "ETA --:--")
        self.lbl_now.setText("Starting Blender...")
        self.lbl_now_info.setText("The first image can take a few minutes (shader compile / loading the scene).")

        args = ["--background", blend, "--python", CORE_SCRIPT, "--python-exit-code", "1", "--",
                "--output", out, "--start-frame", str(self.sp_frame.value()),
                "--percent", str(self.sp_percent.value())] + self._res_args()
        if self.sp_percent.value() < 100:
            self.write_log(f"!!! Note: rendering at {self.sp_percent.value()}% resolution (test render).")
        if self.chk_gpu.isChecked():
            args.append("--gpu")
        if only_checked:
            fd, self.select_json_path = tempfile.mkstemp(prefix="scs_select_", suffix=".json")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(keys, f, ensure_ascii=False)
            args += ["--select", self.select_json_path]
            self.write_log(f"\n=== RENDER {len(keys)} CHECKED ITEM(S) ===")
        else:
            self.write_log("\n=== RENDER ALL ===")
        self._start_process(exe, args, "render")

    # ------------------------------------------------------------------ preview
    def show_image(self, path):
        if not path or not os.path.isfile(path):
            return
        pm = QPixmap(path)
        if pm.isNull():
            return
        self.last_image = path
        self.img.set_image(pm)
        self.lbl_img.setText(self._elide(os.path.basename(path), 30) + f"  ·  {pm.width()}×{pm.height()}")
        self.lbl_img.setToolTip(path)

    def open_last_image(self):
        if self.last_image and os.path.isfile(self.last_image):
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.last_image))

    # ------------------------------------------------------------------ update
    def check_update(self, silent=False):
        if self._busy():
            return
        self.btn_update.setEnabled(False)
        self.btn_update.setText("  Checking...")
        th = UpdateCheckThread()
        th.result.connect(lambda info, err: self._on_update_checked(info, err, silent))
        th.finished.connect(lambda: self.threads.remove(th) if th in self.threads else None)
        self.threads.append(th)
        th.start()

    def _on_update_checked(self, info, err, silent):
        self.btn_update.setEnabled(not self._busy())
        self.btn_update.setText("  Check for updates")
        if err:
            if not silent:
                QMessageBox.warning(self, "Update", f"Could not check for updates:\n{err}")
            self.write_log(f"[update] error: {err}")
            self.lbl_update_status.setText(f"You are on v{APP_VERSION}. Could not check: {err}")
            return
        lver = updater.local_version()
        rver = info.get("version") or "?"
        self.lbl_update_status.setText(
            f"You are on v{lver}. Latest release: {info.get('tag')} ({info.get('date', '')}).")
        if not updater.is_newer(info, lver):
            self.nav_info.setText("  Info && Update")
            self.nav_info.setStyleSheet("")
            self.write_log(f"[update] Up to date (v{lver}, latest release {info.get('tag')}).")
            if not silent:
                QMessageBox.information(self, "Update", f"You are using the latest version (v{lver}).")
            return
        self.nav_info.setText("  Info && Update  ●")
        self.nav_info.setStyleSheet(f"color:{RED};")
        self.nav_info.setToolTip(f"New version {info.get('tag')} available")
        self.lbl_update_status.setText(f"<b style='color:{GREEN}'>New version {info.get('tag')} available</b> "
                                       f"({info.get('date', '')}). You are on v{lver}.")
        notes = info.get("notes", "")
        if len(notes) > 900:
            notes = notes[:900] + "..."
        msg = (f"A new version is available: {info.get('name')}  ({info.get('date', '')})\n"
               f"Current: v{lver}  →  New: v{rver}\n\n{notes}\n\n"
               f"Update now? (The app will restart)")
        if QMessageBox.question(self, "Update", msg) != QMessageBox.Yes:
            return
        self.btn_update.setEnabled(False)
        self.btn_update.setText("  Downloading...")
        th = UpdateInstallThread(info)
        th.log.connect(lambda s: self.write_log("[update] " + s))
        th.done.connect(self._on_update_installed)
        th.finished.connect(lambda: self.threads.remove(th) if th in self.threads else None)
        self.threads.append(th)
        th.start()

    def _on_update_installed(self, ok, err):
        self.btn_update.setEnabled(True)
        self.btn_update.setText("  Check for updates")
        if not ok:
            QMessageBox.critical(self, "Update", f"Update failed:\n{err}")
            return
        self._remember_unchecked()
        save_settings(self._collect_settings())
        if FROZEN:
            # The setup was started in the background; it closes this app, installs and reopens it.
            QMessageBox.information(self, "Update", "The new version is being installed.\n"
                                                    "Render Batch will close and reopen automatically.")
            QApplication.quit()
            return
        QMessageBox.information(self, "Update", "Update installed. The app will now restart.")
        subprocess.Popen([sys.executable, os.path.abspath(__file__)], cwd=APP_DIR)
        QApplication.quit()


def main():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("3DSix.SCSBatchRender")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyleSheet(build_style())
    for ico in ("icon.ico", os.path.join("ui", "icon.png")):
        p = os.path.join(RES_DIR, ico)
        if os.path.isfile(p):
            app.setWindowIcon(QIcon(p))
            break
    w = MainWindow()
    w.show()

    def _wait_threads():
        for th in list(w.threads):
            th.wait(3000)
    app.aboutToQuit.connect(_wait_threads)
    report = os.environ.get("RB_SELFTEST")
    if report:
        # used by the build pipeline: check the packaged app starts and finds its files, then quit
        def _selftest():
            data = {"frozen": bool(FROZEN), "version": APP_VERSION, "res_dir": RES_DIR,
                    "core": os.path.isfile(CORE_SCRIPT), "asset_core": os.path.isfile(ASSET_CORE),
                    "preview_script": os.path.isfile(ASSET_PREVIEW),
                    "icon": os.path.isfile(os.path.join(RES_DIR, "ui", "icon.png")),
                    "check_svg": os.path.isfile(os.path.join(RES_DIR, "ui", "check.svg")),
                    "pages": w.stack.count()}
            try:
                w.show_page("asset")
                data["preview3d"] = bool(w.a_viewer.ensure())
                data["preview3d_error"] = w.a_viewer.error
            except Exception as e:
                data["preview3d"] = False
                data["preview3d_error"] = repr(e)

            def _finish():
                # optional: light preview with a real Blender (RB_SELFTEST_BLENDER + RB_SELFTEST_FBX_DIR)
                bl = os.environ.get("RB_SELFTEST_BLENDER")
                fdir = os.environ.get("RB_SELFTEST_FBX_DIR")
                if bl and fdir and not data.get("_lp_started"):
                    data["_lp_started"] = True
                    try:
                        w._add_blender_item(bl, "selftest", select=True)
                        w.a_ed_dir.setText(fdir)
                        w.asset_scan()
                        w.a_tree.setCurrentItem(next(iter(w.a_items.values())))
                        w.a_sp_light.setValue(150)          # user change -> quick render after 0.9 s
                        data["lp_timer_started"] = w.lp_timer.isActive()
                    except Exception as e:
                        data["lp_error"] = repr(e)

                    def _wait(n=0):
                        busy = w.lp_timer.isActive() or (w.lp_proc is not None)
                        if busy and n < 120:
                            QTimer.singleShot(500, lambda: _wait(n + 1))
                            return
                        data["lp_caption"] = w.a_lbl_img.text()
                        data["lp_png"] = getattr(w, "a_last_image", "")
                        try:
                            w.a_img.grab().save(shot + "_lightpv.png")
                        except Exception as e:
                            data["lp_shot_error"] = repr(e)
                        _finish()
                    QTimer.singleShot(500, _wait)
                    return
                # skin folder tick rule (-Loop-Idle ticked, others not) with dummy files
                try:
                    tmpd = tempfile.mkdtemp(prefix="rb_selftest_")
                    for fn in ("Boy-Loop-Death.fbx", "Boy-Loop-Idle.fbx", "Boy-Once-Jump.fbx",
                               "Girl-Loop-Idle.fbx", "Rock.fbx"):
                        open(os.path.join(tmpd, fn), "wb").close()
                    w.a_cmb_kind.setCurrentIndex(0)
                    w.a_ed_dir.setText(tmpd)
                    w.asset_scan()
                    data["skin_scan"] = {k: [it.checkState(0) == Qt.Checked, it.data(1, Qt.UserRole)]
                                         for k, it in w.a_items.items()}
                    data["skin_count_label"] = w.a_lbl_count.text()
                except Exception as e:
                    data["skin_scan_error"] = repr(e)
                with open(report, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=1)
                app.quit()

            # optional: show a test asset and save screenshots (RB_SELFTEST_PREVIEW = cache base path)
            base = os.environ.get("RB_SELFTEST_PREVIEW")
            shot = os.environ.get("RB_SELFTEST_SHOT", "")
            meta = w._pv_read_meta(base) if base and data["preview3d"] else None
            if not meta:
                data["preview_loaded"] = None if not base else False
                _finish()
                return
            w.resize(1600, 1000)
            w._pv_show(True, auto=True)
            w._pv_display("__selftest__", meta)

            def _shot(tag, then):
                try:
                    data["load_status_" + tag] = w.a_viewer.get("loadStatus")
                    w.a_viewer.quick.grabFramebuffer().save(shot + "_" + tag + ".png")
                    w.grab().save(shot + "_" + tag + "_window.png")
                    data["view_" + tag] = [round(v, 2) for v in w.a_viewer.view()]
                    data["dist_" + tag] = w.a_viewer.get("dist")
                except Exception as e:
                    data["shot_error_" + tag] = repr(e)
                then()

            def _screen(tag):
                try:
                    q = w.a_viewer.quick
                    w.activateWindow()
                    w.raise_()
                    tl = q.mapToGlobal(q.rect().topLeft())
                    img = app.primaryScreen().grabWindow(0, tl.x(), tl.y(), q.width(), q.height())
                    img.save(shot + "_screen_" + tag + ".png")
                except Exception as e:
                    data["screen_error_" + tag] = repr(e)

            def _drag():
                from PySide6.QtGui import QMouseEvent
                from PySide6.QtCore import QPointF, QEvent
                q = w.a_viewer.quick
                _screen("before")
                c = QPointF(q.width() / 2, q.height() / 2)
                v0 = w.a_viewer.view()
                def ev(kind, pt, btn, btns, mods=Qt.AltModifier):
                    return QMouseEvent(kind, pt, q.mapToGlobal(pt), btn, btns, mods)

                def drag(btn, dx, dy):
                    app.sendEvent(q, ev(QEvent.MouseButtonPress, c, btn, btn))
                    for i in range(1, 21):
                        app.sendEvent(q, ev(QEvent.MouseMove, QPointF(c.x() + dx * i / 20, c.y() + dy * i / 20),
                                            Qt.NoButton, btn))
                    app.sendEvent(q, ev(QEvent.MouseButtonRelease, QPointF(c.x() + dx, c.y() + dy), btn, Qt.NoButton))

                drag(Qt.LeftButton, -200, 30)           # sideways: spin around the screen's vertical
                v1 = w.a_viewer.view()
                data["drag1"] = [round(v, 2) for v in v0] + ["->"] + [round(v, 2) for v in v1]
                drag(Qt.LeftButton, 25, 60)             # up/down: tip around the screen's horizontal
                v2 = w.a_viewer.view()
                data["drag2"] = [round(v, 2) for v in v2]
                # round trip view -> quaternion -> view
                rt = quat_to_view(view_to_quat(*v2))
                data["roundtrip_ok"] = all(abs(norm_angle(a - b)) < 0.01 for a, b in zip(rt, v2))
                drag(Qt.RightButton, 0, 100)            # Alt + right: dolly
                data["dolly_zoom_after"] = w.a_viewer.get("zoom")
                drag(Qt.MiddleButton, 50, 0)            # middle: pan
                data["pan_x_after"] = w.a_viewer.get("panX")
                w.a_viewer.root.frameAll()
                # rotate gizmo: green ring = turntable, yellow ring = tilt the picture
                w.a_viewer.set_view(-35.0, 20.0, 0.0)
                w._pv_refit()

                def _gizmo():
                    try:
                        def js(v):
                            return v.toVariant() if hasattr(v, "toVariant") else v
                        fr = [list(p) for p in js(w.a_viewer.get("ringFront"))]
                        gc = list(js(w.a_viewer.get("gizmoCenter")))
                        data["ring_front"] = [[round(float(x), 1) for x in p] for p in fr]
                        g0 = w.a_viewer.view()

                        def dragp(p0, dx, dy):
                            start = QPointF(float(p0[0]), float(p0[1]))
                            app.sendEvent(q, ev(QEvent.MouseButtonPress, start, Qt.LeftButton, Qt.LeftButton,
                                                Qt.NoModifier))
                            for i in range(1, 21):
                                app.sendEvent(q, ev(QEvent.MouseMove, QPointF(start.x() + dx * i / 20,
                                                                              start.y() + dy * i / 20),
                                                    Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
                            app.sendEvent(q, ev(QEvent.MouseButtonRelease, QPointF(start.x() + dx, start.y() + dy),
                                                Qt.LeftButton, Qt.NoButton, Qt.NoModifier))
                        dragp(fr[1], 80, 0)
                        g1 = w.a_viewer.view()
                        data["gizmo_green"] = [round(v, 1) for v in g0] + ["->"] + [round(v, 1) for v in g1]
                        vr = float(w.a_viewer.get("viewRingPx"))
                        dragp([gc[0] + vr, gc[1]], 0, -60)
                        g2 = w.a_viewer.view()
                        data["gizmo_view_ring"] = [round(v, 1) for v in g2]
                    except Exception as e:
                        data["gizmo_error"] = repr(e)
                    _screen("after")
                    _turn()
                QTimer.singleShot(800, _gizmo)
                return
                QTimer.singleShot(1500, lambda: (_screen("after"), _turn()))  # (not reached)

            def _turn():
                w.a_viewer.set_view(145.0, 20.0, 30.0)
                w._pv_refit()
                QTimer.singleShot(2500, lambda: _shot("back", _finish))

            QTimer.singleShot(5000, lambda: _shot("front", _drag))
        QTimer.singleShot(1500, _selftest)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
