import os
import hashlib
import colorsys
import random
from PyQt6.QtWidgets import (
    QSpinBox,
    QDoubleSpinBox,
    QAbstractSpinBox,
    QComboBox,
    QCompleter,
    QTableWidget,
)
from PyQt6.QtCore import Qt, QObject
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor, QImage

from core.constants import INT32_MAX
from core.liquid_colors import LIQUID_COLORS
from core.item_meta import PLUSHIE_SPRITES, is_plushie_item, get_plushie_state

_ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ITEMS_DIR = os.path.join(_ROOT_DIR, "assets", "items")
_PLUSHIES_DIR = os.path.join(_ROOT_DIR, "assets", "plushies")
_PAPERDOLL_DIR = os.path.join(_ROOT_DIR, "assets", "paperdoll")
_DROPLET_PATH = os.path.join(_ROOT_DIR, "assets", "droplet.png")

_ICON_CACHE: dict[str, QIcon] = {}
_PLUSHIE_ICON_CACHE: dict[int, QIcon] = {}
_PLUSH_RANDOM_ASSIGN: dict[int, int] = {}
_LIQUID_ICON_CACHE: dict[str, QIcon] = {}
_PIXMAP_CACHE: dict[str, QPixmap] = {}


class NoWheelComboBox(QComboBox):
    def wheelEvent(self, event):
        event.ignore()


class NoTrapTableWidget(QTableWidget):
    """Passes wheel events to parent scroll area when this table doesn't scroll vertically."""

    def wheelEvent(self, event):
        if self.verticalScrollBar().maximum() <= 0:
            event.ignore()
        else:
            super().wheelEvent(event)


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


def _scale_to_icon(pm: QPixmap, target: int = 20) -> QIcon:
    if pm.isNull():
        return QIcon()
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
    return QIcon(canvas)


def get_item_icon(item_id: str) -> QIcon:
    key = (item_id or "").strip().lower()
    if not key:
        return QIcon()
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    path = os.path.join(_ITEMS_DIR, f"{key}.png")
    icon = _scale_to_icon(QPixmap(path)) if os.path.isfile(path) else QIcon()
    _ICON_CACHE[key] = icon
    return icon


def get_plushie_icon(index: int) -> QIcon:
    if not (0 <= index < len(PLUSHIE_SPRITES)):
        return get_item_icon("plushie")
    if index in _PLUSHIE_ICON_CACHE:
        return _PLUSHIE_ICON_CACHE[index]
    path = os.path.join(_PLUSHIES_DIR, f"{PLUSHIE_SPRITES[index]}.png")
    icon = _scale_to_icon(QPixmap(path)) if os.path.isfile(path) else get_item_icon("plushie")
    _PLUSHIE_ICON_CACHE[index] = icon
    return icon


def get_item_display_icon(item: dict, comp_dict: dict | None = None) -> QIcon:
    item_id = str(item.get("id") or "")
    if is_plushie_item(item_id, comp_dict):
        idx = get_plushie_state(item, comp_dict)
        if not (0 <= idx < len(PLUSHIE_SPRITES)):
            key = id(item)
            if key not in _PLUSH_RANDOM_ASSIGN:
                _PLUSH_RANDOM_ASSIGN[key] = random.randrange(len(PLUSHIE_SPRITES))
            idx = _PLUSH_RANDOM_ASSIGN[key]
        return get_plushie_icon(idx)
    return get_item_icon(item_id)


def get_liquid_color(liquid_id: str) -> tuple[int, int, int]:
    key = (liquid_id or "").strip().lower()
    if key in LIQUID_COLORS:
        return LIQUID_COLORS[key]
    # Deterministic vivid tint per modded liquid ID
    digest = hashlib.md5(key.encode("utf-8")).digest()
    hue = int.from_bytes(digest[:2], "big") / 65535.0
    sat = 0.65 + (digest[2] / 255.0) * 0.25
    val = 0.85 + (digest[3] / 255.0) * 0.13
    rf, gf, bf = colorsys.hsv_to_rgb(hue, sat, val)
    return (int(rf * 255), int(gf * 255), int(bf * 255))


def get_liquid_icon(liquid_id: str) -> QIcon:
    key = (liquid_id or "").strip().lower()
    if not key:
        return QIcon()
    if key in _LIQUID_ICON_CACHE:
        return _LIQUID_ICON_CACHE[key]
    if not os.path.isfile(_DROPLET_PATH):
        icon = QIcon()
    else:
        pm = QPixmap(_DROPLET_PATH)
        if pm.isNull():
            icon = QIcon()
        else:
            r, g, b = get_liquid_color(key)
            img = pm.toImage().convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
            p = QPainter(img)
            # Multiply RGB shading, then restore original droplet alpha channel
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Multiply)
            p.fillRect(img.rect(), QColor(r, g, b, 255))
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
            p.drawPixmap(0, 0, pm)
            p.end()
            icon = _scale_to_icon(QPixmap.fromImage(img))
    _LIQUID_ICON_CACHE[key] = icon
    return icon


def get_paperdoll_pixmap(filename: str) -> QPixmap:
    key = filename.lower()
    if key in _PIXMAP_CACHE:
        return _PIXMAP_CACHE[key]
    path = os.path.join(_PAPERDOLL_DIR, key)
    pm = QPixmap(path) if os.path.isfile(path) else QPixmap()
    _PIXMAP_CACHE[key] = pm
    return pm


def setup_searchable_combo(combo: QComboBox, entries: list[str], icon_fn=None) -> None:
    combo.setEditable(True)
    combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
    combo.clear()
    for entry in entries:
        if icon_fn is not None:
            combo.addItem(icon_fn(entry), entry)
        else:
            combo.addItem(entry)
    comp = QCompleter(entries, combo)
    comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
    comp.setFilterMode(Qt.MatchFlag.MatchContains)
    combo.setCompleter(comp)


class ThreeStateSorter(QObject):
    """Cycles column clicks through Ascending -> Descending -> Default order."""

    def __init__(self, table: QTableWidget, default_col: int = 0, on_reset=None):
        super().__init__(table)
        self.table = table
        self.default_col = default_col
        self.on_reset = on_reset
        self.sort_col = -1
        self.sort_dir = Qt.SortOrder.AscendingOrder
        table.setSortingEnabled(False)
        hdr = table.horizontalHeader()
        hdr.setSectionsClickable(True)
        hdr.setSortIndicatorShown(False)
        hdr.sectionClicked.connect(self._on_header_clicked)

    def _on_header_clicked(self, col: int):
        if self.sort_col != col:
            self.sort_col = col
            self.sort_dir = Qt.SortOrder.AscendingOrder
        elif self.sort_dir == Qt.SortOrder.AscendingOrder:
            self.sort_dir = Qt.SortOrder.DescendingOrder
        else:
            self.sort_col = -1
        self.apply()

    def apply(self):
        hdr = self.table.horizontalHeader()
        if self.sort_col < 0:
            hdr.setSortIndicatorShown(False)
            if self.on_reset is not None:
                self.on_reset()
            else:
                self._restore_default_order()
        else:
            hdr.setSortIndicatorShown(True)
            hdr.setSortIndicator(self.sort_col, self.sort_dir)
            self.table.sortItems(self.sort_col, self.sort_dir)

    def _restore_default_order(self):
        first_item = self.table.item(0, self.default_col) if self.table.rowCount() > 0 else None
        if first_item is not None and isinstance(first_item.data(Qt.ItemDataRole.UserRole), int):
            self.table.sortItems(self.default_col, Qt.SortOrder.AscendingOrder)


def attach_three_state_sorting(table: QTableWidget, default_col: int = 0, on_reset=None) -> ThreeStateSorter:
    sorter = ThreeStateSorter(table, default_col=default_col, on_reset=on_reset)
    table._sorter = sorter  # type: ignore[attr-defined]
    return sorter
