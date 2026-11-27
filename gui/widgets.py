import os
import hashlib
import colorsys
import random
from PyQt6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QSlider,
    QSpinBox,
    QDoubleSpinBox,
    QAbstractSpinBox,
    QAbstractScrollArea,
    QAbstractItemView,
    QPlainTextEdit,
    QComboBox,
    QCompleter,
    QTableWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QHeaderView,
    QToolTip,
    QMessageBox,
    QStyle,
    QStyleOptionSlider,
)
from PyQt6.QtCore import Qt, QObject, QPoint, QRect, QEvent, QTimer, QElapsedTimer
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor, QPen, QImage, QCursor, QValidator

from core.constants import INT32_MAX
from core.config import get_preferences
from core.liquid_colors import LIQUID_COLORS
from core.item_meta import PLUSHIE_SPRITES, is_plushie_item, get_plushie_state

_ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ITEMS_DIR = os.path.join(_ROOT_DIR, "assets", "items")
_PLUSHIES_DIR = os.path.join(_ROOT_DIR, "assets", "plushies")
_PAPERDOLL_DIR = os.path.join(_ROOT_DIR, "assets", "paperdoll")
_WOUNDS_DIR = os.path.join(_ROOT_DIR, "assets", "wounds")
_LAYERS_DIR = os.path.join(_ROOT_DIR, "assets", "layers")
_DROPLET_PATH = os.path.join(_ROOT_DIR, "assets", "droplet.png")
_APP_ICON_ICO = os.path.join(_ROOT_DIR, "assets", "app_icon.ico")
_APP_ICON_PNG = os.path.join(_ROOT_DIR, "assets", "app_icon.png")

_ICON_CACHE: dict[str, QIcon] = {}
_LAYER_ICON_CACHE: dict[str, QIcon] = {}
_PLUSHIE_ICON_CACHE: dict[int, QIcon] = {}
_PLUSH_RANDOM_ASSIGN: dict[int, int] = {}
_LIQUID_ICON_CACHE: dict[str, QIcon] = {}
_PIXMAP_CACHE: dict[str, QPixmap] = {}


def _animate_popup_in(popup) -> None:
    # tiny 115ms drop+fade so combo/completer popups don't snap in starkly
    if popup is None or not popup.isVisible():
        return
    end_pos = popup.pos()
    start_pos = QPoint(end_pos.x(), end_pos.y() - 6)
    popup.setWindowOpacity(0.15)
    popup.move(start_pos)
    clock = QElapsedTimer()
    clock.start()
    duration_ms = 115
    timer = QTimer(popup)
    timer.setInterval(12)

    def tick():
        if not popup.isVisible():
            timer.stop()
            return
        t = min(1.0, clock.elapsed() / duration_ms)
        eased = 1.0 - (1.0 - t) ** 3
        popup.setWindowOpacity(0.15 + 0.85 * eased)
        cur_y = round(start_pos.y() + (end_pos.y() - start_pos.y()) * eased)
        popup.move(end_pos.x(), cur_y)
        if t >= 1.0:
            popup.setWindowOpacity(1.0)
            popup.move(end_pos)
            timer.stop()

    timer.timeout.connect(tick)
    timer.start()


class _PopupShowAnimator(QObject):
    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Show:
            # wait one event tick so Qt finishes positioning popup geometry first
            QTimer.singleShot(0, lambda p=obj: _animate_popup_in(p))
        return False


def _attach_popup_animation(popup_widget) -> None:
    if popup_widget is None or popup_widget.property("_hasPopupAnim"):
        return
    popup_widget.setProperty("_hasPopupAnim", True)
    popup_widget.installEventFilter(_PopupShowAnimator(popup_widget))


def confirm_dialog(parent, title: str, text: str, icon=QMessageBox.Icon.Question) -> bool:
    if not get_preferences().get("confirm_actions", True):
        return True
    msg = QMessageBox(parent)
    msg.setIcon(icon)
    msg.setWindowTitle(title)
    msg.setText(text)
    msg.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
    msg.setWindowOpacity(0.25)
    clock = QElapsedTimer()
    clock.start()
    timer = QTimer(msg)
    timer.setInterval(12)

    def fade_in():
        t = min(1.0, clock.elapsed() / 110.0)
        msg.setWindowOpacity(0.25 + 0.75 * (1.0 - (1.0 - t) ** 3))
        if t >= 1.0:
            msg.setWindowOpacity(1.0)
            timer.stop()

    timer.timeout.connect(fade_in)
    timer.start()
    return msg.exec() == QMessageBox.StandardButton.Yes


class NoWheelComboBox(QComboBox):
    def showPopup(self):
        popup = self.view().window()
        if popup is not None and popup is not self.window():
            _attach_popup_animation(popup)
        super().showPopup()

    def wheelEvent(self, event):
        # ignore wheel while hovering closed combos inside scroll areas
        event.ignore()


class NoOverscrollTableWidget(QTableWidget):
    # eats wheel events when the table actually scrolls so the outer tab doesn't jump around

    def __init__(self, parent=None, contain_when_empty: bool = False):
        super().__init__(parent)
        self._contain_when_empty = contain_when_empty

    def wheelEvent(self, event):
        bar = self.verticalScrollBar()
        if not self._contain_when_empty and bar.maximum() <= 0:
            event.ignore()
            return
        super().wheelEvent(event)
        event.accept()


NoTrapTableWidget = NoOverscrollTableWidget


class SmoothScroller(QObject):
    # pixel-based OutCubic wheel smoothing (Qt default row scrolling feels choppy on tall trees)

    def __init__(self, area: QAbstractScrollArea, contain_overscroll: bool = True):
        super().__init__(area)
        self._area = area
        if isinstance(area, QAbstractItemView):
            area.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self._contain = contain_overscroll
        self._start = float(area.verticalScrollBar().value())
        self._target = self._start
        self._clock = QElapsedTimer()
        self._duration_ms = 165.0
        self._timer = QTimer(self)
        self._timer.setInterval(12)
        self._timer.timeout.connect(self._step)
        area.verticalScrollBar().sliderPressed.connect(self._timer.stop)
        area.viewport().installEventFilter(self)

    def _step(self):
        bar = self._area.verticalScrollBar()
        t = min(1.0, self._clock.elapsed() / self._duration_ms)
        eased = 1.0 - (1.0 - t) ** 3
        val = round(self._start + (self._target - self._start) * eased)
        bar.setValue(val)
        if t >= 1.0:
            bar.setValue(round(self._target))
            self._timer.stop()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Wheel and obj is self._area.viewport():
            delta_y = event.angleDelta().y()
            if delta_y == 0:
                return False
            bar = self._area.verticalScrollBar()
            if bar.maximum() <= 0:
                if self._contain:
                    event.accept()
                    return True
                return False

            # QPlainTextEdit always scrolls in lines (pageStep grows past 40 when tall/lint hidden)
            if isinstance(self._area, QPlainTextEdit):
                step = max(2.0, float(bar.singleStep()) * 3.0)
            elif bar.singleStep() <= 4 and bar.pageStep() <= 40:
                step = max(3.0, float(bar.singleStep()) * 3.0)
            else:
                step = max(54.0, min(96.0, float(bar.singleStep() or 25) * 3.0))

            self._start = float(bar.value())
            base_target = self._target if self._timer.isActive() else self._start
            self._target = max(
                float(bar.minimum()),
                min(float(bar.maximum()), base_target - (delta_y / 120.0) * step),
            )
            self._clock.restart()
            if not self._timer.isActive():
                self._timer.start()
            event.accept()
            return True
        return False


def enable_smooth_scrolling(area: QAbstractScrollArea, contain_overscroll: bool = True) -> SmoothScroller:
    return SmoothScroller(area, contain_overscroll=contain_overscroll)


def _set_invalid_state(widget: QAbstractSpinBox, invalid: bool, message: str = "") -> None:
    if bool(widget.property("invalidInput")) != invalid:
        widget.setProperty("invalidInput", invalid)
        widget.style().unpolish(widget)
        widget.style().polish(widget)
    if invalid and message:
        QToolTip.showText(QCursor.pos() + QPoint(12, 16), message, widget)
    elif not invalid:
        QToolTip.hideText()


class NoWheelSpinBox(QSpinBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self._last_valid = 0
        self.valueChanged.connect(self._record_valid)

    def _record_valid(self, val: int):
        self._last_valid = val
        _set_invalid_state(self, False)

    def setValue(self, val: int):
        clamped = max(self.minimum(), min(self.maximum(), int(val)))
        self._last_valid = clamped
        _set_invalid_state(self, False)
        super().setValue(clamped)

    def valueFromText(self, text: str) -> int:
        s = text.strip()
        try:
            return max(self.minimum(), min(self.maximum(), int(float(s))))
        except ValueError:
            return max(self.minimum(), min(self.maximum(), self._last_valid))

    def validate(self, text: str, pos: int):
        s = text.strip()
        if s in ("", "-"):
            _set_invalid_state(self, False)
            return QValidator.State.Intermediate, text, pos
        try:
            val = int(s)
        except ValueError:
            _set_invalid_state(self, True, f"Invalid entry: will revert to {self._last_valid}")
            return QValidator.State.Intermediate, text, pos
        if val < self.minimum() or val > self.maximum():
            clamped = max(self.minimum(), min(self.maximum(), val))
            _set_invalid_state(self, True, f"Invalid entry: will clamp to: {clamped}")
            return QValidator.State.Intermediate, text, pos
        _set_invalid_state(self, False)
        return QValidator.State.Acceptable, text, pos

    def fixup(self, text: str) -> str:
        s = text.strip()
        try:
            val = max(self.minimum(), min(self.maximum(), int(s)))
        except ValueError:
            val = max(self.minimum(), min(self.maximum(), self._last_valid))
        _set_invalid_state(self, False)
        return self.textFromValue(val)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        _set_invalid_state(self, False)

    def wheelEvent(self, event):
        event.ignore()


class NoWheelDoubleSpinBox(QDoubleSpinBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self._last_valid = 0.0
        self.valueChanged.connect(self._record_valid)

    def _record_valid(self, val: float):
        self._last_valid = val
        _set_invalid_state(self, False)

    def setValue(self, val: float):
        clamped = max(self.minimum(), min(self.maximum(), float(val)))
        self._last_valid = clamped
        _set_invalid_state(self, False)
        super().setValue(clamped)

    def valueFromText(self, text: str) -> float:
        s = text.strip()
        try:
            return max(self.minimum(), min(self.maximum(), float(s)))
        except ValueError:
            return max(self.minimum(), min(self.maximum(), self._last_valid))

    def validate(self, text: str, pos: int):
        s = text.strip()
        if s in ("", "-", ".", "-."):
            _set_invalid_state(self, False)
            return QValidator.State.Intermediate, text, pos
        try:
            val = float(s)
        except ValueError:
            _set_invalid_state(self, True, f"Invalid entry: will revert to {self.textFromValue(self._last_valid)}")
            return QValidator.State.Intermediate, text, pos
        if val < self.minimum() or val > self.maximum():
            clamped = max(self.minimum(), min(self.maximum(), val))
            _set_invalid_state(self, True, f"Invalid entry: will clamp to: {self.textFromValue(clamped)}")
            return QValidator.State.Intermediate, text, pos
        _set_invalid_state(self, False)
        return QValidator.State.Acceptable, text, pos

    def fixup(self, text: str) -> str:
        s = text.strip()
        try:
            val = max(self.minimum(), min(self.maximum(), float(s)))
        except ValueError:
            val = max(self.minimum(), min(self.maximum(), self._last_valid))
        _set_invalid_state(self, False)
        return self.textFromValue(val)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        _set_invalid_state(self, False)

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
    # register untinted pixmap for Selected state once at cache time so Qt doesn't blue-tint rows
    icon = QIcon()
    icon.addPixmap(canvas, QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(canvas, QIcon.Mode.Selected, QIcon.State.Off)
    return icon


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


def get_wound_pixmap(filename: str) -> QPixmap:
    key = f"w:{filename.lower()}"
    if key in _PIXMAP_CACHE:
        return _PIXMAP_CACHE[key]
    path = os.path.join(_WOUNDS_DIR, filename.lower())
    pm = QPixmap(path) if os.path.isfile(path) else QPixmap()
    _PIXMAP_CACHE[key] = pm
    return pm


def get_layer_icon(filename: str) -> QIcon:
    if filename in _LAYER_ICON_CACHE:
        return _LAYER_ICON_CACHE[filename]
    path = os.path.join(_LAYERS_DIR, filename)
    icon = QIcon(path) if os.path.isfile(path) else QIcon()
    _LAYER_ICON_CACHE[filename] = icon
    return icon


def get_app_icon() -> QIcon:
    paths = (_APP_ICON_ICO, _APP_ICON_PNG) if os.name == "nt" else (_APP_ICON_PNG, _APP_ICON_ICO)
    for path in paths:
        if os.path.isfile(path):
            icon = QIcon(path)
            if not icon.isNull():
                return icon
    return QIcon()


def setup_searchable_combo(combo: QComboBox, entries: list[str], icon_fn=None) -> None:
    combo.setEditable(True)
    combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
    combo.setMaxVisibleItems(14)
    combo.clear()
    for entry in entries:
        if icon_fn is not None:
            combo.addItem(icon_fn(entry), entry)
        else:
            combo.addItem(entry)
    comp = QCompleter(combo.model(), combo)
    comp.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
    comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
    comp.setFilterMode(Qt.MatchFlag.MatchContains)
    comp.setMaxVisibleItems(14)
    popup = comp.popup()
    if popup is not None:
        popup.setObjectName("completerPopup")
        popup.setMinimumHeight(40)
        if combo.iconSize().isValid():
            popup.setIconSize(combo.iconSize())
        _attach_popup_animation(popup)
    combo.setCompleter(comp)


class ThreeStateSorter(QObject):
    # clicks cycle Asc > Desc > default save order

    def __init__(self, view, default_col: int = 0, on_reset=None):
        super().__init__(view)
        self.table = view
        self.default_col = default_col
        self.on_reset = on_reset
        self.sort_col = -1
        self.sort_dir = Qt.SortOrder.AscendingOrder
        self._is_tree = isinstance(view, QTreeWidget)
        view.setSortingEnabled(False)
        hdr = view.header() if self._is_tree else view.horizontalHeader()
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
        hdr = self.table.header() if self._is_tree else self.table.horizontalHeader()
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
        if self._is_tree:
            if self.table.topLevelItemCount() > 0:
                self.table.sortItems(self.default_col, Qt.SortOrder.AscendingOrder)
            return
        first_item = self.table.item(0, self.default_col) if self.table.rowCount() > 0 else None
        if first_item is not None and isinstance(first_item.data(Qt.ItemDataRole.UserRole), int):
            self.table.sortItems(self.default_col, Qt.SortOrder.AscendingOrder)


def attach_three_state_sorting(view, default_col: int = 0, on_reset=None) -> ThreeStateSorter:
    sorter = ThreeStateSorter(view, default_col=default_col, on_reset=on_reset)
    view._sorter = sorter  # type: ignore[attr-defined]
    return sorter


class NoOverscrollTreeWidget(QTreeWidget):
    # tree widget with wheel overscroll lock, click-to-collapse, and item re-parenting drops

    def __init__(self, parent=None, on_item_dropped=None):
        super().__init__(parent)
        self._on_item_dropped = on_item_dropped
        self._drag_src_idx: int = -1

    def drawBranches(self, painter: QPainter, rect: QRect, index):
        item = self.itemFromIndex(index)
        if item is None or item.childCount() == 0:
            return
        depth = 0
        cur = item.parent()
        while cur is not None:
            depth += 1
            cur = cur.parent()
        indent = max(16, self.indentation())
        own_slot = QRect(rect.left() + depth * indent, rect.top(), indent, rect.height())

        painter.save()
        text_col = QColor(self.palette().text().color())
        box_sz = 12
        bx = own_slot.center().x() - box_sz // 2
        by = own_slot.center().y() - box_sz // 2
        box = QRect(bx, by, box_sz, box_sz)
        painter.setPen(QPen(QColor("#6366f1"), 1))
        painter.setBrush(QColor(99, 102, 241, 45))
        painter.drawRoundedRect(box, 2, 2)
        painter.setPen(QPen(text_col, 1.4))
        cy = box.center().y()
        cx = box.center().x()
        painter.drawLine(bx + 3, cy, bx + box_sz - 3, cy)
        if not item.isExpanded():
            painter.drawLine(cx, by + 3, cx, by + box_sz - 3)
        painter.restore()

    def wheelEvent(self, event):
        bar = self.verticalScrollBar()
        if bar.maximum() <= 0:
            event.ignore()
            return
        super().wheelEvent(event)
        event.accept()

    def startDrag(self, supportedActions):
        cur = self.currentItem()
        if cur is not None:
            val = cur.data(0, Qt.ItemDataRole.UserRole)
            self._drag_src_idx = val if isinstance(val, int) else -1
        else:
            self._drag_src_idx = -1
        super().startDrag(supportedActions)

    def dragEnterEvent(self, event):
        if event.source() is self:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if event.source() is self:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        if event.source() is not self or self._drag_src_idx < 0:
            event.ignore()
            return
        src_idx = self._drag_src_idx
        self._drag_src_idx = -1
        target_item = self.itemAt(event.position().toPoint())
        dst_idx: int | None = None
        if target_item is not None:
            pos = self.dropIndicatorPosition()
            if pos == QAbstractItemView.DropIndicatorPosition.OnItem:
                val = target_item.data(0, Qt.ItemDataRole.UserRole)
                if isinstance(val, int):
                    dst_idx = val
            elif target_item.parent() is not None:
                val = target_item.parent().data(0, Qt.ItemDataRole.UserRole)
                if isinstance(val, int):
                    dst_idx = val
        event.acceptProposedAction()
        if self._on_item_dropped is not None:
            self._on_item_dropped(src_idx, dst_idx)


class NoWheelSlider(QSlider):
    def __init__(self, orientation=Qt.Orientation.Horizontal, parent=None):
        super().__init__(orientation, parent)
        self._track_dragging = False
        self._lerp_start = 0
        self._lerp_target = 0
        self._lerp_clock = QElapsedTimer()
        self._lerp_timer = QTimer(self)
        self._lerp_timer.setInterval(10)
        self._lerp_timer.timeout.connect(self._step_lerp)

    def wheelEvent(self, event):
        event.ignore()

    def _stop_lerp(self):
        if self._lerp_timer.isActive():
            self._lerp_timer.stop()

    def setValue(self, val: int):
        self._stop_lerp()
        super().setValue(val)

    def _step_lerp(self):
        t = min(1.0, self._lerp_clock.elapsed() / 75.0)
        eased = 1.0 - (1.0 - t) ** 3
        val = round(self._lerp_start + (self._lerp_target - self._lerp_start) * eased)
        super().setValue(val)
        if t >= 1.0:
            super().setValue(self._lerp_target)
            self._lerp_timer.stop()

    def _lerp_to(self, target: int):
        target = max(self.minimum(), min(self.maximum(), target))
        if self.value() == target:
            self._stop_lerp()
            return
        self._lerp_start = self.value()
        self._lerp_target = target
        self._lerp_clock.restart()
        if not self._lerp_timer.isActive():
            self._lerp_timer.start()

    def _value_at_pos(self, pos) -> int:
        opt = QStyleOptionSlider()
        self.initStyleOption(opt)
        groove = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, opt, QStyle.SubControl.SC_SliderGroove, self)
        handle = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, opt, QStyle.SubControl.SC_SliderHandle, self)
        if self.orientation() == Qt.Orientation.Horizontal:
            span = max(1, groove.width() - handle.width())
            offset = pos.x() - (groove.x() + handle.width() // 2)
        else:
            span = max(1, groove.height() - handle.height())
            offset = pos.y() - (groove.y() + handle.height() // 2)
        return QStyle.sliderValueFromPosition(
            self.minimum(),
            self.maximum(),
            offset,
            span,
            opt.upsideDown,
        )

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            opt = QStyleOptionSlider()
            self.initStyleOption(opt)
            handle = self.style().subControlRect(QStyle.ComplexControl.CC_Slider, opt, QStyle.SubControl.SC_SliderHandle, self)
            if not handle.contains(event.pos()):
                self._track_dragging = True
                self.setSliderDown(True)
                self._lerp_to(self._value_at_pos(event.pos()))
                event.accept()
                return
        self._stop_lerp()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._track_dragging:
            self._stop_lerp()
            super().setValue(self._value_at_pos(event.pos()))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._track_dragging and event.button() == Qt.MouseButton.LeftButton:
            self._track_dragging = False
            self.setSliderDown(False)
            event.accept()
            return
        super().mouseReleaseEvent(event)


def make_slider_spin_control(
    spin: QAbstractSpinBox,
    parent=None,
    slider_min: float | None = None,
    slider_max: float | None = None,
) -> QWidget:
    # wraps SpinBox/DoubleSpinBox with an optional synced QSlider + percentage/value readout
    box = QWidget(parent)
    box.setProperty("_isSliderGroup", True)
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(8)

    is_float = isinstance(spin, QDoubleSpinBox)
    decimals = spin.decimals() if is_float else 0
    scale = 10 ** min(2, decimals) if is_float else 1
    eff_min = spin.minimum() if slider_min is None else slider_min
    eff_max = spin.maximum() if slider_max is None else slider_max
    s_min = round(eff_min * scale)
    s_max = round(eff_max * scale)
    if s_max - s_min > 50000:
        scale = 1
        s_min = int(eff_min)
        s_max = int(eff_max)

    slider = NoWheelSlider(Qt.Orientation.Horizontal, box)
    slider.setRange(s_min, max(s_min, s_max))
    slider.setValue(max(s_min, min(s_max, round(spin.value() * scale))))
    slider.setMinimumWidth(90)
    slider.setToolTip(f"Range: {spin.minimum():.{decimals}f} to {spin.maximum():.{decimals}f}" if is_float else f"Range: {spin.minimum()} to {spin.maximum()}")

    lbl = QLabel(f"{spin.value():.{decimals}f}" if is_float else f"{int(spin.value())}", box)
    lbl.setObjectName("sliderReadout")
    lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    lbl.setMinimumWidth(52)

    def _sync_from_spin(*_):
        val = spin.value()
        text = f"{val:.{decimals}f}" if is_float else f"{int(val)}"
        lbl.setText(text)
        target = max(s_min, min(s_max, round(val * scale)))
        if slider.value() != target:
            slider.blockSignals(True)
            slider.setValue(target)
            slider.blockSignals(False)

    def _on_slider_changed(ival):
        val = (ival / scale) if is_float else ival
        if spin.value() != val:
            spin.setValue(val)
        text = f"{spin.value():.{decimals}f}" if is_float else f"{int(spin.value())}"
        lbl.setText(text)

    spin.valueChanged.connect(_sync_from_spin)
    slider.valueChanged.connect(_on_slider_changed)

    lay.addWidget(slider, 3)
    lay.addWidget(spin, 1)
    lay.addWidget(lbl)

    box._slider = slider  # type: ignore[attr-defined]
    box._spin = spin      # type: ignore[attr-defined]
    box._readout = lbl    # type: ignore[attr-defined]
    box._sync = _sync_from_spin  # type: ignore[attr-defined]

    apply_input_mode_to_group(box, get_preferences().get("input_mode", "spinbox"))
    return box


def make_sublabel_pair(label_text: str, ctrl_widget: QWidget, sub_text: str = "") -> tuple[QWidget, QWidget, QLabel]:
    """Aligns field label to control's vertical center while hanging a tiny readout underneath."""
    lbl_wrap = QWidget()
    lbl_v = QVBoxLayout(lbl_wrap)
    lbl_v.setContentsMargins(0, 0, 0, 0)
    lbl_v.setSpacing(1)
    title_lbl = QLabel(label_text)
    title_lbl.setMinimumHeight(max(22, ctrl_widget.sizeHint().height()))
    title_lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    spacer = QLabel(" ")
    spacer.setStyleSheet("font-size: 10px;")
    lbl_v.addWidget(title_lbl)
    lbl_v.addWidget(spacer)

    ctrl_wrap = QWidget()
    ctrl_v = QVBoxLayout(ctrl_wrap)
    ctrl_v.setContentsMargins(0, 0, 0, 0)
    ctrl_v.setSpacing(1)
    sub_lbl = QLabel(sub_text)
    sub_lbl.setStyleSheet("font-size: 10px; color: #94a3b8; padding-left: 2px;")
    ctrl_v.addWidget(ctrl_widget)
    ctrl_v.addWidget(sub_lbl)
    return lbl_wrap, ctrl_wrap, sub_lbl


def apply_input_mode_to_group(group: QWidget, mode: str) -> None:
    slider = getattr(group, "_slider", None)
    spin = getattr(group, "_spin", None)
    lbl = getattr(group, "_readout", None)
    sync_fn = getattr(group, "_sync", None)
    if callable(sync_fn):
        sync_fn()
    if slider is None or spin is None or lbl is None:
        return
    if mode == "slider":
        slider.setVisible(True)
        spin.setVisible(False)
        lbl.setVisible(True)
    elif mode == "both":
        slider.setVisible(True)
        spin.setVisible(True)
        spin.setMaximumWidth(84)
        spin.setMinimumWidth(64)
        lbl.setVisible(False)
    else:
        slider.setVisible(False)
        spin.setMaximumWidth(16777215)
        spin.setMinimumWidth(0)
        spin.setVisible(True)
        lbl.setVisible(False)


def sync_slider_groups(root: QWidget) -> None:
    for child in root.findChildren(QWidget):
        if child.property("_isSliderGroup"):
            sync_fn = getattr(child, "_sync", None)
            if callable(sync_fn):
                sync_fn()


def apply_input_mode_to_widget(root: QWidget, mode: str) -> None:
    for child in root.findChildren(QWidget):
        if child.property("_isSliderGroup"):
            apply_input_mode_to_group(child, mode)


class _ResponsiveHeaderController(QObject):
    # stretches flex cols proportionally on resize/maximize while staying user-resizable (non-persistent)

    def __init__(self, view, header: QHeaderView, default_widths: tuple[int, ...], flex_cols: tuple[int, ...]):
        super().__init__(view)
        self.view = view
        self.header = header
        self.default_widths = default_widths
        self.flex_cols = flex_cols
        self._last_vp_w = 0
        self._applying = False
        view.viewport().installEventFilter(self)

    def _fit_to_width(self, vp_w: int):
        if vp_w <= 80 or self._applying:
            return
        n = len(self.default_widths)
        widths = [self.header.sectionSize(c) for c in range(n)]
        total = sum(widths)
        delta = vp_w - total
        should_adjust = delta > 0 or (delta < 0 and total == self._last_vp_w)
        if should_adjust and self.flex_cols:
            self._applying = True
            try:
                per = delta / len(self.flex_cols)
                rem = delta
                for i, col in enumerate(self.flex_cols):
                    add = rem if i == len(self.flex_cols) - 1 else round(per)
                    rem -= add
                    min_w = min(80, self.default_widths[col])
                    new_w = max(min_w, widths[col] + add)
                    self.header.resizeSection(col, new_w)
            finally:
                self._applying = False
        self._last_vp_w = vp_w

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Resize and obj is self.view.viewport():
            self._fit_to_width(obj.width())
        return False


def enable_responsive_columns(view, default_widths: tuple[int, ...], flex_cols: tuple[int, ...]) -> None:
    header = view.header() if isinstance(view, QTreeWidget) else view.horizontalHeader()
    header.setStretchLastSection(False)
    for col_i, width in enumerate(default_widths):
        header.setSectionResizeMode(col_i, QHeaderView.ResizeMode.Interactive)
        header.resizeSection(col_i, width)
    ctrl = _ResponsiveHeaderController(view, header, default_widths, flex_cols)
    view._resp_header = ctrl  # type: ignore[attr-defined]
    if view.viewport().width() > 80:
        ctrl._fit_to_width(view.viewport().width())


