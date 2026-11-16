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
    QMessageBox,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QBrush

from core.constants import safe_int, safe_float, safe_bool, parse_dynamic_value
from core.recipe_db import RECIPES
from core.liquid_colors import LIQUID_COLORS
from gui.widgets import (
    get_item_icon,
    get_liquid_icon,
    attach_three_state_sorting,
    float_spin,
    NoWheelComboBox,
    enable_smooth_scrolling,
)


class RunTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = None
        self._last_data_ref = None
        self._is_updating = False
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        rec_box = QGroupBox("Unlocked Recipes")
        rec_layout = QVBoxLayout(rec_box)
        rec_layout.setSpacing(8)

        rec_bar = QHBoxLayout()
        self.combo_rec_cat = NoWheelComboBox()
        self.combo_rec_cat.addItems(["All Categories", "Materials", "Tools", "Medicine", "Utilities", "Food", "Modded"])
        self.combo_rec_cat.currentIndexChanged.connect(self._filter_recipes)
        rec_bar.addWidget(self.combo_rec_cat)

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
        self.table_recipes.setHorizontalHeaderLabels(["Idx", "Recipe", "Category", "INT", "Unlocked", "Saved INT"])
        hdr_tips = [
            "Recipe index in savedRecipeData.saved",
            "Result item or liquid ID",
            "Recipe category",
            "Base INT skill requirement",
            "hasMadeBefore (Item1 in savedRecipeData)",
            "Saved INT requirement (Item2 in savedRecipeData)",
        ]
        for col_i, tip in enumerate(hdr_tips):
            self.table_recipes.horizontalHeaderItem(col_i).setToolTip(tip)

        self.table_recipes.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table_recipes.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table_recipes.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table_recipes.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table_recipes.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table_recipes.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.table_recipes.verticalHeader().setVisible(False)
        self.table_recipes.cellChanged.connect(self._on_recipe_cell_changed)
        self._recipe_sorter = attach_three_state_sorting(self.table_recipes, default_col=0)
        enable_smooth_scrolling(self.table_recipes)
        rec_layout.addWidget(self.table_recipes)

        splitter.addWidget(rec_box)

        set_box = QGroupBox("Run Settings")
        set_layout = QVBoxLayout(set_box)
        set_layout.setSpacing(8)

        mult_bar = QHBoxLayout()
        mult_bar.addWidget(QLabel("Loot Rarity Mult:"))
        self.spin_loot_rarity = float_spin(0.0, 100.0, decimals=2, step=0.1)
        self.spin_loot_rarity.valueChanged.connect(self._on_mult_changed)
        mult_bar.addWidget(self.spin_loot_rarity, 1)

        mult_bar.addWidget(QLabel("Trap Rarity Mult:"))
        self.spin_trap_rarity = float_spin(0.0, 100.0, decimals=2, step=0.1)
        self.spin_trap_rarity.valueChanged.connect(self._on_mult_changed)
        mult_bar.addWidget(self.spin_trap_rarity, 1)
        set_layout.addLayout(mult_bar)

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
        self._setting_sorter = attach_three_state_sorting(
            self.table_settings, default_col=0, on_reset=self._populate_settings
        )
        enable_smooth_scrolling(self.table_settings)
        set_layout.addWidget(self.table_settings)

        splitter.addWidget(set_box)
        splitter.setSizes([700, 440])
        layout.addWidget(splitter)

    def _on_mult_changed(self):
        if self._is_updating or not self.data:
            return
        self.data["lootRarity"] = self.spin_loot_rarity.value()
        self.data["trapRarity"] = self.spin_trap_rarity.value()

    def load_data(self, data: dict, force: bool = False):
        self.data = data
        self._is_updating = True
        self.spin_loot_rarity.setValue(safe_float(data.get("lootRarity"), 1.0, 0.0, 100.0))
        self.spin_trap_rarity.setValue(safe_float(data.get("trapRarity"), 1.0, 0.0, 100.0))
        self._is_updating = False

        if not force and data is self._last_data_ref and self.table_recipes.rowCount() > 0:
            self._populate_settings()
            return
        self._last_data_ref = data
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
        self.table_recipes.blockSignals(True)
        self.table_recipes.setUpdatesEnabled(False)
        try:
            saved = self._get_saved_recipes()
            count = max(len(saved), len(RECIPES)) if saved else len(RECIPES)
            self.table_recipes.setRowCount(count)

            for row in range(count):
                if row < len(RECIPES):
                    rid, cat, req_int = RECIPES[row]
                    tip = ""
                else:
                    rid = f"Extra Recipe #{row} (Modded - unnamed in .sv)"
                    cat = "Modded"
                    req_int = 0
                    tip = ".sv only stores (unlocked, INT) by index; mod recipe names live in the mod DLL"

                entry = saved[row] if row < len(saved) and isinstance(saved[row], dict) else {"Item1": False, "Item2": 0}
                unlocked = safe_bool(entry.get("Item1"), False)
                saved_int = safe_int(entry.get("Item2"), 0, 0, 999)

                idx_item = QTableWidgetItem()
                idx_item.setData(Qt.ItemDataRole.DisplayRole, row)
                idx_item.setData(Qt.ItemDataRole.UserRole, row)
                idx_item.setFlags(idx_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table_recipes.setItem(row, 0, idx_item)

                name_item = QTableWidgetItem(rid)
                icon = get_liquid_icon(rid) if rid.lower() in LIQUID_COLORS else get_item_icon(rid)
                if icon.isNull() and row < len(RECIPES):
                    icon = get_item_icon(rid)
                if not icon.isNull():
                    name_item.setIcon(icon)
                if tip:
                    name_item.setToolTip(tip)
                name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table_recipes.setItem(row, 1, name_item)

                cat_item = QTableWidgetItem(cat)
                cat_item.setFlags(cat_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table_recipes.setItem(row, 2, cat_item)

                int_item = QTableWidgetItem()
                int_item.setData(Qt.ItemDataRole.DisplayRole, req_int)
                int_item.setFlags(int_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table_recipes.setItem(row, 3, int_item)

                chk_item = QTableWidgetItem("Yes" if unlocked else "No")
                chk_item.setFlags((chk_item.flags() & ~Qt.ItemFlag.ItemIsEditable) | Qt.ItemFlag.ItemIsUserCheckable)
                chk_item.setCheckState(Qt.CheckState.Checked if unlocked else Qt.CheckState.Unchecked)
                chk_item.setForeground(QBrush(QColor("#34d399" if unlocked else "#94a3b8")))
                self.table_recipes.setItem(row, 4, chk_item)

                cnt_item = QTableWidgetItem()
                cnt_item.setData(Qt.ItemDataRole.DisplayRole, saved_int)
                self.table_recipes.setItem(row, 5, cnt_item)
        finally:
            self._recipe_sorter.apply()
            self.table_recipes.setUpdatesEnabled(True)
            self.table_recipes.blockSignals(False)
            self._is_updating = False
        self._filter_recipes()

    def _filter_recipes(self):
        q = self.txt_rec_search.text().strip().lower()
        cat_filter = self.combo_rec_cat.currentText()
        for row in range(self.table_recipes.rowCount()):
            rid = (self.table_recipes.item(row, 1).text() if self.table_recipes.item(row, 1) else "").lower()
            cat = self.table_recipes.item(row, 2).text() if self.table_recipes.item(row, 2) else ""
            match_text = not q or (q in rid or q in cat.lower())
            match_cat = (cat_filter == "All Categories") or (cat == cat_filter)
            self.table_recipes.setRowHidden(row, not (match_text and match_cat))

    def _ensure_recipe_len(self, idx: int) -> list[dict]:
        saved = self._get_saved_recipes()
        while len(saved) <= idx:
            saved.append({"Item1": False, "Item2": 0})
        return saved

    def _on_recipe_cell_changed(self, row: int, col: int):
        if self._is_updating or not self.data:
            return
        idx_item = self.table_recipes.item(row, 0)
        rec_idx = idx_item.data(Qt.ItemDataRole.UserRole) if idx_item else row
        if not isinstance(rec_idx, int):
            rec_idx = row

        saved = self._ensure_recipe_len(rec_idx)
        entry = saved[rec_idx]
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
                prev = safe_int(entry.get("Item2"), 0, 0, 999)
                val = safe_int(item.text().strip(), prev, 0, 999)
                entry["Item2"] = val
                self._is_updating = True
                item.setData(Qt.ItemDataRole.DisplayRole, val)
                self._is_updating = False

    def _set_all_recipes(self, unlocked: bool):
        if not self.data:
            return
        if self.isVisible():
            action = "Unlock All" if unlocked else "Lock All"
            ans = QMessageBox.question(
                self,
                f"{action} Recipes",
                f"Are you sure you want to set every recipe to {'Unlocked' if unlocked else 'Locked'}?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if ans != QMessageBox.StandardButton.Yes:
                return
        saved = self._ensure_recipe_len(max(0, self.table_recipes.rowCount() - 1))
        for entry in saved:
            if isinstance(entry, dict):
                entry["Item1"] = unlocked
        self._populate_recipes()

    def _populate_settings(self):
        self._is_updating = True
        self.table_settings.blockSignals(True)
        self.table_settings.setUpdatesEnabled(False)
        try:
            settings = (self.data.get("runSettings") or []) if self.data else []
            self.table_settings.setRowCount(len(settings))
            for row, entry in enumerate(settings):
                if not isinstance(entry, dict):
                    continue
                k = str(entry.get("Item1", ""))
                v = entry.get("Item2", "")

                k_item = QTableWidgetItem(k)
                k_item.setData(Qt.ItemDataRole.UserRole, row)
                k_item.setFlags(k_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table_settings.setItem(row, 0, k_item)
                self.table_settings.setItem(row, 1, QTableWidgetItem(str(v)))
        finally:
            if self._setting_sorter.sort_col >= 0:
                self._setting_sorter.apply()
            self.table_settings.setUpdatesEnabled(True)
            self.table_settings.blockSignals(False)
            self._is_updating = False

    def _on_setting_cell_changed(self, row: int, col: int):
        if self._is_updating or not self.data or col != 1:
            return
        settings = self.data.get("runSettings") or []
        k_item = self.table_settings.item(row, 0)
        s_idx = k_item.data(Qt.ItemDataRole.UserRole) if k_item else row
        if not isinstance(s_idx, int) or not (0 <= s_idx < len(settings)) or not isinstance(settings[s_idx], dict):
            return
        val_item = self.table_settings.item(row, 1)
        if not val_item:
            return
        prev = settings[s_idx].get("Item2")
        new_val = parse_dynamic_value(val_item.text(), prev)
        settings[s_idx]["Item2"] = new_val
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
        if row < 0:
            return
        k_item = self.table_settings.item(row, 0)
        s_idx = k_item.data(Qt.ItemDataRole.UserRole) if k_item else row
        settings = self.data.get("runSettings") or []
        if isinstance(s_idx, int) and 0 <= s_idx < len(settings):
            key_name = settings[s_idx].get("Item1", "")
            if self.isVisible():
                ans = QMessageBox.question(
                    self,
                    "Delete Run Setting",
                    f"Delete setting '{key_name}'?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if ans != QMessageBox.StandardButton.Yes:
                    return
            settings.pop(s_idx)
            self._populate_settings()
