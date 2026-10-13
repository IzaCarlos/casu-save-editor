from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QTableWidget,
    QTableWidgetItem,
    QPushButton,
    QHeaderView,
)
from PyQt6.QtCore import Qt
from core.constants import LIMB_NAMES
from core.modifier import heal_limbs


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
        self.btn_fix_all.setStyleSheet("font-weight: bold; padding: 6px 12px;")
        self.btn_fix_all.clicked.connect(self._on_fix_all)
        top_bar.addWidget(self.btn_fix_all)
        top_bar.addStretch()
        layout.addLayout(top_bar)

        self.table = QTableWidget()
        self.table.setColumnCount(9)
        self.table.setHorizontalHeaderLabels([
            "Limb", "Skin HP", "Muscle HP", "Broken", "Dislocated", "Bleed", "Pain", "Dismembered", "Shrapnel"
        ])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.cellChanged.connect(self._on_cell_changed)
        layout.addWidget(self.table)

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
            self.table.setItem(row, 7, QTableWidgetItem("Yes" if limb.get("dismembered") else "No"))

            # Col 8: Shrapnel
            self.table.setItem(row, 8, QTableWidgetItem(str(limb.get("shrapnel", 0))))

        self._is_updating = False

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
                limb["shrapnel"] = int(text)
        except ValueError:
            pass

    def _on_fix_all(self):
        if not self.data:
            return
        heal_limbs(self.data)
        self.populate_table()
