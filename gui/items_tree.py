from PyQt6.QtWidgets import (
    QTreeWidgetItem,
    QTableWidget,
    QPushButton,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QStyle,
)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QColor, QIcon, QPainter

from core.constants import safe_float
from core.item_meta import LIQUID_IDS
from gui.widgets import (
    NoWheelComboBox,
    float_spin,
    get_liquid_icon,
    get_liquid_color,
    setup_searchable_combo,
)

ORPHAN_FILTER_TEXT = "Orphaned Items (Missing Container)"
LIQUID_STACK_ROLE = Qt.ItemDataRole.UserRole + 1
LIQUID_CAP_ROLE = Qt.ItemDataRole.UserRole + 2


class LiquidStackDelegate(QStyledItemDelegate):
    # renders multi-liquid stacks inline with droplets; vanilla colors from registry, mods hashed via MD5 > HSV

    def paint(self, painter: QPainter, option, index):
        stack = index.data(LIQUID_STACK_ROLE)
        if not isinstance(stack, list) or not stack:
            super().paint(painter, option, index)
            return

        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ""
        opt.icon = QIcon()
        style = opt.widget.style() if opt.widget else None
        if style:
            style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)

        painter.save()
        rect = option.rect.adjusted(6, 0, -6, 0)
        painter.setClipRect(rect)
        fm = painter.fontMetrics()
        is_sel = bool(opt.state & QStyle.StateFlag.State_Selected)
        base_color = opt.palette.highlightedText().color() if is_sel else QColor("#34d399")
        sep_color = opt.palette.highlightedText().color() if is_sel else QColor("#94a3b8")

        x = rect.left()
        y_base = rect.top() + (rect.height() + fm.ascent() - fm.descent()) // 2
        icon_y = rect.top() + (rect.height() - 16) // 2

        prefix = "Liquid: "
        painter.setPen(base_color)
        painter.drawText(x, y_base, prefix)
        x += fm.horizontalAdvance(prefix)

        cap = index.data(LIQUID_CAP_ROLE)
        single = len(stack) == 1
        for idx, (liq_id, amt) in enumerate(stack):
            if idx > 0:
                sep = ", "
                if x + fm.horizontalAdvance(sep) + 20 > rect.right():
                    painter.setPen(sep_color)
                    painter.drawText(x, y_base, "...")
                    break
                painter.setPen(sep_color)
                painter.drawText(x, y_base, sep)
                x += fm.horizontalAdvance(sep)

            amt_str = f"{amt:.1f} / {cap:.0f} ml" if (single and cap and cap > 0) else (f"{amt:.1f}" if single else f"{amt:.0f}")
            label = f"{liq_id} ({amt_str})" if single else f"{liq_id} {amt_str}"
            needed = 19 + fm.horizontalAdvance(label)
            if idx > 0 and x + needed + 14 > rect.right():
                painter.setPen(sep_color)
                painter.drawText(x, y_base, "...")
                break

            licon = get_liquid_icon(liq_id)
            if not licon.isNull():
                painter.drawPixmap(x, icon_y, licon.pixmap(16, 16))
                x += 19

            if is_sel:
                painter.setPen(opt.palette.highlightedText().color())
            else:
                r, g, b = get_liquid_color(liq_id)
                # Mix toward white for dark-theme readability
                painter.setPen(QColor(min(255, (r + 180) // 2), min(255, (g + 180) // 2), min(255, (b + 180) // 2)))
            painter.drawText(x, y_base, label)
            x += fm.horizontalAdvance(label)

        painter.restore()


class _InventoryTreeItem(QTreeWidgetItem):
    # keeps numeric columns (Idx, Weight, Slot) sorting as numbers instead of lex strings

    def __lt__(self, other: QTreeWidgetItem) -> bool:
        tree = self.treeWidget()
        col = tree.sortColumn() if tree else 0
        if col in (0, 4, 5):
            a = self.data(col, Qt.ItemDataRole.UserRole)
            b = other.data(col, Qt.ItemDataRole.UserRole)
            if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                return a < b
        return self.text(col).lower() < other.text(col).lower()


def populate_liquid_table(table: QTableWidget, stack: list[dict], cap: float, on_edit, on_delete):
    table.blockSignals(True)
    table.setRowCount(len(stack))
    max_amt = max([100000.0, cap] + [safe_float(s.get("amount"), 0.0, 0.0) for s in stack])

    for s_idx, layer in enumerate(stack):
        combo = NoWheelComboBox()
        combo.setIconSize(QSize(16, 16))
        combo.setMinimumWidth(160)
        combo.view().setMinimumWidth(230)
        setup_searchable_combo(combo, LIQUID_IDS, get_liquid_icon)
        combo.setToolTip("Select a liquid, type to filter, or enter a custom modded liquid ID")
        liq_id = str(layer.get("liquidId") or "").strip()
        idx = combo.findText(liq_id)
        if idx >= 0:
            combo.setCurrentIndex(idx)
        elif liq_id:
            combo.addItem(get_liquid_icon(liq_id), liq_id)
            combo.setCurrentIndex(combo.count() - 1)
        combo.currentIndexChanged.connect(lambda _, r=s_idx: on_edit(r))
        if combo.lineEdit():
            def _on_liq_text_finished(r=s_idx, c=combo):
                txt = c.currentText().strip()
                if txt and c.findText(txt) < 0:
                    c.blockSignals(True)
                    c.addItem(get_liquid_icon(txt), txt)
                    c.setCurrentIndex(c.count() - 1)
                    c.blockSignals(False)
                on_edit(r)
            combo.lineEdit().editingFinished.connect(_on_liq_text_finished)
        table.setCellWidget(s_idx, 0, combo)

        spin = float_spin(0.0, max_amt)
        spin.setValue(safe_float(layer.get("amount"), 0.0, 0.0, max_amt))
        spin.valueChanged.connect(lambda _, r=s_idx: on_edit(r))
        table.setCellWidget(s_idx, 1, spin)

        btn_del = QPushButton("Remove")
        btn_del.setStyleSheet("color: #f87171; font-weight: 600; padding: 2px 6px;")
        btn_del.clicked.connect(lambda _, r=s_idx: on_delete(r))
        table.setCellWidget(s_idx, 2, btn_del)

    table.setMinimumHeight(min(240, max(96, 32 + 30 * len(stack))))
    table.blockSignals(False)
