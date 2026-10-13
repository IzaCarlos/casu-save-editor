from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QTableWidget,
    QTableWidgetItem,
    QPushButton,
    QLineEdit,
    QLabel,
    QComboBox,
    QDoubleSpinBox,
    QSpinBox,
    QHeaderView,
    QCompleter,
    QMessageBox,
)
from PyQt6.QtCore import Qt
from core.item_db import ITEM_IDS
from core.modifier import repair_all_items, add_item, remove_item


class ItemsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = None
        self._is_updating = False
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        # Top control bar
        top_bar = QHBoxLayout()

        top_bar.addWidget(QLabel("Search:"))
        self.txt_filter = QLineEdit()
        self.txt_filter.setPlaceholderText("Filter items by ID or Label...")
        self.txt_filter.textChanged.connect(self._apply_filter)
        top_bar.addWidget(self.txt_filter)

        self.btn_repair_all = QPushButton("Repair All (100%)")
        self.btn_repair_all.clicked.connect(self._on_repair_all)
        top_bar.addWidget(self.btn_repair_all)

        self.btn_dup = QPushButton("Duplicate Selected")
        self.btn_dup.clicked.connect(self._on_duplicate)
        top_bar.addWidget(self.btn_dup)

        self.btn_del = QPushButton("Delete Selected")
        self.btn_del.clicked.connect(self._on_delete)
        top_bar.addWidget(self.btn_del)

        layout.addLayout(top_bar)

        # Items Table
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "Index", "Item ID", "Condition (%)", "Slot", "Wear Slot", "Label", "Favourited"
        ])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.cellChanged.connect(self._on_cell_changed)
        layout.addWidget(self.table)

        # Add Item Bar
        add_bar = QHBoxLayout()
        add_bar.addWidget(QLabel("Spawn Item:"))

        self.combo_item = QComboBox()
        self.combo_item.setEditable(True)
        self.combo_item.addItems(ITEM_IDS)
        completer = QCompleter(ITEM_IDS, self)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.combo_item.setCompleter(completer)
        add_bar.addWidget(self.combo_item, 2)

        add_bar.addWidget(QLabel("Condition (%):"))
        self.spin_cond = QDoubleSpinBox()
        self.spin_cond.setRange(0.0, 100.0)
        self.spin_cond.setValue(100.0)
        add_bar.addWidget(self.spin_cond)

        add_bar.addWidget(QLabel("Slot:"))
        self.spin_slot = QSpinBox()
        self.spin_slot.setRange(-1, 99)
        self.spin_slot.setValue(0)
        add_bar.addWidget(self.spin_slot)

        self.btn_add = QPushButton("Add to Inventory")
        self.btn_add.clicked.connect(self._on_add_item)
        add_bar.addWidget(self.btn_add)

        layout.addLayout(add_bar)

    def load_data(self, data: dict):
        self.data = data
        self.populate_table()

    def populate_table(self):
        if not self.data:
            return

        self._is_updating = True
        items = self.data.get("items", [])
        self.table.setRowCount(len(items))

        filter_text = self.txt_filter.text().strip().lower()

        for row, item in enumerate(items):
            item_id = str(item.get("id", ""))
            label = str(item.get("label", ""))

            matches = not filter_text or (filter_text in item_id.lower() or filter_text in label.lower())
            self.table.setRowHidden(row, not matches)

            # Col 0: Index (read only)
            idx_item = QTableWidgetItem(str(row))
            idx_item.setFlags(idx_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 0, idx_item)

            # Col 1: ID
            self.table.setItem(row, 1, QTableWidgetItem(item_id))

            # Col 2: Condition
            cond_val = float(item.get("condition", 1.0)) * 100.0
            self.table.setItem(row, 2, QTableWidgetItem(f"{cond_val:.1f}"))

            # Col 3: Slot
            self.table.setItem(row, 3, QTableWidgetItem(str(item.get("slot", 0))))

            # Col 4: Wear Slot
            wear = item.get("wearSlot")
            self.table.setItem(row, 4, QTableWidgetItem(str(wear if wear is not None else "")))

            # Col 5: Label
            self.table.setItem(row, 5, QTableWidgetItem(label))

            # Col 6: Favourited
            fav = "Yes" if item.get("favourited") else "No"
            self.table.setItem(row, 6, QTableWidgetItem(fav))

        self._is_updating = False

    def _apply_filter(self):
        if not self.data:
            return
        filter_text = self.txt_filter.text().strip().lower()
        items = self.data.get("items", [])
        for row, item in enumerate(items):
            item_id = str(item.get("id", "")).lower()
            label = str(item.get("label", "")).lower()
            matches = not filter_text or (filter_text in item_id or filter_text in label)
            self.table.setRowHidden(row, not matches)

    def _on_cell_changed(self, row, col):
        if self._is_updating or not self.data:
            return

        items = self.data.get("items", [])
        if row >= len(items):
            return

        item = items[row]
        text = self.table.item(row, col).text().strip()

        try:
            if col == 1:  # ID
                item["id"] = text
            elif col == 2:  # Condition
                item["condition"] = max(0.0, min(1.0, float(text) / 100.0))
            elif col == 3:  # Slot
                item["slot"] = int(text)
            elif col == 4:  # Wear slot
                item["wearSlot"] = text if text else None
            elif col == 5:  # Label
                item["label"] = text
            elif col == 6:  # Favourited
                item["favourited"] = text.lower() in ("yes", "true", "1")
        except ValueError:
            pass

    def _on_repair_all(self):
        if not self.data:
            return
        repair_all_items(self.data)
        self.populate_table()

    def _on_add_item(self):
        if not self.data:
            return
        item_id = self.combo_item.currentText().strip()
        if not item_id:
            return
        cond = self.spin_cond.value() / 100.0
        slot = self.spin_slot.value()
        add_item(self.data, item_id, condition=cond, slot=slot)
        self.populate_table()

    def _on_duplicate(self):
        if not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        if 0 <= row < len(items):
            orig = items[row]
            add_item(
                self.data,
                item_id=orig.get("id", "splint"),
                condition=orig.get("condition", 1.0),
                slot=orig.get("slot", 0),
                wear_slot=orig.get("wearSlot"),
                label=orig.get("label", ""),
                swatch=orig.get("swatch", 0),
            )
            self.populate_table()

    def _on_delete(self):
        if not self.data:
            return
        row = self.table.currentRow()
        if row >= 0:
            remove_item(self.data, row)
            self.populate_table()
