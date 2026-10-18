from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QTableWidget,
    QTableWidgetItem,
    QPushButton,
    QHeaderView,
    QGroupBox,
    QComboBox,
    QLabel,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QBrush

from core.constants import LIMB_NAMES
from core.modifier import heal_limbs, set_limb_prosthetic


class LimbsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = None
        self._is_updating = False
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        top_bar = QHBoxLayout()
        self.btn_fix_all = QPushButton("Heal All Limbs (100% Skin/Muscle, Fix Fractures & Bleeds)")
        self.btn_fix_all.setStyleSheet("font-weight: bold; padding: 6px 12px; background-color: #00695c; color: white;")
        self.btn_fix_all.clicked.connect(self._on_fix_all)
        top_bar.addWidget(self.btn_fix_all)

        self.btn_prosthetic_dismembered = QPushButton("Attach Steel Prosthetics to Dismembered")
        self.btn_prosthetic_dismembered.clicked.connect(self._on_attach_all_prosthetics)
        top_bar.addWidget(self.btn_prosthetic_dismembered)

        self.btn_remove_prosthetics = QPushButton("Remove All Prosthetics")
        self.btn_remove_prosthetics.clicked.connect(self._on_remove_all_prosthetics)
        top_bar.addWidget(self.btn_remove_prosthetics)

        top_bar.addStretch()
        layout.addLayout(top_bar)

        self.table = QTableWidget()
        self.table.setColumnCount(10)
        self.table.setHorizontalHeaderLabels([
            "Limb", "Skin HP", "Muscle HP", "Broken", "Dislocated", "Bleed", "Pain", "Dismembered", "Prosthetic", "Shrapnel"
        ])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.cellChanged.connect(self._on_cell_changed)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        layout.addWidget(self.table)

        # Limb Inspector / Prosthetic Manager
        self.inspect_box = QGroupBox("Selected Limb - Prosthetic & Medical Setup")
        ins_layout = QHBoxLayout(self.inspect_box)

        ins_layout.addWidget(QLabel("Selected Limb:"))
        self.lbl_selected_limb = QLabel("- Select a limb in table -")
        self.lbl_selected_limb.setStyleSheet("font-weight: bold; color: #50fa7b;")
        ins_layout.addWidget(self.lbl_selected_limb)

        ins_layout.addWidget(QLabel("Prosthetic Type:"))
        self.combo_prosthetic = QComboBox()
        self.combo_prosthetic.addItems([
            "None / Natural Limb",
            "steelprosthesis (Steel Prosthesis: +0.2 Force, +0.25 Armor)",
            "peglimb (Peg Limb: -0.15 Force)",
            "peo (PEO Cybernetic: +0.5 Force)",
        ])
        self.combo_prosthetic.currentIndexChanged.connect(self._on_prosthetic_changed)
        ins_layout.addWidget(self.combo_prosthetic, 2)

        self.btn_heal_selected_limb = QPushButton("Heal This Limb")
        self.btn_heal_selected_limb.clicked.connect(self._on_heal_selected_limb)
        ins_layout.addWidget(self.btn_heal_selected_limb)

        ins_layout.addStretch()
        layout.addWidget(self.inspect_box)

    def load_data(self, data: dict):
        self.data = data
        self.populate_table()

    def populate_table(self):
        if not self.data:
            return

        self._is_updating = True
        limbs = self.data.get("limbs", [])
        self.table.setRowCount(len(limbs))

        for row, limb in enumerate(limbs):
            name = LIMB_NAMES[row] if row < len(LIMB_NAMES) else f"Limb {row}"

            # Col 0: Name (read-only)
            name_item = QTableWidgetItem(name)
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 0, name_item)

            # Col 1: Skin HP
            self.table.setItem(row, 1, QTableWidgetItem(f"{float(limb.get('skinHealth', 100.0)):.1f}"))

            # Col 2: Muscle HP
            self.table.setItem(row, 2, QTableWidgetItem(f"{float(limb.get('muscleHealth', 100.0)):.1f}"))

            # Col 3: Broken
            self.table.setItem(row, 3, QTableWidgetItem("Yes" if limb.get("broken") else "No"))

            # Col 4: Dislocated
            self.table.setItem(row, 4, QTableWidgetItem("Yes" if limb.get("dislocated") else "No"))

            # Col 5: Bleed
            self.table.setItem(row, 5, QTableWidgetItem(f"{float(limb.get('bleedAmount', 0.0)):.1f}"))

            # Col 6: Pain
            self.table.setItem(row, 6, QTableWidgetItem(f"{float(limb.get('pain', 0.0)):.1f}"))

            # Col 7: Dismembered
            is_dism = bool(limb.get("dismembered"))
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

    def _on_selection_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        limbs = self.data.get("limbs", [])
        if not (0 <= row < len(limbs)):
            self.lbl_selected_limb.setText("- Select a limb in table -")
            return

        name = LIMB_NAMES[row] if row < len(LIMB_NAMES) else f"Limb {row}"
        self.lbl_selected_limb.setText(f"[{row}] {name}")

        pros_info = limbs[row].get("prostheticInfo", {})
        has_pros = bool(pros_info.get("hasProsthetic"))
        pros_id = pros_info.get("itemId", "") if has_pros else ""

        self._is_updating = True
        if pros_id == "steelprosthesis":
            self.combo_prosthetic.setCurrentIndex(1)
        elif pros_id == "peglimb":
            self.combo_prosthetic.setCurrentIndex(2)
        elif pros_id == "peo":
            self.combo_prosthetic.setCurrentIndex(3)
        else:
            self.combo_prosthetic.setCurrentIndex(0)
        self._is_updating = False

    def _on_prosthetic_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        limbs = self.data.get("limbs", [])
        if not (0 <= row < len(limbs)):
            return

        idx = self.combo_prosthetic.currentIndex()
        pros_ids = ["", "steelprosthesis", "peglimb", "peo"]
        set_limb_prosthetic(limbs[row], pros_ids[idx])
        self.populate_table()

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
        self.populate_table()

    def _on_cell_changed(self, row, col):
        if self._is_updating or not self.data:
            return

        limbs = self.data.get("limbs", [])
        if row >= len(limbs):
            return

        limb = limbs[row]
        text = self.table.item(row, col).text().strip()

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
