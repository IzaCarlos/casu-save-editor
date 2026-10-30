from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QTableWidget,
    QTableWidgetItem,
    QPushButton,
    QHeaderView,
    QGroupBox,
    QComboBox,
    QLabel,
    QCheckBox,
    QDoubleSpinBox,
    QSpinBox,
    QLineEdit,
    QSplitter,
    QInputDialog,
    QScrollArea,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QBrush

from core.constants import LIMB_NAMES
from core.modifier import heal_limbs, set_limb_prosthetic

KNOWN_LIMB_FIELDS = {
    "skinHealth", "muscleHealth", "dislocated", "broken", "splinted",
    "infected", "infectionAmount", "pain", "bleedAmount", "dislocationTimer",
    "boneHealTimer", "blockedBleeding", "shrapnel", "furBloodAmount",
    "disinfectionTime", "bandageSlowAmount", "skinHealAmount", "dismembered",
    "prostheticInfo"
}


class LimbsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = None
        self._is_updating = False
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        # Quick action buttons bar
        top_bar = QHBoxLayout()
        top_bar.setSpacing(8)

        self.btn_fix_all = QPushButton("✚ Heal All Limbs")
        self.btn_fix_all.setStyleSheet("font-weight: bold; padding: 6px 14px; background-color: #00695c; color: white;")
        self.btn_fix_all.clicked.connect(self._on_fix_all)
        top_bar.addWidget(self.btn_fix_all)

        self.btn_prosthetic_dismembered = QPushButton("🦾 Steel Prosthetics to Dismembered")
        self.btn_prosthetic_dismembered.clicked.connect(self._on_attach_all_prosthetics)
        top_bar.addWidget(self.btn_prosthetic_dismembered)

        self.btn_remove_prosthetics = QPushButton("Remove All Prosthetics")
        self.btn_remove_prosthetics.clicked.connect(self._on_remove_all_prosthetics)
        top_bar.addWidget(self.btn_remove_prosthetics)

        top_bar.addStretch()
        layout.addLayout(top_bar)

        # Splitter: Left = Table, Right = Detailed Limb Inspector
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # --- Left: Master Table ---
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)

        self.table = QTableWidget()
        self.table.setColumnCount(10)
        self.table.setHorizontalHeaderLabels([
            "Limb", "Skin HP", "Muscle HP", "Broken", "Dislocated", "Bleed", "Pain", "Dismembered", "Prosthetic", "Shrapnel"
        ])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.cellChanged.connect(self._on_cell_changed)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        left_layout.addWidget(self.table)
        splitter.addWidget(left_widget)

        # --- Right: Detailed Inspector Panel ---
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_container = QWidget()
        right_layout = QVBoxLayout(right_container)
        right_layout.setContentsMargins(8, 0, 8, 8)
        right_layout.setSpacing(10)

        self.inspect_box = QGroupBox("Selected Limb Inspector")
        ins_box_layout = QVBoxLayout(self.inspect_box)
        ins_box_layout.setSpacing(8)

        # Selected Header
        header_row = QHBoxLayout()
        self.lbl_selected_limb = QLabel("- Select a limb in table -")
        self.lbl_selected_limb.setStyleSheet("font-weight: bold; font-size: 14px; color: #50fa7b;")
        header_row.addWidget(self.lbl_selected_limb)
        header_row.addStretch()

        self.btn_heal_selected_limb = QPushButton("Heal This Limb")
        self.btn_heal_selected_limb.setStyleSheet("font-weight: bold; background-color: #00695c; color: white;")
        self.btn_heal_selected_limb.clicked.connect(self._on_heal_selected_limb)
        header_row.addWidget(self.btn_heal_selected_limb)
        ins_box_layout.addLayout(header_row)

        # Health & Muscle
        health_grid = QGridLayout()
        health_grid.addWidget(QLabel("Skin Health:"), 0, 0)
        self.spin_skin = QDoubleSpinBox()
        self.spin_skin.setRange(0.0, 100.0)
        self.spin_skin.setDecimals(1)
        self.spin_skin.valueChanged.connect(self._on_inspector_stat_changed)
        health_grid.addWidget(self.spin_skin, 0, 1)

        health_grid.addWidget(QLabel("Muscle Health:"), 0, 2)
        self.spin_muscle = QDoubleSpinBox()
        self.spin_muscle.setRange(0.0, 100.0)
        self.spin_muscle.setDecimals(1)
        self.spin_muscle.valueChanged.connect(self._on_inspector_stat_changed)
        health_grid.addWidget(self.spin_muscle, 0, 3)

        health_grid.addWidget(QLabel("Bleed Amount:"), 1, 0)
        self.spin_bleed = QDoubleSpinBox()
        self.spin_bleed.setRange(0.0, 100.0)
        self.spin_bleed.setDecimals(1)
        self.spin_bleed.valueChanged.connect(self._on_inspector_stat_changed)
        health_grid.addWidget(self.spin_bleed, 1, 1)

        health_grid.addWidget(QLabel("Pain:"), 1, 2)
        self.spin_pain = QDoubleSpinBox()
        self.spin_pain.setRange(0.0, 100.0)
        self.spin_pain.setDecimals(1)
        self.spin_pain.valueChanged.connect(self._on_inspector_stat_changed)
        health_grid.addWidget(self.spin_pain, 1, 3)

        health_grid.addWidget(QLabel("Shrapnel:"), 2, 0)
        self.spin_shrapnel = QSpinBox()
        self.spin_shrapnel.setRange(0, 99)
        self.spin_shrapnel.valueChanged.connect(self._on_inspector_stat_changed)
        health_grid.addWidget(self.spin_shrapnel, 2, 1)

        health_grid.addWidget(QLabel("Infection:"), 2, 2)
        self.spin_infection = QDoubleSpinBox()
        self.spin_infection.setRange(0.0, 100.0)
        self.spin_infection.setDecimals(1)
        self.spin_infection.valueChanged.connect(self._on_inspector_stat_changed)
        health_grid.addWidget(self.spin_infection, 2, 3)

        ins_box_layout.addLayout(health_grid)

        # Condition Checkboxes
        cond_box = QGroupBox("Conditions & Flags")
        cond_layout = QGridLayout(cond_box)
        self.chk_broken = QCheckBox("Broken Bone")
        self.chk_broken.stateChanged.connect(self._on_inspector_flag_changed)
        cond_layout.addWidget(self.chk_broken, 0, 0)

        self.chk_dislocated = QCheckBox("Dislocated")
        self.chk_dislocated.stateChanged.connect(self._on_inspector_flag_changed)
        cond_layout.addWidget(self.chk_dislocated, 0, 1)

        self.chk_dismembered = QCheckBox("Dismembered")
        self.chk_dismembered.stateChanged.connect(self._on_inspector_flag_changed)
        cond_layout.addWidget(self.chk_dismembered, 0, 2)

        self.chk_splinted = QCheckBox("Splinted")
        self.chk_splinted.stateChanged.connect(self._on_inspector_flag_changed)
        cond_layout.addWidget(self.chk_splinted, 1, 0)

        self.chk_infected = QCheckBox("Infected")
        self.chk_infected.stateChanged.connect(self._on_inspector_flag_changed)
        cond_layout.addWidget(self.chk_infected, 1, 1)

        self.chk_blocked_bleed = QCheckBox("Blocked Bleeding (Tourniquet)")
        self.chk_blocked_bleed.stateChanged.connect(self._on_inspector_flag_changed)
        cond_layout.addWidget(self.chk_blocked_bleed, 1, 2)

        ins_box_layout.addWidget(cond_box)

        # Prosthetic Setup
        pros_box = QGroupBox("Prosthetic Setup")
        pros_layout = QVBoxLayout(pros_box)

        p_row1 = QHBoxLayout()
        p_row1.addWidget(QLabel("Preset:"))
        self.combo_prosthetic = QComboBox()
        self.combo_prosthetic.addItems([
            "None / Natural Limb",
            "steelprosthesis (Steel Prosthesis)",
            "peglimb (Peg Limb)",
            "peo (PEO Cybernetic)",
            "Custom ID..."
        ])
        self.combo_prosthetic.currentIndexChanged.connect(self._on_prosthetic_changed)
        p_row1.addWidget(self.combo_prosthetic, 1)
        pros_layout.addLayout(p_row1)

        p_row2 = QHBoxLayout()
        p_row2.addWidget(QLabel("Item ID:"))
        self.txt_pros_id = QLineEdit()
        self.txt_pros_id.setPlaceholderText("e.g. steelprosthesis or mod_prosthetic_id")
        self.txt_pros_id.textChanged.connect(self._on_custom_pros_id_changed)
        p_row2.addWidget(self.txt_pros_id, 1)
        pros_layout.addLayout(p_row2)

        ins_box_layout.addWidget(pros_box)

        # Custom & Modded Fields Editor
        custom_box = QGroupBox("Custom & Modded Limb Fields")
        custom_layout = QVBoxLayout(custom_box)

        self.table_custom = QTableWidget()
        self.table_custom.setColumnCount(2)
        self.table_custom.setHorizontalHeaderLabels(["Field Name", "Value"])
        self.table_custom.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table_custom.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table_custom.cellChanged.connect(self._on_custom_cell_changed)
        custom_layout.addWidget(self.table_custom)

        custom_btn_row = QHBoxLayout()
        self.btn_add_custom_field = QPushButton("+ Add Field")
        self.btn_add_custom_field.clicked.connect(self._on_add_custom_field)
        custom_btn_row.addWidget(self.btn_add_custom_field)

        self.btn_del_custom_field = QPushButton("Delete Field")
        self.btn_del_custom_field.clicked.connect(self._on_del_custom_field)
        custom_btn_row.addWidget(self.btn_del_custom_field)
        custom_btn_row.addStretch()
        custom_layout.addLayout(custom_btn_row)

        ins_box_layout.addWidget(custom_box)

        right_layout.addWidget(self.inspect_box)
        right_scroll.setWidget(right_container)
        splitter.addWidget(right_scroll)

        splitter.setSizes([550, 400])
        layout.addWidget(splitter)

    def load_data(self, data: dict):
        self.data = data
        self.populate_table()
        if self.data and self.data.get("limbs"):
            self.table.selectRow(0)

    def populate_table(self):
        if not self.data:
            return

        self._is_updating = True
        limbs = self.data.get("limbs", [])
        self.table.setRowCount(len(limbs))

        for row, limb in enumerate(limbs):
            name = LIMB_NAMES[row] if row < len(LIMB_NAMES) else f"Limb {row}"
            is_dism = bool(limb.get("dismembered"))
            is_brk = bool(limb.get("broken"))
            is_disl = bool(limb.get("dislocated"))
            skin_hp = float(limb.get("skinHealth", 100.0))
            muscle_hp = float(limb.get("muscleHealth", 100.0))

            # Col 0: Name (read-only, styled)
            name_item = QTableWidgetItem(name)
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            if is_dism:
                name_item.setForeground(QBrush(QColor("#ff5555")))
            elif is_brk or is_disl:
                name_item.setForeground(QBrush(QColor("#ffb86c")))
            elif skin_hp < 100.0 or muscle_hp < 100.0:
                name_item.setForeground(QBrush(QColor("#f1fa8c")))
            else:
                name_item.setForeground(QBrush(QColor("#50fa7b")))
            self.table.setItem(row, 0, name_item)

            # Col 1: Skin HP
            self.table.setItem(row, 1, QTableWidgetItem(f"{skin_hp:.1f}"))

            # Col 2: Muscle HP
            self.table.setItem(row, 2, QTableWidgetItem(f"{muscle_hp:.1f}"))

            # Col 3: Broken
            self.table.setItem(row, 3, QTableWidgetItem("Yes" if is_brk else "No"))

            # Col 4: Dislocated
            self.table.setItem(row, 4, QTableWidgetItem("Yes" if is_disl else "No"))

            # Col 5: Bleed
            self.table.setItem(row, 5, QTableWidgetItem(f"{float(limb.get('bleedAmount', 0.0)):.1f}"))

            # Col 6: Pain
            self.table.setItem(row, 6, QTableWidgetItem(f"{float(limb.get('pain', 0.0)):.1f}"))

            # Col 7: Dismembered
            dism_item = QTableWidgetItem("Yes" if is_dism else "No")
            if is_dism:
                dism_item.setForeground(QBrush(QColor("#ff5555")))
            self.table.setItem(row, 7, dism_item)

            # Col 8: Prosthetic
            pros_info = limb.get("prostheticInfo", {})
            has_pros = bool(pros_info.get("hasProsthetic"))
            pros_id = pros_info.get("itemId", "") if has_pros else ""
            pros_item = QTableWidgetItem(pros_id if has_pros else "None")
            if has_pros:
                pros_item.setForeground(QBrush(QColor("#8be9fd")))
            self.table.setItem(row, 8, pros_item)

            # Col 9: Shrapnel
            self.table.setItem(row, 9, QTableWidgetItem(str(limb.get("shrapnel", 0))))

        self._is_updating = False
        self._on_selection_changed()

    def _on_selection_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        limbs = self.data.get("limbs", [])
        if not (0 <= row < len(limbs)):
            self.lbl_selected_limb.setText("- Select a limb in table -")
            return

        limb = limbs[row]
        name = LIMB_NAMES[row] if row < len(LIMB_NAMES) else f"Limb {row}"
        self.lbl_selected_limb.setText(f"[{row}] {name}")

        self._is_updating = True

        self.spin_skin.setValue(float(limb.get("skinHealth", 100.0)))
        self.spin_muscle.setValue(float(limb.get("muscleHealth", 100.0)))
        self.spin_bleed.setValue(float(limb.get("bleedAmount", 0.0)))
        self.spin_pain.setValue(float(limb.get("pain", 0.0)))
        self.spin_shrapnel.setValue(int(limb.get("shrapnel", 0)))
        self.spin_infection.setValue(float(limb.get("infectionAmount", 0.0)))

        self.chk_broken.setChecked(bool(limb.get("broken", False)))
        self.chk_dislocated.setChecked(bool(limb.get("dislocated", False)))
        self.chk_dismembered.setChecked(bool(limb.get("dismembered", False)))
        self.chk_splinted.setChecked(bool(limb.get("splinted", False)))
        self.chk_infected.setChecked(bool(limb.get("infected", False)))
        self.chk_blocked_bleed.setChecked(bool(limb.get("blockedBleeding", False)))

        pros_info = limb.get("prostheticInfo", {})
        has_pros = bool(pros_info.get("hasProsthetic"))
        pros_id = pros_info.get("itemId", "") if has_pros else ""

        self.txt_pros_id.setText(pros_id)
        if pros_id == "steelprosthesis":
            self.combo_prosthetic.setCurrentIndex(1)
        elif pros_id == "peglimb":
            self.combo_prosthetic.setCurrentIndex(2)
        elif pros_id == "peo":
            self.combo_prosthetic.setCurrentIndex(3)
        elif has_pros:
            self.combo_prosthetic.setCurrentIndex(4)  # Custom
        else:
            self.combo_prosthetic.setCurrentIndex(0)

        # Populate custom / extra fields
        custom_keys = [k for k in limb.keys() if k not in ("prostheticInfo", "skinHealth", "muscleHealth", "broken", "dislocated", "dismembered", "splinted", "infected", "blockedBleeding", "bleedAmount", "pain", "shrapnel", "infectionAmount")]
        self.table_custom.setRowCount(len(custom_keys))
        for c_idx, k in enumerate(sorted(custom_keys)):
            val = limb[k]
            k_item = QTableWidgetItem(k)
            k_item.setFlags(k_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table_custom.setItem(c_idx, 0, k_item)
            self.table_custom.setItem(c_idx, 1, QTableWidgetItem(str(val)))

        self._is_updating = False

    def _on_inspector_stat_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        limbs = self.data.get("limbs", [])
        if not (0 <= row < len(limbs)):
            return

        limb = limbs[row]
        limb["skinHealth"] = self.spin_skin.value()
        limb["muscleHealth"] = self.spin_muscle.value()
        limb["bleedAmount"] = self.spin_bleed.value()
        limb["pain"] = self.spin_pain.value()
        limb["shrapnel"] = self.spin_shrapnel.value()
        limb["infectionAmount"] = self.spin_infection.value()

        self._update_table_row(row)

    def _on_inspector_flag_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        limbs = self.data.get("limbs", [])
        if not (0 <= row < len(limbs)):
            return

        limb = limbs[row]
        limb["broken"] = self.chk_broken.isChecked()
        limb["dislocated"] = self.chk_dislocated.isChecked()
        limb["dismembered"] = self.chk_dismembered.isChecked()
        limb["splinted"] = self.chk_splinted.isChecked()
        limb["infected"] = self.chk_infected.isChecked()
        limb["blockedBleeding"] = self.chk_blocked_bleed.isChecked()

        self._update_table_row(row)

    def _on_prosthetic_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        limbs = self.data.get("limbs", [])
        if not (0 <= row < len(limbs)):
            return

        idx = self.combo_prosthetic.currentIndex()
        if idx == 0:
            set_limb_prosthetic(limbs[row], "")
            self.txt_pros_id.setText("")
        elif idx == 1:
            set_limb_prosthetic(limbs[row], "steelprosthesis")
            self.txt_pros_id.setText("steelprosthesis")
        elif idx == 2:
            set_limb_prosthetic(limbs[row], "peglimb")
            self.txt_pros_id.setText("peglimb")
        elif idx == 3:
            set_limb_prosthetic(limbs[row], "peo")
            self.txt_pros_id.setText("peo")
        elif idx == 4:
            # Custom ID
            custom_id = self.txt_pros_id.text().strip()
            if custom_id:
                set_limb_prosthetic(limbs[row], custom_id)

        self._update_table_row(row)

    def _on_custom_pros_id_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        limbs = self.data.get("limbs", [])
        if not (0 <= row < len(limbs)):
            return

        pros_id = self.txt_pros_id.text().strip()
        set_limb_prosthetic(limbs[row], pros_id)
        self._update_table_row(row)

    def _update_table_row(self, row: int):
        self._is_updating = True
        limb = self.data.get("limbs", [])[row]
        self.table.setItem(row, 1, QTableWidgetItem(f"{float(limb.get('skinHealth', 100.0)):.1f}"))
        self.table.setItem(row, 2, QTableWidgetItem(f"{float(limb.get('muscleHealth', 100.0)):.1f}"))
        self.table.setItem(row, 3, QTableWidgetItem("Yes" if limb.get("broken") else "No"))
        self.table.setItem(row, 4, QTableWidgetItem("Yes" if limb.get("dislocated") else "No"))
        self.table.setItem(row, 5, QTableWidgetItem(f"{float(limb.get('bleedAmount', 0.0)):.1f}"))
        self.table.setItem(row, 6, QTableWidgetItem(f"{float(limb.get('pain', 0.0)):.1f}"))

        dism = bool(limb.get("dismembered"))
        d_item = QTableWidgetItem("Yes" if dism else "No")
        if dism:
            d_item.setForeground(QBrush(QColor("#ff5555")))
        self.table.setItem(row, 7, d_item)

        pros_info = limb.get("prostheticInfo", {})
        has_pros = bool(pros_info.get("hasProsthetic"))
        pros_id = pros_info.get("itemId", "") if has_pros else ""
        p_item = QTableWidgetItem(pros_id if has_pros else "None")
        if has_pros:
            p_item.setForeground(QBrush(QColor("#8be9fd")))
        self.table.setItem(row, 8, p_item)

        self.table.setItem(row, 9, QTableWidgetItem(str(limb.get("shrapnel", 0))))
        self._is_updating = False

    def _on_custom_cell_changed(self, row, col):
        if self._is_updating or not self.data or col != 1:
            return
        l_row = self.table.currentRow()
        limbs = self.data.get("limbs", [])
        if not (0 <= l_row < len(limbs)):
            return

        key_item = self.table_custom.item(row, 0)
        val_item = self.table_custom.item(row, 1)
        if not key_item or not val_item:
            return

        key = key_item.text().strip()
        val_text = val_item.text().strip()

        # Parse boolean or number if applicable
        limb = limbs[l_row]
        if val_text.lower() in ("true", "yes"):
            limb[key] = True
        elif val_text.lower() in ("false", "no"):
            limb[key] = False
        else:
            try:
                if "." in val_text:
                    limb[key] = float(val_text)
                else:
                    limb[key] = int(val_text)
            except ValueError:
                limb[key] = val_text

    def _on_add_custom_field(self):
        row = self.table.currentRow()
        limbs = self.data.get("limbs", [])
        if not (0 <= row < len(limbs)):
            return

        key, ok = QInputDialog.getText(self, "Add Custom Field", "Field Name:")
        if not ok or not key.strip():
            return
        key = key.strip()

        val, ok = QInputDialog.getText(self, "Add Custom Field", f"Value for '{key}':")
        if not ok:
            return

        limb = limbs[row]
        val_text = val.strip()
        if val_text.lower() in ("true", "yes"):
            limb[key] = True
        elif val_text.lower() in ("false", "no"):
            limb[key] = False
        else:
            try:
                if "." in val_text:
                    limb[key] = float(val_text)
                else:
                    limb[key] = int(val_text)
            except ValueError:
                limb[key] = val_text

        self._on_selection_changed()

    def _on_del_custom_field(self):
        l_row = self.table.currentRow()
        limbs = self.data.get("limbs", [])
        if not (0 <= l_row < len(limbs)):
            return

        c_row = self.table_custom.currentRow()
        if c_row < 0:
            return

        key_item = self.table_custom.item(c_row, 0)
        if key_item:
            key = key_item.text().strip()
            limbs[l_row].pop(key, None)
            self._on_selection_changed()

    def _on_heal_selected_limb(self):
        if not self.data:
            return
        row = self.table.currentRow()
        limbs = self.data.get("limbs", [])
        if not (0 <= row < len(limbs)):
            return

        limb = limbs[row]
        limb.update({
            "skinHealth": 100.0,
            "muscleHealth": 100.0,
            "dislocated": False,
            "broken": False,
            "splinted": False,
            "infected": False,
            "infectionAmount": 0.0,
            "pain": 0.0,
            "bleedAmount": 0.0,
            "blockedBleeding": False,
            "shrapnel": 0,
            "dismembered": False,
        })
        self._update_table_row(row)
        self._on_selection_changed()

    def _on_cell_changed(self, row, col):
        if self._is_updating or not self.data:
            return

        limbs = self.data.get("limbs", [])
        if row >= len(limbs):
            return

        limb = limbs[row]
        item = self.table.item(row, col)
        if not item:
            return
        text = item.text().strip()

        try:
            if col == 1:
                limb["skinHealth"] = float(text)
            elif col == 2:
                limb["muscleHealth"] = float(text)
            elif col == 3:
                limb["broken"] = text.lower() in ("yes", "true", "1")
            elif col == 4:
                limb["dislocated"] = text.lower() in ("yes", "true", "1")
            elif col == 5:
                limb["bleedAmount"] = float(text)
            elif col == 6:
                limb["pain"] = float(text)
            elif col == 7:
                limb["dismembered"] = text.lower() in ("yes", "true", "1")
            elif col == 8:
                set_limb_prosthetic(limb, text if text.lower() != "none" else "")
            elif col == 9:
                limb["shrapnel"] = int(text)
        except ValueError:
            pass

    def _on_fix_all(self):
        if not self.data:
            return
        heal_limbs(self.data)
        self.populate_table()

    def _on_attach_all_prosthetics(self):
        if not self.data:
            return
        for limb in self.data.get("limbs", []):
            if limb.get("dismembered"):
                set_limb_prosthetic(limb, "steelprosthesis")
        self.populate_table()

    def _on_remove_all_prosthetics(self):
        if not self.data:
            return
        for limb in self.data.get("limbs", []):
            set_limb_prosthetic(limb, "")
        self.populate_table()
