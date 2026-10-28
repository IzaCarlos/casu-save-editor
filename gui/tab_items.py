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
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QBrush

from core.item_db import ITEM_IDS
from core.item_meta import (
    LIQUID_IDS,
    BATTERY_TYPES,
    BATTERY_CHARGES,
    MAGAZINE_DATA,
    GUN_DATA,
    CHAMBER_STATES,
    analyze_item_hierarchy,
    get_container_children,
    get_orphaned_indices,
    get_available_destinations,
    get_liquid_state,
    set_liquid_stack,
    refill_liquid,
    get_battery_state,
    set_battery_state,
    get_magazine_state,
    set_magazine_state,
    refill_magazine,
    get_gun_state,
    set_gun_state,
    refill_gun,
    calculate_item_weight,
    get_item_meta,
    is_liquid_container,
    is_battery_item,
    is_magazine_item,
    is_gun_item,
    is_storage_container,
    CONTAINER_IDS,
    CUSTOM_CONTAINER_IDS,
    CUSTOM_NON_CONTAINER_IDS,
    DYNAMIC_CONTAINER_IDS,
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

        self.lbl_total_weight = QLabel("Total Weight: 0.0 kg")
        self.lbl_total_weight.setStyleSheet("font-weight: bold; color: #f1fa8c; padding: 0 8px;")
        top_bar.addWidget(self.lbl_total_weight)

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

        self.btn_repair_all = QPushButton("Repair, Recharge & Refill All")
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
        self.table.setColumnCount(9)
        self.table.setHorizontalHeaderLabels([
            "Idx", "Item ID", "Location / Container", "Condition / Liquids / Battery",
            "Weight", "Slot", "Wear Slot", "Label", "Fav"
        ])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.itemSelectionChanged.connect(self._on_table_selection_changed)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.verticalHeader().setVisible(False)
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

        self.lbl_ins_orphan_warn = QLabel("")
        self.lbl_ins_orphan_warn.setStyleSheet("color: #ff5555; font-weight: bold;")
        self.lbl_ins_orphan_warn.setVisible(False)
        inspect_layout.addWidget(self.lbl_ins_orphan_warn)

        # shown instead of the editors when nothing is selected
        self.lbl_ins_placeholder = QLabel("Select an item in the table to edit it.")
        self.lbl_ins_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_ins_placeholder.setStyleSheet("color: #6272a4; padding: 18px;")
        inspect_layout.addWidget(self.lbl_ins_placeholder)

        # Multi-Liquid Controls in Inspector
        self.frame_ins_liquid = QFrame()
        liq_box_layout = QVBoxLayout(self.frame_ins_liquid)
        liq_box_layout.setContentsMargins(0, 0, 0, 0)
        liq_box_layout.setSpacing(4)

        liq_hdr = QHBoxLayout()
        self.lbl_ins_liq_info = QLabel("Liquids (0 / 0 ml):")
        self.lbl_ins_liq_info.setStyleSheet("font-weight: bold; color: #8be9fd;")
        liq_hdr.addWidget(self.lbl_ins_liq_info)

        self.btn_ins_add_liquid_layer = QPushButton("+ Add Liquid")
        self.btn_ins_add_liquid_layer.clicked.connect(self._on_ins_add_liquid_row)
        liq_hdr.addWidget(self.btn_ins_add_liquid_layer)

        self.btn_ins_refill_default = QPushButton("Refill to Default")
        self.btn_ins_refill_default.clicked.connect(self._on_ins_refill_default)
        liq_hdr.addWidget(self.btn_ins_refill_default)

        self.btn_ins_empty_liquids = QPushButton("Empty All")
        self.btn_ins_empty_liquids.clicked.connect(self._on_ins_empty_all_liquids)
        liq_hdr.addWidget(self.btn_ins_empty_liquids)
        liq_box_layout.addLayout(liq_hdr)

        self.table_liquids = QTableWidget()
        self.table_liquids.setColumnCount(3)
        self.table_liquids.setHorizontalHeaderLabels(["Liquid Type", "Amount (ml)", "Del"])
        self.table_liquids.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table_liquids.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table_liquids.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table_liquids.setMaximumHeight(90)
        liq_box_layout.addWidget(self.table_liquids)

        inspect_layout.addWidget(self.frame_ins_liquid)

        # Battery Controls in Inspector
        self.frame_ins_battery = QFrame()
        bat_layout = QHBoxLayout(self.frame_ins_battery)
        bat_layout.setContentsMargins(0, 0, 0, 0)

        bat_layout.addWidget(QLabel("Battery:"))
        self.combo_ins_bat_type = QComboBox()
        self.combo_ins_bat_type.addItems(["None", "smallbattery (50)", "mediumbattery (100)", "largebattery (300)"])
        self.combo_ins_bat_type.currentIndexChanged.connect(self._on_ins_battery_changed)
        bat_layout.addWidget(self.combo_ins_bat_type, 2)

        bat_layout.addWidget(QLabel("Charge (%):"))
        self.spin_ins_bat_charge = QDoubleSpinBox()
        self.spin_ins_bat_charge.setRange(0.0, 100.0)
        self.spin_ins_bat_charge.valueChanged.connect(self._on_ins_battery_changed)
        bat_layout.addWidget(self.spin_ins_bat_charge, 1)

        self.btn_ins_recharge = QPushButton("Recharge (100%)")
        self.btn_ins_recharge.clicked.connect(self._on_ins_recharge_battery)
        bat_layout.addWidget(self.btn_ins_recharge)

        self.lbl_ins_bat_warn = QLabel("")
        self.lbl_ins_bat_warn.setStyleSheet("color: #ff5555; font-weight: bold;")
        bat_layout.addWidget(self.lbl_ins_bat_warn)

        inspect_layout.addWidget(self.frame_ins_battery)

        # Magazine Ammo Controls in Inspector
        self.frame_ins_mag = QFrame()
        mag_layout = QHBoxLayout(self.frame_ins_mag)
        mag_layout.setContentsMargins(0, 0, 0, 0)

        self.lbl_ins_mag_info = QLabel("Ammo Rounds:")
        mag_layout.addWidget(self.lbl_ins_mag_info)

        self.spin_ins_mag_rounds = QSpinBox()
        self.spin_ins_mag_rounds.setRange(0, 100)
        self.spin_ins_mag_rounds.valueChanged.connect(self._on_ins_mag_rounds_edited)
        mag_layout.addWidget(self.spin_ins_mag_rounds)

        self.btn_ins_mag_refill = QPushButton("Refill (Max)")
        self.btn_ins_mag_refill.clicked.connect(self._on_ins_mag_refill)
        mag_layout.addWidget(self.btn_ins_mag_refill)

        self.btn_ins_mag_empty = QPushButton("Empty")
        self.btn_ins_mag_empty.clicked.connect(self._on_ins_mag_empty)
        mag_layout.addWidget(self.btn_ins_mag_empty)
        mag_layout.addStretch()

        inspect_layout.addWidget(self.frame_ins_mag)

        # Weapon / Firearm Controls in Inspector
        self.frame_ins_gun = QFrame()
        gun_vlayout = QVBoxLayout(self.frame_ins_gun)
        gun_vlayout.setContentsMargins(0, 0, 0, 0)
        gun_vlayout.setSpacing(4)

        # Gun Row 1: Magazine / Feed
        gun_row1 = QHBoxLayout()
        self.chk_ins_gun_has_mag = QCheckBox("Magazine Inserted")
        self.chk_ins_gun_has_mag.stateChanged.connect(self._on_ins_gun_has_mag_toggled)
        gun_row1.addWidget(self.chk_ins_gun_has_mag)

        self.lbl_ins_gun_mag_rounds = QLabel("Rounds in Mag:")
        gun_row1.addWidget(self.lbl_ins_gun_mag_rounds)

        self.spin_ins_gun_mag_rounds = QSpinBox()
        self.spin_ins_gun_mag_rounds.setRange(0, 100)
        self.spin_ins_gun_mag_rounds.valueChanged.connect(self._on_ins_gun_mag_rounds_edited)
        gun_row1.addWidget(self.spin_ins_gun_mag_rounds)

        self.btn_ins_gun_refill_mag = QPushButton("Load / Refill Mag")
        self.btn_ins_gun_refill_mag.clicked.connect(self._on_ins_gun_refill_mag)
        gun_row1.addWidget(self.btn_ins_gun_refill_mag)

        self.btn_ins_gun_eject_mag = QPushButton("Eject Mag")
        self.btn_ins_gun_eject_mag.clicked.connect(self._on_ins_gun_eject_mag)
        gun_row1.addWidget(self.btn_ins_gun_eject_mag)
        gun_row1.addStretch()
        gun_vlayout.addLayout(gun_row1)

        # Gun Row 2: Chamber & Action
        gun_row2 = QHBoxLayout()
        gun_row2.addWidget(QLabel("Chamber:"))
        self.combo_ins_gun_chamber = QComboBox()
        self.combo_ins_gun_chamber.addItems(["Live Round", "Spent Casing", "Empty Chamber"])
        self.combo_ins_gun_chamber.currentIndexChanged.connect(self._on_ins_gun_chamber_changed)
        gun_row2.addWidget(self.combo_ins_gun_chamber)

        self.chk_ins_gun_racked = QCheckBox("Slide / Bolt Racked")
        self.chk_ins_gun_racked.stateChanged.connect(self._on_ins_gun_racked_changed)
        gun_row2.addWidget(self.chk_ins_gun_racked)

        self.chk_ins_gun_safe = QCheckBox("Safety Engaged")
        self.chk_ins_gun_safe.stateChanged.connect(self._on_ins_gun_safe_changed)
        gun_row2.addWidget(self.chk_ins_gun_safe)
        gun_row2.addStretch()
        gun_vlayout.addLayout(gun_row2)

        inspect_layout.addWidget(self.frame_ins_gun)

        # Standard Condition Controls in Inspector
        self.frame_ins_cond = QFrame()
        cond_layout = QHBoxLayout(self.frame_ins_cond)
        cond_layout.setContentsMargins(0, 0, 0, 0)

        cond_layout.addWidget(QLabel("Condition (%):"))
        self.spin_ins_cond = QDoubleSpinBox()
        self.spin_ins_cond.setRange(0.0, 100.0)
        self.spin_ins_cond.setValue(100.0)
        self.spin_ins_cond.valueChanged.connect(self._on_ins_cond_edited)
        cond_layout.addWidget(self.spin_ins_cond)
        cond_layout.addStretch()

        inspect_layout.addWidget(self.frame_ins_cond)

        # label + favourite apply to every item type
        self.frame_ins_common = QFrame()
        common_layout = QHBoxLayout(self.frame_ins_common)
        common_layout.setContentsMargins(0, 0, 0, 0)

        common_layout.addWidget(QLabel("Label:"))
        self.txt_ins_label = QLineEdit()
        self.txt_ins_label.textChanged.connect(self._on_ins_label_edited)
        common_layout.addWidget(self.txt_ins_label)

        self.chk_ins_fav = QCheckBox("Favourited")
        self.chk_ins_fav.stateChanged.connect(self._on_ins_fav_edited)
        common_layout.addWidget(self.chk_ins_fav)

        self.chk_ins_container = QCheckBox("Storage Container")
        self.chk_ins_container.setToolTip("Mark this item as a container so other items can be placed inside it")
        self.chk_ins_container.stateChanged.connect(self._on_ins_container_toggled)
        common_layout.addWidget(self.chk_ins_container)

        inspect_layout.addWidget(self.frame_ins_common)
        inspect_layout.addStretch()

        # start in the empty state
        for f in (
            self.frame_ins_liquid,
            self.frame_ins_battery,
            self.frame_ins_mag,
            self.frame_ins_gun,
            self.frame_ins_cond,
            self.frame_ins_common,
        ):
            f.setVisible(False)
        self.combo_ins_dest.setEnabled(False)

        bottom_layout.addWidget(self.inspect_box, 4)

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

        # Add Row 2: dynamic contents
        self.add_row2 = QHBoxLayout()
        self.lbl_add_stat = QLabel("Condition (%):")
        self.add_row2.addWidget(self.lbl_add_stat)

        self.spin_add_cond = QDoubleSpinBox()
        self.spin_add_cond.setRange(0.0, 100.0)
        self.spin_add_cond.setValue(100.0)
        self.add_row2.addWidget(self.spin_add_cond)

        self.lbl_add_preview = QLabel("")
        self.lbl_add_preview.setStyleSheet("color: #8be9fd;")
        self.add_row2.addWidget(self.lbl_add_preview, 2)

        self.btn_add_item = QPushButton("Add Item")
        self.btn_add_item.setStyleSheet("font-weight: bold; background-color: #2e7d32; color: white;")
        self.btn_add_item.clicked.connect(self._on_add_item)
        self.add_row2.addWidget(self.btn_add_item)

        add_layout.addLayout(self.add_row2)
        add_layout.addStretch()
        bottom_layout.addWidget(self.add_box, 3)

        splitter.addWidget(bottom_widget)
        splitter.setSizes([450, 160])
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

    def _format_status(self, item: dict, comp: dict) -> tuple[str, str]:
        item_id = item.get("id", "")
        if is_liquid_container(item_id, comp):
            lstate = get_liquid_state(item, comp)
            stack = lstate["stack"]
            cap = lstate["capacity"]
            total = lstate["total_amount"]
            if not stack or total <= 0.0:
                return f"Liquid: EMPTY (0 / {cap:.0f} ml)", "#ff5555"
            if len(stack) == 1:
                return f"Liquid: {stack[0]['liquidId']} ({stack[0]['amount']:.1f} / {cap:.0f} ml)", "#50fa7b"
            summary = ", ".join(f"{s['liquidId']} ({s['amount']:.0f})" for s in stack)
            return f"Liquid [{len(stack)}]: {summary} [{total:.0f}/{cap:.0f} ml]", "#50fa7b"

        if is_battery_item(item_id, comp):
            bstate = get_battery_state(item, comp)
            btype = bstate["battery_type"] or "No battery"
            ch_pct = bstate["charge_pct"]
            if item_id == "gravbag" and ch_pct <= 0.5:
                return f"Battery: {btype} ({ch_pct:.1f}%) ⚠️ EXPLOSIVE!", "#ff5555"
            return f"Battery: {btype} ({ch_pct:.1f}%)", "#8be9fd"

        if is_magazine_item(item_id, comp):
            mstate = get_magazine_state(item, comp)
            r = mstate["rounds"]
            mr = mstate["max_rounds"]
            ri = mstate["round_item"]
            if r <= 0:
                return f"Ammo: EMPTY (0 / {mr})", "#ff5555"
            color = "#50fa7b" if r == mr else "#ffb86c"
            return f"Ammo: {r} / {mr} ({ri})", color

        if is_gun_item(item_id, comp):
            gstate = get_gun_state(item, comp)
            ch_names = {0: "Live", 1: "Spent", 2: "Empty"}
            ch_str = ch_names.get(gstate["round_in_chamber"], "Empty")
            cond_str = f"Dur: {float(item.get('condition', 1.0)) * 100.0:.0f}%"

            if gstate["feed_type"] == "Mag":
                if gstate["has_mag"]:
                    rm = gstate["rounds_in_mag"]
                    mc = gstate["mag_capacity"]
                    color = "#50fa7b" if rm > 0 else "#ffb86c"
                    return f"Mag: {rm}/{mc} | Ch: {ch_str} | {cond_str}", color
                else:
                    return f"No Mag | Ch: {ch_str} | {cond_str}", "#bd93f9"
            else:
                rm = gstate["rounds_in_mag"]
                mc = gstate["mag_capacity"]
                color = "#50fa7b" if rm > 0 else "#ffb86c"
                return f"Tube: {rm}/{mc} | Ch: {ch_str} | {cond_str}", color

        cond_pct = float(item.get("condition", 1.0)) * 100.0
        return f"{cond_pct:.1f}%", "#f8f8f2"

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

        total_weight = sum(calculate_item_weight(it) for it in items)
        self.lbl_total_weight.setText(f"Total Weight: {total_weight:.2f} kg")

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
            weight = calculate_item_weight(item)

            status_text, status_color = self._format_status(item, comp)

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

            # Col 1: ID
            it_id = QTableWidgetItem(item_id)
            if is_orphan:
                it_id.setForeground(QBrush(QColor("#ff5555")))
            elif h_info.get("is_container"):
                it_id.setForeground(QBrush(QColor("#ff79c6")))
            self.table.setItem(row, 1, it_id)

            # Col 2: Location
            if is_orphan:
                loc_item = QTableWidgetItem(loc_label)
                loc_item.setForeground(QBrush(QColor("#ffb86c")))
            elif depth > 0:
                loc_item = QTableWidgetItem(f"   ↳ {loc_label}")
                loc_item.setForeground(QBrush(QColor("#8be9fd")))
            else:
                loc_item = QTableWidgetItem(f"■ {loc_label}")
                loc_item.setForeground(QBrush(QColor("#f1fa8c")))
            loc_item.setFlags(loc_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 2, loc_item)

            # Col 3: Status / Liquids / Battery
            stat_item = QTableWidgetItem(status_text)
            stat_item.setForeground(QBrush(QColor(status_color)))
            self.table.setItem(row, 3, stat_item)

            # Col 4: Weight
            w_item = QTableWidgetItem(f"{weight:.2f} kg")
            w_item.setFlags(w_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 4, w_item)

            # Col 5: Slot
            self.table.setItem(row, 5, QTableWidgetItem(str(item.get("slot", 0))))

            # Col 6: Wear Slot
            wear = item.get("wearSlot")
            self.table.setItem(row, 6, QTableWidgetItem(str(wear if wear is not None else "")))

            # Col 7: Label
            self.table.setItem(row, 7, QTableWidgetItem(label))

            # Col 8: Favourite
            fav = "Yes" if item.get("favourited") else "No"
            self.table.setItem(row, 8, QTableWidgetItem(fav))

        self._is_updating = False

    def _update_single_row_display(self, row: int):
        # Updates row cells in place without wiping table or stealing focus!
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if not (0 <= row < len(items)):
            return

        item = items[row]
        comp = comps[row] if row < len(comps) else {}
        status_text, status_color = self._format_status(item, comp)

        stat_item = self.table.item(row, 3)
        if stat_item:
            stat_item.setText(status_text)
            stat_item.setForeground(QBrush(QColor(status_color)))

        weight = calculate_item_weight(item)
        w_item = self.table.item(row, 4)
        if w_item:
            w_item.setText(f"{weight:.2f} kg")

        total_weight = sum(calculate_item_weight(it) for it in items)
        self.lbl_total_weight.setText(f"Total Weight: {total_weight:.2f} kg")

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
            for f in (
                self.frame_ins_liquid,
                self.frame_ins_battery,
                self.frame_ins_mag,
                self.frame_ins_gun,
                self.frame_ins_cond,
                self.frame_ins_common,
            ):
                f.setVisible(False)
            self.lbl_ins_placeholder.setVisible(True)
            self.combo_ins_dest.setEnabled(False)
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
            parent_idx = h_info.get("parent_idx")
            for idx, d in enumerate(getattr(self, "dest_list", [])):
                if (
                    d.get("slot") == target_slot
                    and d.get("wearSlot") == target_wear
                    and d.get("container_idx") == parent_idx
                ):
                    self.combo_ins_dest.blockSignals(True)
                    self.combo_ins_dest.setCurrentIndex(idx)
                    self.combo_ins_dest.blockSignals(False)
                    break

        is_liq = is_liquid_container(item_id, comp)
        is_bat = is_battery_item(item_id, comp)
        is_mag = is_magazine_item(item_id, comp)
        is_gun = is_gun_item(item_id, comp)

        self.frame_ins_liquid.setVisible(is_liq)
        self.frame_ins_battery.setVisible(is_bat)
        self.frame_ins_mag.setVisible(is_mag)
        self.frame_ins_gun.setVisible(is_gun)
        self.frame_ins_cond.setVisible(not is_liq and not is_bat)
        self.frame_ins_common.setVisible(True)
        self.lbl_ins_placeholder.setVisible(False)
        self.combo_ins_dest.setEnabled(True)

        if is_liq:
            self._populate_inspector_liquids(item, comp)

        if is_bat:
            bstate = get_battery_state(item, comp)
            btype = bstate["battery_type"]
            self.combo_ins_bat_type.blockSignals(True)
            if btype == "smallbattery":
                self.combo_ins_bat_type.setCurrentIndex(1)
            elif btype == "mediumbattery":
                self.combo_ins_bat_type.setCurrentIndex(2)
            elif btype == "largebattery":
                self.combo_ins_bat_type.setCurrentIndex(3)
            else:
                self.combo_ins_bat_type.setCurrentIndex(0)
            self.combo_ins_bat_type.blockSignals(False)

            self.spin_ins_bat_charge.blockSignals(True)
            self.spin_ins_bat_charge.setValue(bstate["charge_pct"])
            self.spin_ins_bat_charge.blockSignals(False)

            if item_id == "gravbag" and bstate["charge_pct"] <= 0.5:
                self.lbl_ins_bat_warn.setText("⚠️ DANGER: Empty grav bag explodes!")
            else:
                self.lbl_ins_bat_warn.setText("")

        if is_mag:
            mstate = get_magazine_state(item, comp)
            self.lbl_ins_mag_info.setText(f"Rounds ({mstate['round_item']}):")
            self.spin_ins_mag_rounds.blockSignals(True)
            self.spin_ins_mag_rounds.setRange(0, mstate["max_rounds"])
            self.spin_ins_mag_rounds.setValue(mstate["rounds"])
            self.spin_ins_mag_rounds.blockSignals(False)

        if is_gun:
            gstate = get_gun_state(item, comp)
            is_direct = (gstate["feed_type"] == "Direct")
            self.chk_ins_gun_has_mag.setVisible(not is_direct)
            self.btn_ins_gun_eject_mag.setVisible(not is_direct)

            if is_direct:
                self.lbl_ins_gun_mag_rounds.setText(f"Rounds in Tube ({gstate['round_item']}):")
                self.btn_ins_gun_refill_mag.setText("Refill Tube")
                self.spin_ins_gun_mag_rounds.setEnabled(True)
            else:
                self.lbl_ins_gun_mag_rounds.setText(f"Rounds in Mag ({gstate['round_item']}):")
                self.btn_ins_gun_refill_mag.setText("Load / Refill Mag")
                self.spin_ins_gun_mag_rounds.setEnabled(gstate["has_mag"])

            self.chk_ins_gun_has_mag.blockSignals(True)
            self.chk_ins_gun_has_mag.setChecked(gstate["has_mag"])
            self.chk_ins_gun_has_mag.blockSignals(False)

            self.spin_ins_gun_mag_rounds.blockSignals(True)
            self.spin_ins_gun_mag_rounds.setRange(0, gstate["mag_capacity"])
            self.spin_ins_gun_mag_rounds.setValue(gstate["rounds_in_mag"])
            self.spin_ins_gun_mag_rounds.blockSignals(False)

            self.combo_ins_gun_chamber.blockSignals(True)
            self.combo_ins_gun_chamber.setCurrentIndex(max(0, min(2, gstate["round_in_chamber"])))
            self.combo_ins_gun_chamber.blockSignals(False)

            self.chk_ins_gun_racked.blockSignals(True)
            self.chk_ins_gun_racked.setChecked(gstate["racked"])
            self.chk_ins_gun_racked.blockSignals(False)

            self.chk_ins_gun_safe.blockSignals(True)
            self.chk_ins_gun_safe.setChecked(gstate["safe"])
            self.chk_ins_gun_safe.blockSignals(False)

        if not is_liq and not is_bat:
            self.spin_ins_cond.blockSignals(True)
            self.spin_ins_cond.setValue(float(item.get("condition", 1.0)) * 100.0)
            self.spin_ins_cond.blockSignals(False)

        self.txt_ins_label.blockSignals(True)
        self.txt_ins_label.setText(str(item.get("label", "")))
        self.txt_ins_label.blockSignals(False)

        self.chk_ins_fav.blockSignals(True)
        self.chk_ins_fav.setChecked(bool(item.get("favourited", False)))
        self.chk_ins_fav.blockSignals(False)

        self.chk_ins_container.blockSignals(True)
        is_cont = is_storage_container(item_id)
        if row < len(hierarchy):
            is_cont = is_cont or bool(hierarchy[row].get("is_container", False))
        self.chk_ins_container.setChecked(bool(is_cont))
        self.chk_ins_container.blockSignals(False)

        self._is_updating = False

    def _populate_inspector_liquids(self, item: dict, comp: dict):
        lstate = get_liquid_state(item, comp)
        stack = lstate["stack"]
        cap = lstate["capacity"]
        total = lstate["total_amount"]
        self.lbl_ins_liq_info.setText(f"Liquids ({total:.1f} / {cap:.0f} ml):")

        self.table_liquids.blockSignals(True)
        self.table_liquids.setRowCount(len(stack))

        for s_idx, s in enumerate(stack):
            # Liquid combo
            combo = QComboBox()
            combo.setEditable(True)
            combo.addItems(LIQUID_IDS)
            c_comp = QCompleter(LIQUID_IDS, self)
            c_comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            combo.setCompleter(c_comp)
            idx = combo.findText(s["liquidId"])
            if idx >= 0:
                combo.setCurrentIndex(idx)
            else:
                combo.setCurrentText(s["liquidId"])
            combo.currentIndexChanged.connect(lambda _, r=s_idx: self._on_liquid_row_edited(r))
            self.table_liquids.setCellWidget(s_idx, 0, combo)

            # Amount spinbox
            spin = QDoubleSpinBox()
            spin.setRange(0.0, cap)
            spin.setValue(s["amount"])
            spin.valueChanged.connect(lambda _, r=s_idx: self._on_liquid_row_edited(r))
            self.table_liquids.setCellWidget(s_idx, 1, spin)

            # Delete button
            btn_del = QPushButton("X")
            btn_del.setStyleSheet("color: red; font-weight: bold; padding: 2px;")
            btn_del.clicked.connect(lambda _, r=s_idx: self._on_liquid_row_delete(r))
            self.table_liquids.setCellWidget(s_idx, 2, btn_del)

        self.table_liquids.blockSignals(False)

    def _on_liquid_row_edited(self, row_idx: int):
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if not (0 <= row < len(items)):
            return

        new_stack = []
        for r in range(self.table_liquids.rowCount()):
            combo = self.table_liquids.cellWidget(r, 0)
            spin = self.table_liquids.cellWidget(r, 1)
            if combo and spin:
                new_stack.append({"liquidId": combo.currentText().strip(), "amount": spin.value()})

        set_liquid_stack(items[row], comps[row], new_stack)
        total = sum(s["amount"] for s in new_stack)
        meta = get_item_meta(items[row].get("id", ""))
        cap = float(meta.get("capacity", 100.0))
        self.lbl_ins_liq_info.setText(f"Liquids ({total:.1f} / {cap:.0f} ml):")
        self._update_single_row_display(row)

    def _on_liquid_row_delete(self, row_idx: int):
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if not (0 <= row < len(items)):
            return

        lstate = get_liquid_state(items[row], comps[row])
        stack = lstate["stack"]
        if 0 <= row_idx < len(stack):
            stack.pop(row_idx)
            set_liquid_stack(items[row], comps[row], stack)
            self._populate_inspector_liquids(items[row], comps[row])
            self._update_single_row_display(row)

    def _on_ins_add_liquid_row(self):
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if not (0 <= row < len(items)):
            return

        lstate = get_liquid_state(items[row], comps[row])
        stack = lstate["stack"]
        cap = lstate["capacity"]
        total = lstate["total_amount"]
        rem = max(0.0, cap - total)
        def_liq = "water" if not stack else "saline"

        stack.append({"liquidId": def_liq, "amount": rem})
        set_liquid_stack(items[row], comps[row], stack)
        self._populate_inspector_liquids(items[row], comps[row])
        self._update_single_row_display(row)

    def _on_ins_refill_default(self):
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if 0 <= row < len(items):
            refill_liquid(items[row], comps[row])
            self._populate_inspector_liquids(items[row], comps[row])
            self._update_single_row_display(row)

    def _on_ins_empty_all_liquids(self):
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if 0 <= row < len(items):
            set_liquid_stack(items[row], comps[row], [])
            self._populate_inspector_liquids(items[row], comps[row])
            self._update_single_row_display(row)

    def _on_ins_battery_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if not (0 <= row < len(items)):
            return

        idx = self.combo_ins_bat_type.currentIndex()
        b_type = ["", "smallbattery", "mediumbattery", "largebattery"][idx]
        ch_pct = self.spin_ins_bat_charge.value()
        set_battery_state(items[row], comps[row], b_type, ch_pct)

        if items[row].get("id") == "gravbag" and ch_pct <= 0.5:
            self.lbl_ins_bat_warn.setText("⚠️ DANGER: Empty grav bag explodes!")
        else:
            self.lbl_ins_bat_warn.setText("")

        self._update_single_row_display(row)

    def _on_ins_recharge_battery(self):
        self.spin_ins_bat_charge.setValue(100.0)
        self._on_ins_battery_changed()

    def _on_ins_mag_rounds_edited(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if not (0 <= row < len(items)):
            return
        set_magazine_state(items[row], comps[row], rounds=self.spin_ins_mag_rounds.value())
        self._update_single_row_display(row)

    def _on_ins_mag_refill(self):
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if 0 <= row < len(items):
            refill_magazine(items[row], comps[row])
            mstate = get_magazine_state(items[row], comps[row])
            self.spin_ins_mag_rounds.blockSignals(True)
            self.spin_ins_mag_rounds.setValue(mstate["rounds"])
            self.spin_ins_mag_rounds.blockSignals(False)
            self._update_single_row_display(row)

    def _on_ins_mag_empty(self):
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if 0 <= row < len(items):
            set_magazine_state(items[row], comps[row], rounds=0)
            self.spin_ins_mag_rounds.blockSignals(True)
            self.spin_ins_mag_rounds.setValue(0)
            self.spin_ins_mag_rounds.blockSignals(False)
            self._update_single_row_display(row)

    def _on_ins_gun_has_mag_toggled(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if not (0 <= row < len(items)):
            return
        has_mag = self.chk_ins_gun_has_mag.isChecked()
        self.spin_ins_gun_mag_rounds.setEnabled(has_mag)
        gstate = get_gun_state(items[row], comps[row])
        rounds = gstate["rounds_in_mag"]
        if not has_mag:
            rounds = 0
            self.spin_ins_gun_mag_rounds.blockSignals(True)
            self.spin_ins_gun_mag_rounds.setValue(0)
            self.spin_ins_gun_mag_rounds.blockSignals(False)
        elif rounds == 0:
            rounds = gstate["mag_capacity"]
            self.spin_ins_gun_mag_rounds.blockSignals(True)
            self.spin_ins_gun_mag_rounds.setValue(rounds)
            self.spin_ins_gun_mag_rounds.blockSignals(False)

        set_gun_state(
            items[row],
            comps[row],
            has_mag=has_mag,
            rounds_in_mag=rounds,
            round_in_chamber=self.combo_ins_gun_chamber.currentIndex(),
            safe=self.chk_ins_gun_safe.isChecked(),
            racked=self.chk_ins_gun_racked.isChecked(),
        )
        self._update_single_row_display(row)

    def _on_ins_gun_mag_rounds_edited(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if not (0 <= row < len(items)):
            return
        gstate = get_gun_state(items[row], comps[row])
        is_direct = (gstate["feed_type"] == "Direct")
        has_mag = True if is_direct else self.chk_ins_gun_has_mag.isChecked()
        rounds = self.spin_ins_gun_mag_rounds.value()
        set_gun_state(
            items[row],
            comps[row],
            has_mag=has_mag,
            rounds_in_mag=rounds,
            round_in_chamber=self.combo_ins_gun_chamber.currentIndex(),
            safe=self.chk_ins_gun_safe.isChecked(),
            racked=self.chk_ins_gun_racked.isChecked(),
        )
        self._update_single_row_display(row)

    def _on_ins_gun_refill_mag(self):
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if not (0 <= row < len(items)):
            return
        gstate = get_gun_state(items[row], comps[row])
        has_mag = True
        rounds = gstate["mag_capacity"]

        self.chk_ins_gun_has_mag.blockSignals(True)
        self.chk_ins_gun_has_mag.setChecked(True)
        self.chk_ins_gun_has_mag.blockSignals(False)

        self.spin_ins_gun_mag_rounds.setEnabled(True)
        self.spin_ins_gun_mag_rounds.blockSignals(True)
        self.spin_ins_gun_mag_rounds.setValue(rounds)
        self.spin_ins_gun_mag_rounds.blockSignals(False)

        set_gun_state(
            items[row],
            comps[row],
            has_mag=has_mag,
            rounds_in_mag=rounds,
            round_in_chamber=self.combo_ins_gun_chamber.currentIndex(),
            safe=self.chk_ins_gun_safe.isChecked(),
            racked=self.chk_ins_gun_racked.isChecked(),
        )
        self._update_single_row_display(row)

    def _on_ins_gun_eject_mag(self):
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if not (0 <= row < len(items)):
            return
        self.chk_ins_gun_has_mag.blockSignals(True)
        self.chk_ins_gun_has_mag.setChecked(False)
        self.chk_ins_gun_has_mag.blockSignals(False)

        self.spin_ins_gun_mag_rounds.setEnabled(False)
        self.spin_ins_gun_mag_rounds.blockSignals(True)
        self.spin_ins_gun_mag_rounds.setValue(0)
        self.spin_ins_gun_mag_rounds.blockSignals(False)

        set_gun_state(
            items[row],
            comps[row],
            has_mag=False,
            rounds_in_mag=0,
            round_in_chamber=self.combo_ins_gun_chamber.currentIndex(),
            safe=self.chk_ins_gun_safe.isChecked(),
            racked=self.chk_ins_gun_racked.isChecked(),
        )
        self._update_single_row_display(row)

    def _on_ins_gun_chamber_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if not (0 <= row < len(items)):
            return
        gstate = get_gun_state(items[row], comps[row])
        is_direct = (gstate["feed_type"] == "Direct")
        has_mag = True if is_direct else self.chk_ins_gun_has_mag.isChecked()
        ch_idx = self.combo_ins_gun_chamber.currentIndex()
        set_gun_state(
            items[row],
            comps[row],
            has_mag=has_mag,
            rounds_in_mag=self.spin_ins_gun_mag_rounds.value(),
            round_in_chamber=ch_idx,
            safe=self.chk_ins_gun_safe.isChecked(),
            racked=self.chk_ins_gun_racked.isChecked(),
        )
        self._update_single_row_display(row)

    def _on_ins_gun_racked_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if not (0 <= row < len(items)):
            return
        gstate = get_gun_state(items[row], comps[row])
        is_direct = (gstate["feed_type"] == "Direct")
        has_mag = True if is_direct else self.chk_ins_gun_has_mag.isChecked()
        set_gun_state(
            items[row],
            comps[row],
            has_mag=has_mag,
            rounds_in_mag=self.spin_ins_gun_mag_rounds.value(),
            round_in_chamber=self.combo_ins_gun_chamber.currentIndex(),
            safe=self.chk_ins_gun_safe.isChecked(),
            racked=self.chk_ins_gun_racked.isChecked(),
        )
        self._update_single_row_display(row)

    def _on_ins_gun_safe_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if not (0 <= row < len(items)):
            return
        gstate = get_gun_state(items[row], comps[row])
        is_direct = (gstate["feed_type"] == "Direct")
        has_mag = True if is_direct else self.chk_ins_gun_has_mag.isChecked()
        set_gun_state(
            items[row],
            comps[row],
            has_mag=has_mag,
            rounds_in_mag=self.spin_ins_gun_mag_rounds.value(),
            round_in_chamber=self.combo_ins_gun_chamber.currentIndex(),
            safe=self.chk_ins_gun_safe.isChecked(),
            racked=self.chk_ins_gun_racked.isChecked(),
        )
        self._update_single_row_display(row)

    def _on_ins_cond_edited(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        if 0 <= row < len(items):
            items[row]["condition"] = self.spin_ins_cond.value() / 100.0
            self._update_single_row_display(row)

    def _on_ins_label_edited(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        if 0 <= row < len(items):
            items[row]["label"] = self.txt_ins_label.text().strip()
            item_tbl = self.table.item(row, 7)
            if item_tbl:
                item_tbl.setText(items[row]["label"])

    def _on_ins_fav_edited(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        if 0 <= row < len(items):
            fav = self.chk_ins_fav.isChecked()
            items[row]["favourited"] = fav
            item_tbl = self.table.item(row, 8)
            if item_tbl:
                item_tbl.setText("Yes" if fav else "No")

    def _on_ins_container_toggled(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        if not (0 <= row < len(items)):
            return
        item_id = items[row].get("id", "")
        if not item_id:
            return
        is_checked = self.chk_ins_container.isChecked()
        if is_checked:
            CUSTOM_CONTAINER_IDS.add(item_id)
            CUSTOM_NON_CONTAINER_IDS.discard(item_id)
            DYNAMIC_CONTAINER_IDS.add(item_id)
        else:
            CUSTOM_CONTAINER_IDS.discard(item_id)
            CUSTOM_NON_CONTAINER_IDS.add(item_id)
            DYNAMIC_CONTAINER_IDS.discard(item_id)

        self._update_container_filter_options()
        self._update_destination_options()
        self.populate_table()
        self.table.setCurrentCell(row, 1)

    def _on_ins_dest_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        items = self.data.get("items", [])
        comps = self.data.get("itemComponents", [])
        if not (0 <= row < len(items)):
            return

        idx = self.combo_ins_dest.currentIndex()
        dest_list = getattr(self, "dest_list", [])
        if 0 <= idx < len(dest_list):
            d = dest_list[idx]
            items[row]["slot"] = d["slot"]
            items[row]["wearSlot"] = d["wearSlot"]

            c_idx = d.get("container_idx")
            if c_idx is not None and row < c_idx:
                it = items.pop(row)
                cp = comps.pop(row) if row < len(comps) else {}
                items.insert(c_idx, it)
                comps.insert(c_idx, cp)
                row = c_idx

            self._update_container_filter_options()
            self._update_destination_options()
            self.populate_table()
            self.table.setCurrentCell(row, 1)

    def _on_add_item_selection_changed(self):
        item_id = self.combo_add_item.currentText().strip()
        if not item_id:
            return

        meta = get_item_meta(item_id)
        is_liq = is_liquid_container(item_id)
        is_bat = is_battery_item(item_id)
        is_mag = is_magazine_item(item_id)
        is_gun = is_gun_item(item_id)

        if "wearSlot" in meta:
            target_wear = meta["wearSlot"]
            for idx, d in enumerate(getattr(self, "dest_list", [])):
                if d.get("wearSlot") == target_wear and d.get("slot") == -1 and d.get("container_idx") is None:
                    self.combo_add_dest.setCurrentIndex(idx)
                    break

        if is_liq:
            self.lbl_add_stat.setText("Liquid Contents:")
            self.spin_add_cond.setVisible(False)
            def_contents = meta.get("defaultContents", [])
            cap = float(meta.get("capacity", 100.0))
            if def_contents:
                descr = ", ".join(f"{s['liquidId']} ({s['amount']:.0f})" for s in def_contents)
                self.lbl_add_preview.setText(f"Preset [{len(def_contents)}]: {descr} ({cap:.0f} ml)")
            else:
                self.lbl_add_preview.setText(f"Capacity: {cap:.0f} ml (Full)")
            self.lbl_add_preview.setVisible(True)
        elif is_bat:
            self.lbl_add_stat.setText("Battery:")
            self.spin_add_cond.setVisible(True)
            self.spin_add_cond.setValue(100.0)
            b_type = "largebattery" if item_id == "gravbag" else "mediumbattery"
            self.lbl_add_preview.setText(f"Preset: {b_type} (100% Charge)")
            self.lbl_add_preview.setVisible(True)
        elif is_mag:
            self.lbl_add_stat.setText("Ammo:")
            self.spin_add_cond.setVisible(True)
            self.spin_add_cond.setValue(100.0)
            m_info = MAGAZINE_DATA.get(item_id, {})
            max_r = m_info.get("maxRounds", 30)
            ri = m_info.get("roundItem", "ammo")
            self.lbl_add_preview.setText(f"Preset: {max_r} rounds ({ri})")
            self.lbl_add_preview.setVisible(True)
        elif is_gun:
            self.lbl_add_stat.setText("Durability (%):")
            self.spin_add_cond.setVisible(True)
            self.spin_add_cond.setValue(100.0)
            g_info = GUN_DATA.get(item_id, {})
            mc = g_info.get("magCapacity", 30)
            ri = g_info.get("roundItem", "round")
            if g_info.get("feedType") == "Direct":
                self.lbl_add_preview.setText(f"Preset: Full Tube ({mc} {ri}) + Chambered Live Round")
            else:
                self.lbl_add_preview.setText(f"Preset: Loaded Mag ({mc} {ri}) + Chambered Live Round")
            self.lbl_add_preview.setVisible(True)
        else:
            self.lbl_add_stat.setText("Condition (%):")
            self.spin_add_cond.setVisible(True)
            self.spin_add_cond.setValue(100.0)
            weight = meta.get("weight", 1.0)
            self.lbl_add_preview.setText(f"Base Weight: {weight:.2f} kg")
            self.lbl_add_preview.setVisible(True)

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

        meta = get_item_meta(item_id)
        is_liq = is_liquid_container(item_id)
        is_bat = is_battery_item(item_id)
        is_mag = is_magazine_item(item_id)
        is_gun = is_gun_item(item_id)

        if is_liq:
            add_item(self.data, item_id, condition=1.0, slot=slot, wear_slot=wear_slot)
        elif is_bat:
            cond = self.spin_add_cond.value() / 100.0
            b_type = "largebattery" if item_id == "gravbag" else "mediumbattery"
            add_item(self.data, item_id, condition=cond, slot=slot, wear_slot=wear_slot, battery_type=b_type)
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
            item_id = orig.get("id", "splint")

            if is_liquid_container(item_id, orig_comp):
                lstate = get_liquid_state(orig, orig_comp)
                add_item(
                    self.data,
                    item_id=item_id,
                    condition=orig.get("condition", 1.0),
                    slot=orig.get("slot", 0),
                    wear_slot=orig.get("wearSlot"),
                    label=orig.get("label", ""),
                    swatch=orig.get("swatch", 0),
                    liquid_stack=lstate["stack"],
                )
            elif is_battery_item(item_id, orig_comp):
                bstate = get_battery_state(orig, orig_comp)
                add_item(
                    self.data,
                    item_id=item_id,
                    condition=orig.get("condition", 1.0),
                    slot=orig.get("slot", 0),
                    wear_slot=orig.get("wearSlot"),
                    label=orig.get("label", ""),
                    swatch=orig.get("swatch", 0),
                    battery_type=bstate["battery_type"],
                )
            elif is_magazine_item(item_id, orig_comp):
                mstate = get_magazine_state(orig, orig_comp)
                add_item(
                    self.data,
                    item_id=item_id,
                    condition=orig.get("condition", 1.0),
                    slot=orig.get("slot", 0),
                    wear_slot=orig.get("wearSlot"),
                    label=orig.get("label", ""),
                    swatch=orig.get("swatch", 0),
                    ammo_rounds=mstate["rounds"],
                )
            elif is_gun_item(item_id, orig_comp):
                gstate = get_gun_state(orig, orig_comp)
                add_item(
                    self.data,
                    item_id=item_id,
                    condition=orig.get("condition", 1.0),
                    slot=orig.get("slot", 0),
                    wear_slot=orig.get("wearSlot"),
                    label=orig.get("label", ""),
                    swatch=orig.get("swatch", 0),
                    has_mag=gstate["has_mag"],
                    rounds_in_mag=gstate["rounds_in_mag"],
                    round_in_chamber=gstate["round_in_chamber"],
                )
            else:
                add_item(
                    self.data,
                    item_id=item_id,
                    condition=orig.get("condition", 1.0),
                    slot=orig.get("slot", 0),
                    wear_slot=orig.get("wearSlot"),
                    label=orig.get("label", ""),
                    swatch=orig.get("swatch", 0),
                )

            self._update_container_filter_options()
            self._update_destination_options()
            self.populate_table()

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
                for c in children_indices:
                    items[c]["slot"] = 0
                    items[c]["wearSlot"] = None
                remove_item(self.data, row)
            elif clicked == btn_del_all:
                all_to_del = sorted([row] + children_indices, reverse=True)
                for idx in all_to_del:
                    remove_item(self.data, idx)
        else:
            remove_item(self.data, row)

        self._update_container_filter_options()
        self._update_destination_options()
        self.populate_table()
        self._on_table_selection_changed()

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
