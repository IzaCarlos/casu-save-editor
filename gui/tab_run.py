from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGroupBox,
    QTableWidget,
    QTableWidgetItem,
    QPushButton,
    QHeaderView,
    QLineEdit,
    QLabel,
    QSplitter,
    QInputDialog,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QBrush

from core.constants import safe_int, safe_bool, parse_dynamic_value
from core.recipe_db import RECIPES
from gui.widgets import get_item_icon


class RunTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = None
        self._is_updating = False
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left: Unlocked Recipes
        rec_box = QGroupBox("Unlocked Recipes")
        rec_layout = QVBoxLayout(rec_box)
        rec_layout.setSpacing(8)

        rec_bar = QHBoxLayout()
        self.txt_rec_search = QLineEdit()
        self.txt_rec_search.setPlaceholderText("Filter recipes...")
        self.txt_rec_search.setClearButtonEnabled(True)
        self.txt_rec_search.textChanged.connect(self._filter_recipes)
        rec_bar.addWidget(self.txt_rec_search, 1)

        self.btn_unlock_all = QPushButton("Unlock All")
        self.btn_unlock_all.clicked.connect(lambda: self._set_all_recipes(True))
        rec_bar.addWidget(self.btn_unlock_all)

        self.btn_lock_all = QPushButton("Lock All")
        self.btn_lock_all.clicked.connect(lambda: self._set_all_recipes(False))
        rec_bar.addWidget(self.btn_lock_all)
        rec_layout.addLayout(rec_bar)

        self.table_recipes = QTableWidget()
        self.table_recipes.setColumnCount(6)
        self.table_recipes.setHorizontalHeaderLabels(["Idx", "Recipe", "Category", "INT", "Unlocked", "Crafted"])
        self.table_recipes.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table_recipes.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table_recipes.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table_recipes.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table_recipes.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table_recipes.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.table_recipes.verticalHeader().setVisible(False)
        self.table_recipes.cellChanged.connect(self._on_recipe_cell_changed)
        rec_layout.addWidget(self.table_recipes)

        splitter.addWidget(rec_box)

        # Right: Run Settings
        set_box = QGroupBox("Run Settings")
        set_layout = QVBoxLayout(set_box)
        set_layout.setSpacing(8)

        set_bar = QHBoxLayout()
        self.btn_add_setting = QPushButton("Add Setting")
        self.btn_add_setting.clicked.connect(self._on_add_setting)
        set_bar.addWidget(self.btn_add_setting)

        self.btn_del_setting = QPushButton("Delete Setting")
        self.btn_del_setting.clicked.connect(self._on_del_setting)
        set_bar.addWidget(self.btn_del_setting)
        set_bar.addStretch()
        set_layout.addLayout(set_bar)

        self.table_settings = QTableWidget()
        self.table_settings.setColumnCount(2)
        self.table_settings.setHorizontalHeaderLabels(["Setting", "Value"])
        self.table_settings.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table_settings.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table_settings.verticalHeader().setVisible(False)
        self.table_settings.cellChanged.connect(self._on_setting_cell_changed)
        set_layout.addWidget(self.table_settings)

        splitter.addWidget(set_box)
        splitter.setSizes([680, 460])
        layout.addWidget(splitter)

    def load_data(self, data: dict):
        self.data = data
        self._populate_recipes()
        self._populate_settings()

    def _get_saved_recipes(self) -> list[dict]:
        if not self.data:
            return []
        rec_data = self.data.get("savedRecipeData")
        if not isinstance(rec_data, dict):
            rec_data = {"saved": []}
            self.data["savedRecipeData"] = rec_data
        saved = rec_data.get("saved")
        if not isinstance(saved, list):
            saved = []
            rec_data["saved"] = saved
        return saved

    def _populate_recipes(self):
        self._is_updating = True
        saved = self._get_saved_recipes()
        count = max(len(saved), len(RECIPES)) if saved else len(RECIPES)
        self.table_recipes.setRowCount(count)

        for row in range(count):
            if row < len(RECIPES):
                rid, cat, req_int = RECIPES[row]
            else:
                rid, cat, req_int = f"recipe_{row}", "Modded", 0

            entry = saved[row] if row < len(saved) and isinstance(saved[row], dict) else {"Item1": False, "Item2": 0}
            unlocked = safe_bool(entry.get("Item1"), False)
            crafted = safe_int(entry.get("Item2"), 0, 0, 999999)

            idx_item = QTableWidgetItem(str(row))
            idx_item.setFlags(idx_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table_recipes.setItem(row, 0, idx_item)

            name_item = QTableWidgetItem(rid)
            icon = get_item_icon(rid)
            if not icon.isNull():
                name_item.setIcon(icon)
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table_recipes.setItem(row, 1, name_item)

            cat_item = QTableWidgetItem(cat)
            cat_item.setFlags(cat_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table_recipes.setItem(row, 2, cat_item)

            int_item = QTableWidgetItem(str(req_int))
            int_item.setFlags(int_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table_recipes.setItem(row, 3, int_item)

            chk_item = QTableWidgetItem("Yes" if unlocked else "No")
            chk_item.setFlags((chk_item.flags() & ~Qt.ItemFlag.ItemIsEditable) | Qt.ItemFlag.ItemIsUserCheckable)
            chk_item.setCheckState(Qt.CheckState.Checked if unlocked else Qt.CheckState.Unchecked)
            chk_item.setForeground(QBrush(QColor("#34d399" if unlocked else "#94a3b8")))
            self.table_recipes.setItem(row, 4, chk_item)

            cnt_item = QTableWidgetItem(str(crafted))
            self.table_recipes.setItem(row, 5, cnt_item)

        self._is_updating = False
        self._filter_recipes()

    def _filter_recipes(self):
        q = self.txt_rec_search.text().strip().lower()
        for row in range(self.table_recipes.rowCount()):
            rid = (self.table_recipes.item(row, 1).text() if self.table_recipes.item(row, 1) else "").lower()
            cat = (self.table_recipes.item(row, 2).text() if self.table_recipes.item(row, 2) else "").lower()
            self.table_recipes.setRowHidden(row, bool(q) and (q not in rid and q not in cat))

    def _ensure_recipe_len(self, row: int) -> list[dict]:
        saved = self._get_saved_recipes()
        while len(saved) <= row:
            saved.append({"Item1": False, "Item2": 0})
        return saved

    def _on_recipe_cell_changed(self, row: int, col: int):
        if self._is_updating or not self.data:
            return
        saved = self._ensure_recipe_len(row)
        entry = saved[row]
        if col == 4:
            item = self.table_recipes.item(row, 4)
            if item:
                unlocked = (item.checkState() == Qt.CheckState.Checked)
                entry["Item1"] = unlocked
                self._is_updating = True
                item.setText("Yes" if unlocked else "No")
                item.setForeground(QBrush(QColor("#34d399" if unlocked else "#94a3b8")))
                self._is_updating = False
        elif col == 5:
            item = self.table_recipes.item(row, 5)
            if item:
                prev = safe_int(entry.get("Item2"), 0, 0, 999999)
                val = safe_int(item.text().strip(), prev, 0, 999999)
                entry["Item2"] = val
                if str(val) != item.text().strip():
                    self._is_updating = True
                    item.setText(str(val))
                    self._is_updating = False

    def _set_all_recipes(self, unlocked: bool):
        if not self.data:
            return
        saved = self._ensure_recipe_len(max(0, self.table_recipes.rowCount() - 1))
        for entry in saved:
            if isinstance(entry, dict):
                entry["Item1"] = unlocked
        self._populate_recipes()

    def _populate_settings(self):
        self._is_updating = True
        settings = (self.data.get("runSettings") or []) if self.data else []
        self.table_settings.setRowCount(len(settings))
        for row, entry in enumerate(settings):
            if not isinstance(entry, dict):
                continue
            k = str(entry.get("Item1", ""))
            v = entry.get("Item2", "")

            k_item = QTableWidgetItem(k)
            k_item.setFlags(k_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table_settings.setItem(row, 0, k_item)
            self.table_settings.setItem(row, 1, QTableWidgetItem(str(v)))
        self._is_updating = False

    def _on_setting_cell_changed(self, row: int, col: int):
        if self._is_updating or not self.data or col != 1:
            return
        settings = self.data.get("runSettings") or []
        if not (0 <= row < len(settings)) or not isinstance(settings[row], dict):
            return
        val_item = self.table_settings.item(row, 1)
        if not val_item:
            return
        prev = settings[row].get("Item2")
        new_val = parse_dynamic_value(val_item.text(), prev)
        settings[row]["Item2"] = new_val
        if str(new_val) != val_item.text().strip():
            self._is_updating = True
            val_item.setText(str(new_val))
            self._is_updating = False

    def _on_add_setting(self):
        if not self.data:
            return
        key, ok = QInputDialog.getText(self, "Add Run Setting", "Setting Key:")
        if not ok or not key.strip():
            return
        val, ok = QInputDialog.getText(self, "Add Run Setting", f"Value for '{key.strip()}':")
        if not ok:
            return
        settings = self.data.setdefault("runSettings", [])
        settings.append({"Item1": key.strip(), "Item2": parse_dynamic_value(val)})
        self._populate_settings()

    def _on_del_setting(self):
        if not self.data:
            return
        row = self.table_settings.currentRow()
        settings = self.data.get("runSettings") or []
        if 0 <= row < len(settings):
            settings.pop(row)
            self._populate_settings()
