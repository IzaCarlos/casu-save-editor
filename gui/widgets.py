import os
from PyQt6.QtWidgets import QSpinBox, QDoubleSpinBox, QAbstractSpinBox
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QPixmap, QPainter

from core.constants import INT32_MAX

_ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ITEMS_DIR = os.path.join(_ROOT_DIR, "assets", "items")
_PAPERDOLL_DIR = os.path.join(_ROOT_DIR, "assets", "paperdoll")

_ICON_CACHE: dict[str, QIcon] = {}
_PIXMAP_CACHE: dict[str, QPixmap] = {}


class NoWheelSpinBox(QSpinBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)

    def wheelEvent(self, event):
        event.ignore()


class NoWheelDoubleSpinBox(QDoubleSpinBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)

    def wheelEvent(self, event):
        event.ignore()


def int_spin(min_v: int = 0, max_v: int = INT32_MAX) -> NoWheelSpinBox:
    s = NoWheelSpinBox()
    s.setRange(min_v, max_v)
    return s


def float_spin(min_v: float = 0.0, max_v: float = 100.0, decimals: int = 2, step: float = 1.0) -> NoWheelDoubleSpinBox:
    s = NoWheelDoubleSpinBox()
    s.setRange(min_v, max_v)
    s.setDecimals(decimals)
    s.setSingleStep(step)
    return s


def get_item_icon(item_id: str) -> QIcon:
    key = (item_id or "").strip().lower()
    if not key:
        return QIcon()
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    path = os.path.join(_ITEMS_DIR, f"{key}.png")
    if not os.path.isfile(path):
        icon = QIcon()
    else:
        pm = QPixmap(path)
        if pm.isNull():
            icon = QIcon()
        else:
            # Upscale tiny pixel-art sprites (e.g. 12gauge 6x10) crisply onto a 20x20 canvas
            target = 20
            scaled = pm.scaled(
                target,
                target,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.FastTransformation,
            )
            canvas = QPixmap(target, target)
            canvas.fill(Qt.GlobalColor.transparent)
            p = QPainter(canvas)
            p.drawPixmap((target - scaled.width()) // 2, (target - scaled.height()) // 2, scaled)
            p.end()
            icon = QIcon(canvas)
    _ICON_CACHE[key] = icon
    return icon


def get_paperdoll_pixmap(filename: str) -> QPixmap:
    key = filename.lower()
    if key in _PIXMAP_CACHE:
        return _PIXMAP_CACHE[key]
    path = os.path.join(_PAPERDOLL_DIR, key)
    pm = QPixmap(path) if os.path.isfile(path) else QPixmap()
    _PIXMAP_CACHE[key] = pm
    return pm
