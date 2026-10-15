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
    QGroupBox,
    QSplitter,
    QFrame,
    QCheckBox,
    QMessageBox,
    QDialog,
    QDialogButtonBox,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QBrush

from core.item_db import ITEM_IDS
from core.item_meta import (
    LIQUID_IDS,
    analyze_item_hierarchy,
    get_container_children,
    get_orphaned_indices,
    get_available_destinations,
    get_liquid_state,
    set_liquid_state,
    refill_liquid,
    get_item_meta,
    is_liquid_container,
)
from core.modifier import repair_all_items, add_item, remove_item


class ItemsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = None
        self._is_updating = False
        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(6)

        # Top Control / Filter Bar
        top_bar = QHBoxLayout()

        top_bar.addWidget(QLabel("Container Filter:"))
        self.combo_filter_container = QComboBox()
        self.combo_filter_container.addItem("All Items")
        self.combo_filter_container.currentIndexChanged.connect(self._apply_filter)
        top_bar.addWidget(self.combo_filter_container, 2)

        top_bar.addWidget(QLabel("Search:"))
        self.txt_filter = QLineEdit()
        self.txt_filter.setPlaceholderText("Filter by ID, label, liquid, or container...")
        self.txt_filter.textChanged.connect(self._apply_filter)
        top_bar.addWidget(self.txt_filter, 2)

        # Quick fix orphans button
        self.btn_fix_orphans = QPushButton("⚠️ Fix Orphaned Items")
        self.btn_fix_orphans.setStyleSheet("""
            QPushButton {
                background-color: #ff5555;
                color: #ffffff;
                font-weight: bold;
                border: 1px solid #ff6e6e;
                padding: 4px 8px;
            }
            QPushButton:hover { background-color: #ff6e6e; }
        """)
        self.btn_fix_orphans.setVisible(False)
        self.btn_fix_orphans.clicked.connect(self._on_fix_orphans)
        top_bar.addWidget(self.btn_fix_orphans)

        self.btn_repair_all = QPushButton("Repair & Refill All (100%)")
        self.btn_repair_all.clicked.connect(self._on_repair_all)
        top_bar.addWidget(self.btn_repair_all)

        self.btn_dup = QPushButton("Duplicate")
        self.btn_dup.clicked.connect(self._on_duplicate)
        top_bar.addWidget(self.btn_dup)

        self.btn_del = QPushButton("Delete")
        self.btn_del.setStyleSheet("background-color: #c62828; color: white;")
        self.btn_del.clicked.connect(self._on_delete)
        top_bar.addWidget(self.btn_del)

        main_layout.addLayout(top_bar)

        # Splitter between Table and Inspector
        splitter = QSplitter(Qt.Orientation.Vertical)

        # Items Table
        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "Idx", "Item ID", "Location / Container", "Condition / Liquid Contents",
            "Slot", "Wear Slot", "Label", "Fav"
        ])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.itemSelectionChanged.connect(self._on_table_selection_changed)
        splitter.addWidget(self.table)

        # Bottom Inspector & Add Panels
        bottom_widget = QWidget()
        bottom_layout = QHBoxLayout(bottom_widget)
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.setSpacing(8)

        # Panel 1: Selected Item Inspector
        self.inspect_box = QGroupBox("Selected Item Inspector")
        inspect_layout = QVBoxLayout(self.inspect_box)

        ins_row1 = QHBoxLayout()
        ins_row1.addWidget(QLabel("Item:"))
        self.lbl_ins_item = QLabel("- None -")
        self.lbl_ins_item.setStyleSheet("font-weight: bold; color: #50fa7b;")
        ins_row1.addWidget(self.lbl_ins_item, 1)

        ins_row1.addWidget(QLabel("Location:"))
        self.combo_ins_dest = QComboBox()
        self.combo_ins_dest.currentIndexChanged.connect(self._on_ins_dest_changed)
        ins_row1.addWidget(self.combo_ins_dest, 2)
        inspect_layout.addLayout(ins_row1)

        # Warning label for orphans
        self.lbl_ins_orphan_warn = QLabel("")
        self.lbl_ins_orphan_warn.setStyleSheet("color: #ff5555; font-weight: bold;")
        self.lbl_ins_orphan_warn.setVisible(False)
        inspect_layout.addWidget(self.lbl_ins_orphan_warn)

        # Liquid Controls in Inspector
        self.frame_ins_liquid = QFrame()
        liq_layout = QHBoxLayout(self.frame_ins_liquid)
        liq_layout.setContentsMargins(0, 0, 0, 0)

        liq_layout.addWidget(QLabel("Liquid:"))
        self.combo_ins_liquid = QComboBox()
        self.combo_ins_liquid.setEditable(True)
        self.combo_ins_liquid.addItems(LIQUID_IDS)
        liq_completer = QCompleter(LIQUID_IDS, self)
        liq_completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        liq_completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.combo_ins_liquid.setCompleter(liq_completer)
        self.combo_ins_liquid.currentIndexChanged.connect(self._on_ins_liquid_edited)
        liq_layout.addWidget(self.combo_ins_liquid, 2)

        liq_layout.addWidget(QLabel("Amount:"))
        self.spin_ins_liquid_amt = QDoubleSpinBox()
        self.spin_ins_liquid_amt.setRange(0.0, 5000.0)
        self.spin_ins_liquid_amt.setDecimals(1)
        self.spin_ins_liquid_amt.valueChanged.connect(self._on_ins_liquid_edited)
        liq_layout.addWidget(self.spin_ins_liquid_amt, 1)

        self.lbl_ins_cap = QLabel("/ 0 ml")
        liq_layout.addWidget(self.lbl_ins_cap)

        self.btn_ins_refill = QPushButton("Refill (100%)")
        self.btn_ins_refill.clicked.connect(self._on_ins_refill)
        liq_layout.addWidget(self.btn_ins_refill)

        self.btn_ins_empty = QPushButton("Empty")
        self.btn_ins_empty.clicked.connect(self._on_ins_empty)
        liq_layout.addWidget(self.btn_ins_empty)

        inspect_layout.addWidget(self.frame_ins_liquid)

        # Condition controls in Inspector (for non-liquid items)
        self.frame_ins_cond = QFrame()
        cond_layout = QHBoxLayout(self.frame_ins_cond)
        cond_layout.setContentsMargins(0, 0, 0, 0)

        cond_layout.addWidget(QLabel("Condition (%):"))
        self.spin_ins_cond = QDoubleSpinBox()
        self.spin_ins_cond.setRange(0.0, 100.0)
        self.spin_ins_cond.setValue(100.0)
        self.spin_ins_cond.valueChanged.connect(self._on_ins_cond_edited)
        cond_layout.addWidget(self.spin_ins_cond)

        cond_layout.addWidget(QLabel("Label:"))
        self.txt_ins_label = QLineEdit()
        self.txt_ins_label.textChanged.connect(self._on_ins_label_edited)
        cond_layout.addWidget(self.txt_ins_label)

        self.chk_ins_fav = QCheckBox("Favourited")
        self.chk_ins_fav.stateChanged.connect(self._on_ins_fav_edited)
        cond_layout.addWidget(self.chk_ins_fav)

        inspect_layout.addWidget(self.frame_ins_cond)
        bottom_layout.addWidget(self.inspect_box, 3)

        # Panel 2: Spawn Item (with Smart Autofill)
        self.add_box = QGroupBox("Spawn Item (Smart Autofill)")
        add_layout = QVBoxLayout(self.add_box)

        add_row1 = QHBoxLayout()
        add_row1.addWidget(QLabel("Item:"))
        self.combo_add_item = QComboBox()
        self.combo_add_item.setEditable(True)
        self.combo_add_item.addItems(ITEM_IDS)
        item_comp = QCompleter(ITEM_IDS, self)
        item_comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        item_comp.setFilterMode(Qt.MatchFlag.MatchContains)
        self.combo_add_item.setCompleter(item_comp)
        self.combo_add_item.currentIndexChanged.connect(self._on_add_item_selection_changed)
        add_row1.addWidget(self.combo_add_item, 2)

        add_row1.addWidget(QLabel("Destination:"))
        self.combo_add_dest = QComboBox()
        add_row1.addWidget(self.combo_add_dest, 2)
        add_layout.addLayout(add_row1)

        # Add Row 2: dynamic contents (liquid or condition)
        self.add_row2 = QHBoxLayout()
        self.lbl_add_stat = QLabel("Condition (%):")
        self.add_row2.addWidget(self.lbl_add_stat)

        self.spin_add_cond = QDoubleSpinBox()
        self.spin_add_cond.setRange(0.0, 100.0)
        self.spin_add_cond.setValue(100.0)
        self.add_row2.addWidget(self.spin_add_cond)

        self.combo_add_liquid = QComboBox()
        self.combo_add_liquid.setEditable(True)
        self.combo_add_liquid.addItems(LIQUID_IDS)
        self.combo_add_liquid.setCompleter(liq_completer)
        self.combo_add_liquid.setVisible(False)
        self.add_row2.addWidget(self.combo_add_liquid, 1)

        self.spin_add_liquid_amt = QDoubleSpinBox()
        self.spin_add_liquid_amt.setRange(0.0, 5000.0)
        self.spin_add_liquid_amt.setVisible(False)
        self.add_row2.addWidget(self.spin_add_liquid_amt)

        self.lbl_add_cap = QLabel("")
        self.lbl_add_cap.setVisible(False)
        self.add_row2.addWidget(self.lbl_add_cap)

        self.btn_add_item = QPushButton("Add Item")
        self.btn_add_item.setStyleSheet("font-weight: bold; background-color: #2e7d32;")
        self.btn_add_item.clicked.connect(self._on_add_item)
        self.add_row2.addWidget(self.btn_add_item)

        add_layout.addLayout(self.add_row2)
        bottom_layout.addWidget(self.add_box, 3)

        splitter.addWidget(bottom_widget)
        splitter.setSizes([450, 150])
        main_layout.addWidget(splitter)

    def load_data(self, data: dict):
        self.data = data
        self._update_container_filter_options()
        self._update_destination_options()
        self.populate_table()
        self._on_add_item_selection_changed()

    def _update_container_filter_options(self):
        curr = self.combo_filter_container.currentText()
        self.combo_filter_container.blockSignals(True)
        self.combo_filter_container.clear()
        self.combo_filter_container.addItem("All Items")
        self.combo_filter_container.addItem("Held in Hands / Belt (Slots 0..)")
        self.combo_filter_container.addItem("Worn Gear (Root)")

        if self.data:
            hierarchy = analyze_item_hierarchy(self.data.get("items", []))
            seen = set()
            for h in hierarchy:
                if h["is_container"] and not h["is_orphan"]:
                    name = h["item_id"]
                    loc = h["location_label"]
                    opt = f"Inside {name} ({loc})"
                    if opt not in seen:
                        seen.add(opt)
                        self.combo_filter_container.addItem(opt)

            # Option to filter orphans if any exist
            if any(h["is_orphan"] for h in hierarchy):
                self.combo_filter_container.addItem("⚠️ Orphaned Items (Missing Container)")

        idx = self.combo_filter_container.findText(curr)
        self.combo_filter_container.setCurrentIndex(max(0, idx))
        self.combo_filter_container.blockSignals(False)

    def _update_destination_options(self):
        if not self.data:
            return
        destinations = get_available_destinations(self.data.get("items", []))
        self.dest_list = destinations

        for combo in (self.combo_add_dest, self.combo_ins_dest):
            combo.blockSignals(True)
            curr = combo.currentText()
            combo.clear()
            for d in destinations:
                combo.addItem(d["label"])
            idx = combo.findText(curr)
            if idx >= 0:
                combo.setCurrentIndex(idx)
            combo.blockSignals(False)

    def populate_table(self):
        if not self.data:
            return

        self._is_updating = True
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        hierarchy = analyze_item_hierarchy(items)

        orphans = [h for h in hierarchy if h["is_orphan"]]
        if orphans:
            self.btn_fix_orphans.setText(f"⚠️ Fix {len(orphans)} Orphaned Item(s)")
            self.btn_fix_orphans.setVisible(True)
        else:
            self.btn_fix_orphans.setVisible(False)

        self.table.setRowCount(len(items))

        filter_text = self.txt_filter.text().strip().lower()
        container_filter = self.combo_filter_container.currentText()

        for row, item in enumerate(items):
            comp = comps[row] if row < len(comps) else {}
            h_info = hierarchy[row] if row < len(hierarchy) else {}

            item_id = str(item.get("id", ""))
            label = str(item.get("label", ""))
            loc_label = h_info.get("location_label", "")
            depth = h_info.get("depth", 0)
            is_orphan = h_info.get("is_orphan", False)

            # Liquid / Condition status
            liq_state = get_liquid_state(item, comp)
            if liq_state["is_liquid"]:
                if liq_state["is_empty"]:
                    status_text = f"Liquid: EMPTY (0 / {liq_state['capacity']:.0f} ml)"
                else:
                    status_text = f"Liquid: {liq_state['liquid_id']} ({liq_state['amount']:.1f} / {liq_state['capacity']:.0f} ml)"
            else:
                cond_pct = float(item.get("condition", 1.0)) * 100.0
                status_text = f"{cond_pct:.1f}%"

            # Filter matching
            matches_text = not filter_text or (
                filter_text in item_id.lower()
                or filter_text in label.lower()
                or filter_text in loc_label.lower()
                or filter_text in status_text.lower()
            )

            matches_container = True
            if container_filter == "Held in Hands / Belt (Slots 0..)":
                matches_container = (item.get("slot", -1) >= 0 and depth == 0 and not is_orphan)
            elif container_filter == "Worn Gear (Root)":
                matches_container = (item.get("slot", -1) < 0 and depth == 0 and not is_orphan)
            elif container_filter == "⚠️ Orphaned Items (Missing Container)":
                matches_container = is_orphan
            elif container_filter.startswith("Inside "):
                target = container_filter[7:].split(" (")[0].strip()
                matches_container = (h_info.get("parent_name") == target and not is_orphan)

            self.table.setRowHidden(row, not (matches_text and matches_container))

            # Col 0: Index
            it_idx = QTableWidgetItem(str(row))
            it_idx.setFlags(it_idx.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 0, it_idx)

            # Col 1: Item ID
            it_id = QTableWidgetItem(item_id)
            if is_orphan:
                it_id.setForeground(QBrush(QColor("#ff5555")))
            elif h_info.get("is_container"):
                it_id.setForeground(QBrush(QColor("#ff79c6")))
            self.table.setItem(row, 1, it_id)

            # Col 2: Location / Container
            if is_orphan:
                loc_item = QTableWidgetItem(loc_label)
                loc_item.setForeground(QBrush(QColor("#ffb86c")))  # warning orange
            elif depth > 0:
                loc_item = QTableWidgetItem(f"   ↳ {loc_label}")
                loc_item.setForeground(QBrush(QColor("#8be9fd")))  # cyan
            else:
                loc_item = QTableWidgetItem(f"■ {loc_label}")
                loc_item.setForeground(QBrush(QColor("#f1fa8c")))  # yellow
            loc_item.setFlags(loc_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 2, loc_item)

            # Col 3: Status / Contents
            stat_item = QTableWidgetItem(status_text)
            if liq_state["is_liquid"]:
                if liq_state["is_empty"]:
                    stat_item.setForeground(QBrush(QColor("#ff5555")))
                else:
                    stat_item.setForeground(QBrush(QColor("#50fa7b")))
            self.table.setItem(row, 3, stat_item)

            # Col 4: Slot
            self.table.setItem(row, 4, QTableWidgetItem(str(item.get("slot", 0))))

            # Col 5: Wear Slot
            wear = item.get("wearSlot")
            self.table.setItem(row, 5, QTableWidgetItem(str(wear if wear is not None else "")))

            # Col 6: Label
            self.table.setItem(row, 6, QTableWidgetItem(label))

            # Col 7: Favourite
            fav = "Yes" if item.get("favourited") else "No"
            self.table.setItem(row, 7, QTableWidgetItem(fav))

        self._is_updating = False

    def _apply_filter(self):
        self.populate_table()

    def _on_table_selection_changed(self):
        if self._is_updating or not self.data:
            return

        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if not (0 <= row < len(items)):
            self.lbl_ins_item.setText("- None -")
            self.lbl_ins_orphan_warn.setVisible(False)
            return

        item = items[row]
        comp = comps[row] if row < len(comps) else {}
        item_id = item.get("id", "")

        self._is_updating = True
        self.lbl_ins_item.setText(f"[{row}] {item_id}")

        hierarchy = analyze_item_hierarchy(items)
        if row < len(hierarchy):
            h_info = hierarchy[row]
            if h_info.get("is_orphan"):
                self.lbl_ins_orphan_warn.setText(
                    f"⚠️ Warning: Parent container is missing! Select a new Location above to restore this item."
                )
                self.lbl_ins_orphan_warn.setVisible(True)
            else:
                self.lbl_ins_orphan_warn.setVisible(False)

            target_slot = h_info["slot"]
            target_wear = h_info["wearSlot"]
            for idx, d in enumerate(getattr(self, "dest_list", [])):
                if d.get("slot") == target_slot and d.get("wearSlot") == target_wear:
                    self.combo_ins_dest.setCurrentIndex(idx)
                    break

        liq_state = get_liquid_state(item, comp)
        if liq_state["is_liquid"]:
            self.frame_ins_liquid.setVisible(True)
            self.frame_ins_cond.setVisible(False)
            liq_idx = self.combo_ins_liquid.findText(liq_state["liquid_id"])
            if liq_idx >= 0:
                self.combo_ins_liquid.setCurrentIndex(liq_idx)
            else:
                self.combo_ins_liquid.setCurrentText(liq_state["liquid_id"])
            self.spin_ins_liquid_amt.setRange(0.0, max(100.0, liq_state["capacity"]))
            self.spin_ins_liquid_amt.setValue(liq_state["amount"])
            self.lbl_ins_cap.setText(f"/ {liq_state['capacity']:.0f} ml")
        else:
            self.frame_ins_liquid.setVisible(False)
            self.frame_ins_cond.setVisible(True)
            self.spin_ins_cond.setValue(float(item.get("condition", 1.0)) * 100.0)
            self.txt_ins_label.setText(str(item.get("label", "")))
            self.chk_ins_fav.setChecked(bool(item.get("favourited", False)))

        self._is_updating = False

    def _on_ins_dest_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        if not (0 <= row < len(items)):
            return

        idx = self.combo_ins_dest.currentIndex()
        dest_list = getattr(self, "dest_list", [])
        if 0 <= idx < len(dest_list):
            d = dest_list[idx]
            items[row]["slot"] = d["slot"]
            items[row]["wearSlot"] = d["wearSlot"]
            self._update_container_filter_options()
            self.populate_table()

    def _on_ins_liquid_edited(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if not (0 <= row < len(items)):
            return

        item = items[row]
        comp = comps[row] if row < len(comps) else {}
        liq_id = self.combo_ins_liquid.currentText().strip()
        amt = self.spin_ins_liquid_amt.value()
        set_liquid_state(item, comp, liq_id, amt)
        self.populate_table()

    def _on_ins_refill(self):
        if not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if 0 <= row < len(items):
            refill_liquid(items[row], comps[row])
            self._on_table_selection_changed()
            self.populate_table()

    def _on_ins_empty(self):
        if not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if 0 <= row < len(items):
            set_liquid_state(items[row], comps[row], self.combo_ins_liquid.currentText(), 0.0)
            self._on_table_selection_changed()
            self.populate_table()

    def _on_ins_cond_edited(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        if 0 <= row < len(items):
            items[row]["condition"] = self.spin_ins_cond.value() / 100.0
            self.populate_table()

    def _on_ins_label_edited(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        if 0 <= row < len(items):
            items[row]["label"] = self.txt_ins_label.text().strip()
            self.populate_table()

    def _on_ins_fav_edited(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        if 0 <= row < len(items):
            items[row]["favourited"] = self.chk_ins_fav.isChecked()
            self.populate_table()

    # Smart Autofill when choosing item to spawn
    def _on_add_item_selection_changed(self):
        item_id = self.combo_add_item.currentText().strip()
        if not item_id:
            return

        meta = get_item_meta(item_id)
        is_liq = is_liquid_container(item_id)

        if "wearSlot" in meta:
            target_wear = meta["wearSlot"]
            for idx, d in enumerate(getattr(self, "dest_list", [])):
                if d.get("wearSlot") == target_wear and d.get("slot") == -1:
                    self.combo_add_dest.setCurrentIndex(idx)
                    break

        if is_liq:
            self.lbl_add_stat.setText("Liquid:")
            self.spin_add_cond.setVisible(False)
            self.combo_add_liquid.setVisible(True)
            self.spin_add_liquid_amt.setVisible(True)
            self.lbl_add_cap.setVisible(True)

            def_liq = meta.get("defaultLiquid", "water")
            cap = float(meta.get("capacity", 100.0))

            idx = self.combo_add_liquid.findText(def_liq)
            if idx >= 0:
                self.combo_add_liquid.setCurrentIndex(idx)
            else:
                self.combo_add_liquid.setCurrentText(def_liq)

            self.spin_add_liquid_amt.setRange(0.0, cap)
            self.spin_add_liquid_amt.setValue(cap)
            self.lbl_add_cap.setText(f"/ {cap:.0f} ml")
        else:
            self.lbl_add_stat.setText("Condition (%):")
            self.spin_add_cond.setVisible(True)
            self.combo_add_liquid.setVisible(False)
            self.spin_add_liquid_amt.setVisible(False)
            self.lbl_add_cap.setVisible(False)
            self.spin_add_cond.setValue(100.0)

    def _on_add_item(self):
        if not self.data:
            return
        item_id = self.combo_add_item.currentText().strip()
        if not item_id:
            return

        dest_idx = self.combo_add_dest.currentIndex()
        dest_list = getattr(self, "dest_list", [])
        if 0 <= dest_idx < len(dest_list):
            d = dest_list[dest_idx]
            slot = d["slot"]
            wear_slot = d["wearSlot"]
        else:
            slot = 0
            wear_slot = None

        is_liq = is_liquid_container(item_id)
        if is_liq:
            liq_id = self.combo_add_liquid.currentText().strip()
            liq_amt = self.spin_add_liquid_amt.value()
            cond = 1.0 if liq_amt > 0 else 0.0
            add_item(self.data, item_id, condition=cond, slot=slot, wear_slot=wear_slot,
                     liquid_id=liq_id, liquid_amount=liq_amt)
        else:
            cond = self.spin_add_cond.value() / 100.0
            add_item(self.data, item_id, condition=cond, slot=slot, wear_slot=wear_slot)

        self._update_container_filter_options()
        self._update_destination_options()
        self.populate_table()

    def _on_duplicate(self):
        if not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if 0 <= row < len(items):
            orig = items[row]
            orig_comp = comps[row] if row < len(comps) else {}
            liq_state = get_liquid_state(orig, orig_comp)

            if liq_state["is_liquid"]:
                add_item(
                    self.data,
                    item_id=orig.get("id", "splint"),
                    condition=orig.get("condition", 1.0),
                    slot=orig.get("slot", 0),
                    wear_slot=orig.get("wearSlot"),
                    label=orig.get("label", ""),
                    swatch=orig.get("swatch", 0),
                    liquid_id=liq_state["liquid_id"],
                    liquid_amount=liq_state["amount"],
                )
            else:
                add_item(
                    self.data,
                    item_id=orig.get("id", "splint"),
                    condition=orig.get("condition", 1.0),
                    slot=orig.get("slot", 0),
                    wear_slot=orig.get("wearSlot"),
                    label=orig.get("label", ""),
                    swatch=orig.get("swatch", 0),
                )
            self._update_container_filter_options()
            self._update_destination_options()
            self.populate_table()

    # Smart Container Delete Dialog
    def _on_delete(self):
        if not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        if not (0 <= row < len(items)):
            return

        item = items[row]
        item_id = item.get("id", "")

        children_indices = get_container_children(items, row)

        if children_indices:
            # Container has items inside it!
            child_names = [items[c].get("id", "") for c in children_indices]
            items_str = "\n".join(f"  • {name}" for name in child_names[:8])
            if len(child_names) > 8:
                items_str += f"\n  ...and {len(child_names) - 8} more"

            msg = QMessageBox(self)
            msg.setIcon(QMessageBox.Icon.Warning)
            msg.setWindowTitle("Delete Storage Container")
            msg.setText(
                f"'{item_id}' contains {len(children_indices)} item(s):\n{items_str}\n\n"
                f"What would you like to do with its contents?"
            )

            btn_del_all = msg.addButton("Delete Container & Contents", QMessageBox.ButtonRole.DestructiveRole)
            btn_move = msg.addButton("Move Contents to Slot 0", QMessageBox.ButtonRole.ActionRole)
            btn_cancel = msg.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)

            msg.exec()
            clicked = msg.clickedButton()

            if clicked == btn_cancel:
                return

            if clicked == btn_move:
                # Move children to hand slot 0
                for c in children_indices:
                    items[c]["slot"] = 0
                    items[c]["wearSlot"] = None
                # Then delete only the container
                remove_item(self.data, row)
            elif clicked == btn_del_all:
                # Delete container and all children (in descending order to preserve indices)
                all_to_del = sorted([row] + children_indices, reverse=True)
                for idx in all_to_del:
                    remove_item(self.data, idx)
        else:
            # Single item delete
            remove_item(self.data, row)

        self._update_container_filter_options()
        self._update_destination_options()
        self.populate_table()
        self._on_table_selection_changed()

    # Fix Orphaned Items Dialog
    def _on_fix_orphans(self):
        if not self.data:
            return

        items = self.data.get("items", [])
        orphan_indices = get_orphaned_indices(items)
        if not orphan_indices:
            QMessageBox.information(self, "No Orphans", "No orphaned items found!")
            return

        orphan_names = [f"[{i}] {items[i].get('id')} ({items[i].get('wearSlot') or items[i].get('slot')})" for i in orphan_indices]
        names_str = "\n".join(f"  • {n}" for n in orphan_names[:8])
        if len(orphan_names) > 8:
            names_str += f"\n  ...and {len(orphan_names) - 8} more"

        # Dialog to choose destination
        dialog = QDialog(self)
        dialog.setWindowTitle("Fix Orphaned Items")
        layout = QVBoxLayout(dialog)

        layout.addWidget(QLabel(f"The following {len(orphan_indices)} item(s) have missing parent containers:\n{names_str}\n"))
        layout.addWidget(QLabel("Select a valid destination container or slot to move them to:"))

        combo_dest = QComboBox()
        dest_list = getattr(self, "dest_list", [])
        for d in dest_list:
            combo_dest.addItem(d["label"])
        layout.addWidget(combo_dest)

        btn_box = QHBoxLayout()
        btn_move = QPushButton("Move All to Selected Destination")
        btn_move.setStyleSheet("font-weight: bold; background-color: #2e7d32; color: white;")
        btn_del = QPushButton("Delete All Orphaned Items")
        btn_del.setStyleSheet("background-color: #c62828; color: white;")
        btn_cancel = QPushButton("Cancel")

        btn_box.addWidget(btn_move)
        btn_box.addWidget(btn_del)
        btn_box.addWidget(btn_cancel)
        layout.addLayout(btn_box)

        def do_move():
            idx = combo_dest.currentIndex()
            if 0 <= idx < len(dest_list):
                d = dest_list[idx]
                for o_idx in orphan_indices:
                    items[o_idx]["slot"] = d["slot"]
                    items[o_idx]["wearSlot"] = d["wearSlot"]
            dialog.accept()

        def do_del():
            for o_idx in sorted(orphan_indices, reverse=True):
                remove_item(self.data, o_idx)
            dialog.accept()

        btn_move.clicked.connect(do_move)
        btn_del.clicked.connect(do_del)
        btn_cancel.clicked.connect(dialog.reject)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._update_container_filter_options()
            self._update_destination_options()
            self.populate_table()
            self._on_table_selection_changed()

    def _on_repair_all(self):
        if not self.data:
            return
        repair_all_items(self.data)
        self.populate_table()
        self._on_table_selection_changed()
