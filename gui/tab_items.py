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
    QHeaderView,
    QCompleter,
    QGroupBox,
    QSplitter,
    QFrame,
    QCheckBox,
    QMessageBox,
    QDialog,
    QMenu,
    QInputDialog,
)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QColor, QBrush, QPixmap, QIcon

from core.constants import safe_int, safe_float, safe_bool, SWATCH_COLORS, SWATCH_NAMES, parse_dynamic_value
from core.item_db import ITEM_IDS
from core.item_meta import (
    LIQUID_IDS,
    MAGAZINE_DATA,
    GUN_DATA,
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
    CUSTOM_CONTAINER_IDS,
    CUSTOM_NON_CONTAINER_IDS,
    DYNAMIC_CONTAINER_IDS,
)
from core.modifier import repair_all_items, add_item, remove_item
from gui.widgets import int_spin, float_spin, get_item_icon, get_liquid_icon, setup_searchable_combo, attach_three_state_sorting

ORPHAN_FILTER_TEXT = "Orphaned Items (Missing Container)"


class ItemsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = None
        self._is_updating = False
        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        top_bar = QHBoxLayout()
        top_bar.setSpacing(8)

        top_bar.addWidget(QLabel("Container Filter:"))
        self.combo_filter_container = QComboBox()
        self.combo_filter_container.addItem("All Items")
        self.combo_filter_container.currentIndexChanged.connect(self._apply_filter)
        top_bar.addWidget(self.combo_filter_container, 2)

        top_bar.addWidget(QLabel("Search:"))
        self.txt_filter = QLineEdit()
        self.txt_filter.setPlaceholderText("Filter by ID, label, liquid, or container...")
        self.txt_filter.setClearButtonEnabled(True)
        self.txt_filter.textChanged.connect(self._apply_filter)
        top_bar.addWidget(self.txt_filter, 2)

        self.lbl_total_weight = QLabel("0 items | 0.00 kg")
        self.lbl_total_weight.setStyleSheet("font-weight: 600; color: #facc15; padding: 0 8px;")
        top_bar.addWidget(self.lbl_total_weight)

        self.btn_fix_orphans = QPushButton("Fix Orphaned Items")
        self.btn_fix_orphans.setStyleSheet(
            "QPushButton { background-color: #dc2626; border-color: #ef4444; color: #ffffff; font-weight: 600; }"
            "QPushButton:hover { background-color: #ef4444; }"
        )
        self.btn_fix_orphans.setVisible(False)
        self.btn_fix_orphans.clicked.connect(self._on_fix_orphans)
        top_bar.addWidget(self.btn_fix_orphans)

        self.btn_repair_all = QPushButton("Repair, Recharge and Refill All")
        self.btn_repair_all.clicked.connect(self._on_repair_all)
        top_bar.addWidget(self.btn_repair_all)

        self.btn_dup = QPushButton("Duplicate")
        self.btn_dup.clicked.connect(self._on_duplicate)
        top_bar.addWidget(self.btn_dup)

        self.btn_del = QPushButton("Delete")
        self.btn_del.setStyleSheet(
            "QPushButton { background-color: #b91c1c; border-color: #dc2626; color: #ffffff; }"
            "QPushButton:hover { background-color: #dc2626; }"
        )
        self.btn_del.clicked.connect(self._on_delete)
        top_bar.addWidget(self.btn_del)

        main_layout.addLayout(top_bar)

        splitter = QSplitter(Qt.Orientation.Vertical)

        self.table = QTableWidget()
        self.table.setColumnCount(9)
        self.table.setIconSize(QSize(20, 20))
        self.table.setHorizontalHeaderLabels([
            "Idx", "Item ID", "Location / Container", "Condition / Liquids / Battery",
            "Weight", "Slot", "Wear Slot", "Label", "Fav"
        ])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(8, QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._on_table_selection_changed)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_table_context_menu)
        self._item_sorter = attach_three_state_sorting(self.table, default_col=0)
        splitter.addWidget(self.table)

        bottom_widget = QWidget()
        bottom_layout = QHBoxLayout(bottom_widget)
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.setSpacing(10)

        self.inspect_box = QGroupBox("Selected Item Inspector")
        inspect_layout = QVBoxLayout(self.inspect_box)
        inspect_layout.setSpacing(8)

        ins_row1 = QHBoxLayout()
        self.lbl_ins_icon = QLabel()
        self.lbl_ins_icon.setFixedSize(24, 24)
        self.lbl_ins_icon.setScaledContents(False)
        ins_row1.addWidget(self.lbl_ins_icon)

        ins_row1.addWidget(QLabel("Item:"))
        self.lbl_ins_item = QLabel("- None -")
        self.lbl_ins_item.setStyleSheet("font-weight: 600; color: #34d399;")
        ins_row1.addWidget(self.lbl_ins_item, 1)

        ins_row1.addWidget(QLabel("Location:"))
        self.combo_ins_dest = QComboBox()
        self.combo_ins_dest.currentIndexChanged.connect(self._on_ins_dest_changed)
        ins_row1.addWidget(self.combo_ins_dest, 2)
        inspect_layout.addLayout(ins_row1)

        self.lbl_ins_orphan_warn = QLabel("")
        self.lbl_ins_orphan_warn.setStyleSheet("color: #f87171; font-weight: 600;")
        self.lbl_ins_orphan_warn.setVisible(False)
        inspect_layout.addWidget(self.lbl_ins_orphan_warn)

        self.lbl_ins_placeholder = QLabel("Select an item in the table to edit its properties.")
        self.lbl_ins_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_ins_placeholder.setStyleSheet("color: #64748b; padding: 18px;")
        inspect_layout.addWidget(self.lbl_ins_placeholder)

        self.frame_ins_liquid = QFrame()
        liq_box_layout = QVBoxLayout(self.frame_ins_liquid)
        liq_box_layout.setContentsMargins(0, 0, 0, 0)
        liq_box_layout.setSpacing(6)

        liq_hdr = QHBoxLayout()
        self.lbl_ins_liq_info = QLabel("Liquids (0 / 0 ml):")
        self.lbl_ins_liq_info.setStyleSheet("font-weight: 600; color: #38bdf8;")
        liq_hdr.addWidget(self.lbl_ins_liq_info)

        self.btn_ins_add_liquid_layer = QPushButton("Add Liquid")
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
        self.table_liquids.setHorizontalHeaderLabels(["Liquid Type", "Amount (ml)", "Remove"])
        self.table_liquids.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table_liquids.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table_liquids.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table_liquids.verticalHeader().setVisible(False)
        self.table_liquids.verticalHeader().setDefaultSectionSize(30)
        self.table_liquids.setMinimumHeight(96)
        self.table_liquids.setMaximumHeight(136)
        liq_box_layout.addWidget(self.table_liquids)

        inspect_layout.addWidget(self.frame_ins_liquid)

        self.frame_ins_battery = QFrame()
        bat_layout = QHBoxLayout(self.frame_ins_battery)
        bat_layout.setContentsMargins(0, 0, 0, 0)

        bat_layout.addWidget(QLabel("Battery:"))
        self.combo_ins_bat_type = QComboBox()
        self.combo_ins_bat_type.addItems(["None", "smallbattery (50)", "mediumbattery (100)", "largebattery (300)"])
        self.combo_ins_bat_type.currentIndexChanged.connect(self._on_ins_battery_changed)
        bat_layout.addWidget(self.combo_ins_bat_type, 2)

        bat_layout.addWidget(QLabel("Charge (%):"))
        self.spin_ins_bat_charge = float_spin(0.0, 100.0)
        self.spin_ins_bat_charge.valueChanged.connect(self._on_ins_battery_changed)
        bat_layout.addWidget(self.spin_ins_bat_charge, 1)

        self.btn_ins_recharge = QPushButton("Recharge (100%)")
        self.btn_ins_recharge.clicked.connect(self._on_ins_recharge_battery)
        bat_layout.addWidget(self.btn_ins_recharge)

        self.lbl_ins_bat_warn = QLabel("")
        self.lbl_ins_bat_warn.setStyleSheet("color: #f87171; font-weight: 600;")
        bat_layout.addWidget(self.lbl_ins_bat_warn)

        inspect_layout.addWidget(self.frame_ins_battery)

        self.frame_ins_mag = QFrame()
        mag_layout = QHBoxLayout(self.frame_ins_mag)
        mag_layout.setContentsMargins(0, 0, 0, 0)

        self.lbl_ins_mag_info = QLabel("Ammo Rounds:")
        mag_layout.addWidget(self.lbl_ins_mag_info)

        self.spin_ins_mag_rounds = int_spin(0, 100)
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

        self.frame_ins_gun = QFrame()
        gun_vlayout = QVBoxLayout(self.frame_ins_gun)
        gun_vlayout.setContentsMargins(0, 0, 0, 0)
        gun_vlayout.setSpacing(6)

        gun_row1 = QHBoxLayout()
        self.chk_ins_gun_has_mag = QCheckBox("Magazine Inserted")
        self.chk_ins_gun_has_mag.stateChanged.connect(self._on_ins_gun_has_mag_toggled)
        gun_row1.addWidget(self.chk_ins_gun_has_mag)

        self.lbl_ins_gun_mag_rounds = QLabel("Rounds in Mag:")
        gun_row1.addWidget(self.lbl_ins_gun_mag_rounds)

        self.spin_ins_gun_mag_rounds = int_spin(0, 100)
        self.spin_ins_gun_mag_rounds.valueChanged.connect(self._sync_gun_from_ui)
        gun_row1.addWidget(self.spin_ins_gun_mag_rounds)

        self.btn_ins_gun_refill_mag = QPushButton("Load / Refill Mag")
        self.btn_ins_gun_refill_mag.clicked.connect(self._on_ins_gun_refill_mag)
        gun_row1.addWidget(self.btn_ins_gun_refill_mag)

        self.btn_ins_gun_eject_mag = QPushButton("Eject Mag")
        self.btn_ins_gun_eject_mag.clicked.connect(self._on_ins_gun_eject_mag)
        gun_row1.addWidget(self.btn_ins_gun_eject_mag)
        gun_row1.addStretch()
        gun_vlayout.addLayout(gun_row1)

        gun_row2 = QHBoxLayout()
        gun_row2.addWidget(QLabel("Chamber:"))
        self.combo_ins_gun_chamber = QComboBox()
        self.combo_ins_gun_chamber.addItems(["Live Round", "Spent Casing", "Empty Chamber"])
        self.combo_ins_gun_chamber.currentIndexChanged.connect(self._sync_gun_from_ui)
        gun_row2.addWidget(self.combo_ins_gun_chamber)

        self.chk_ins_gun_racked = QCheckBox("Slide / Bolt Racked")
        self.chk_ins_gun_racked.stateChanged.connect(self._sync_gun_from_ui)
        gun_row2.addWidget(self.chk_ins_gun_racked)

        self.chk_ins_gun_safe = QCheckBox("Safety Engaged")
        self.chk_ins_gun_safe.stateChanged.connect(self._sync_gun_from_ui)
        gun_row2.addWidget(self.chk_ins_gun_safe)
        gun_row2.addStretch()
        gun_vlayout.addLayout(gun_row2)

        inspect_layout.addWidget(self.frame_ins_gun)

        self.frame_ins_cond = QFrame()
        cond_layout = QHBoxLayout(self.frame_ins_cond)
        cond_layout.setContentsMargins(0, 0, 0, 0)

        cond_layout.addWidget(QLabel("Condition (%):"))
        self.spin_ins_cond = float_spin(0.0, 100.0)
        self.spin_ins_cond.setValue(100.0)
        self.spin_ins_cond.valueChanged.connect(self._on_ins_cond_edited)
        cond_layout.addWidget(self.spin_ins_cond)
        cond_layout.addStretch()

        inspect_layout.addWidget(self.frame_ins_cond)

        self.frame_ins_common = QFrame()
        common_layout = QHBoxLayout(self.frame_ins_common)
        common_layout.setContentsMargins(0, 0, 0, 0)

        common_layout.addWidget(QLabel("Label:"))
        self.txt_ins_label = QLineEdit()
        self.txt_ins_label.textChanged.connect(self._on_ins_label_edited)
        common_layout.addWidget(self.txt_ins_label)

        common_layout.addWidget(QLabel("Swatch:"))
        self.combo_ins_swatch = QComboBox()
        for sw_idx, sw_name in enumerate(SWATCH_NAMES):
            pm = QPixmap(12, 12)
            r, g, b = SWATCH_COLORS[sw_idx]
            pm.fill(QColor(r, g, b))
            self.combo_ins_swatch.addItem(QIcon(pm), sw_name)
        self.combo_ins_swatch.currentIndexChanged.connect(self._on_ins_swatch_changed)
        common_layout.addWidget(self.combo_ins_swatch)

        self.chk_ins_fav = QCheckBox("Favourited")
        self.chk_ins_fav.stateChanged.connect(self._on_ins_fav_edited)
        common_layout.addWidget(self.chk_ins_fav)

        self.chk_ins_container = QCheckBox("Storage Container")
        self.chk_ins_container.setToolTip("Mark this item as a container so other items can be placed inside it")
        self.chk_ins_container.stateChanged.connect(self._on_ins_container_toggled)
        common_layout.addWidget(self.chk_ins_container)

        inspect_layout.addWidget(self.frame_ins_common)

        # Generic itemComponents inspector for modded / multi-component items
        self.frame_ins_components = QGroupBox("Components (Raw / Modded)")
        comp_box_layout = QVBoxLayout(self.frame_ins_components)
        comp_box_layout.setContentsMargins(8, 12, 8, 8)
        comp_box_layout.setSpacing(6)

        self.table_components = QTableWidget()
        self.table_components.setColumnCount(3)
        self.table_components.setHorizontalHeaderLabels(["Component", "Field", "Value"])
        self.table_components.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table_components.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table_components.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table_components.verticalHeader().setVisible(False)
        self.table_components.setMaximumHeight(110)
        self.table_components.cellChanged.connect(self._on_component_cell_changed)
        comp_box_layout.addWidget(self.table_components)

        comp_btn_row = QHBoxLayout()
        btn_add_comp_field = QPushButton("Add Component Field")
        btn_add_comp_field.clicked.connect(self._on_add_component_field)
        comp_btn_row.addWidget(btn_add_comp_field)

        btn_del_comp_field = QPushButton("Delete Field")
        btn_del_comp_field.clicked.connect(self._on_del_component_field)
        comp_btn_row.addWidget(btn_del_comp_field)
        comp_btn_row.addStretch()
        comp_box_layout.addLayout(comp_btn_row)

        inspect_layout.addWidget(self.frame_ins_components)
        inspect_layout.addStretch()

        for f in (
            self.frame_ins_liquid,
            self.frame_ins_battery,
            self.frame_ins_mag,
            self.frame_ins_gun,
            self.frame_ins_cond,
            self.frame_ins_common,
            self.frame_ins_components,
        ):
            f.setVisible(False)
        self.combo_ins_dest.setEnabled(False)

        bottom_layout.addWidget(self.inspect_box, 4)

        self.add_box = QGroupBox("Spawn Item (Smart Autofill)")
        add_layout = QVBoxLayout(self.add_box)
        add_layout.setSpacing(8)

        add_row1 = QHBoxLayout()
        add_row1.addWidget(QLabel("Item:"))
        self.combo_add_item = QComboBox()
        self.combo_add_item.setIconSize(QSize(18, 18))
        setup_searchable_combo(self.combo_add_item, ITEM_IDS, get_item_icon)
        self.combo_add_item.currentTextChanged.connect(self._on_add_item_selection_changed)
        add_row1.addWidget(self.combo_add_item, 2)

        add_row1.addWidget(QLabel("Destination:"))
        self.combo_add_dest = QComboBox()
        add_row1.addWidget(self.combo_add_dest, 2)
        add_layout.addLayout(add_row1)

        # Customizable liquid contents when spawning WaterContainerItems
        self.frame_add_liquid = QFrame()
        add_liq_layout = QVBoxLayout(self.frame_add_liquid)
        add_liq_layout.setContentsMargins(0, 0, 0, 0)
        add_liq_layout.setSpacing(4)

        add_liq_hdr = QHBoxLayout()
        self.lbl_add_liq_cap = QLabel("Liquids (0 / 0 ml):")
        self.lbl_add_liq_cap.setStyleSheet("font-weight: 600; color: #38bdf8;")
        add_liq_hdr.addWidget(self.lbl_add_liq_cap)

        btn_add_liq_layer = QPushButton("Add Liquid")
        btn_add_liq_layer.clicked.connect(self._on_spawn_add_liquid_row)
        add_liq_hdr.addWidget(btn_add_liq_layer)

        btn_add_liq_default = QPushButton("Default")
        btn_add_liq_default.clicked.connect(self._on_spawn_reset_liquids)
        add_liq_hdr.addWidget(btn_add_liq_default)

        btn_add_liq_empty = QPushButton("Empty")
        btn_add_liq_empty.clicked.connect(self._on_spawn_empty_liquids)
        add_liq_hdr.addWidget(btn_add_liq_empty)
        add_liq_layout.addLayout(add_liq_hdr)

        self.table_add_liquids = QTableWidget()
        self.table_add_liquids.setColumnCount(3)
        self.table_add_liquids.setHorizontalHeaderLabels(["Liquid Type", "Amount (ml)", "Remove"])
        self.table_add_liquids.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table_add_liquids.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table_add_liquids.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table_add_liquids.verticalHeader().setVisible(False)
        self.table_add_liquids.verticalHeader().setDefaultSectionSize(30)
        self.table_add_liquids.setMinimumHeight(96)
        self.table_add_liquids.setMaximumHeight(140)
        add_liq_layout.addWidget(self.table_add_liquids)
        self.frame_add_liquid.setVisible(False)
        add_layout.addWidget(self.frame_add_liquid)

        self.add_row2 = QHBoxLayout()
        self.lbl_add_stat = QLabel("Condition (%):")
        self.add_row2.addWidget(self.lbl_add_stat)

        self.combo_add_bat_type = QComboBox()
        self.combo_add_bat_type.addItems(["smallbattery", "mediumbattery", "largebattery"])
        self.combo_add_bat_type.setVisible(False)
        self.add_row2.addWidget(self.combo_add_bat_type)

        self.spin_add_cond = float_spin(0.0, 100.0)
        self.spin_add_cond.setValue(100.0)
        self.add_row2.addWidget(self.spin_add_cond)

        self.spin_add_rounds = int_spin(0, 200)
        self.spin_add_rounds.setVisible(False)
        self.add_row2.addWidget(self.spin_add_rounds)

        self.lbl_add_preview = QLabel("")
        self.lbl_add_preview.setStyleSheet("color: #38bdf8;")
        self.add_row2.addWidget(self.lbl_add_preview, 2)

        self.btn_add_item = QPushButton("Add Item")
        self.btn_add_item.setStyleSheet(
            "QPushButton { background-color: #059669; border-color: #10b981; color: #ffffff; font-weight: 600; }"
            "QPushButton:hover { background-color: #10b981; }"
        )
        self.btn_add_item.clicked.connect(self._on_add_item)
        self.add_row2.addWidget(self.btn_add_item)

        add_layout.addLayout(self.add_row2)
        add_layout.addStretch()
        bottom_layout.addWidget(self.add_box, 3)

        splitter.addWidget(bottom_widget)
        splitter.setSizes([380, 260])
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
        self.combo_filter_container.addItem("Held in Hands / Back (Slots 0..)")
        self.combo_filter_container.addItem("Worn Gear (Root)")

        if self.data:
            hierarchy = analyze_item_hierarchy(self.data.get("items") or [])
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
                self.combo_filter_container.addItem(ORPHAN_FILTER_TEXT)

        idx = self.combo_filter_container.findText(curr)
        self.combo_filter_container.setCurrentIndex(max(0, idx))
        self.combo_filter_container.blockSignals(False)

    def _update_destination_options(self):
        if not self.data:
            return
        destinations = get_available_destinations(self.data.get("items") or [])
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
        item_id = str(item.get("id") or "")
        if is_liquid_container(item_id, comp):
            lstate = get_liquid_state(item, comp)
            stack = lstate["stack"]
            cap = lstate["capacity"]
            total = lstate["total_amount"]
            if not stack or total <= 0.0:
                return f"Liquid: EMPTY (0 / {cap:.0f} ml)", "#f87171"
            if len(stack) == 1:
                return f"Liquid: {stack[0]['liquidId']} ({stack[0]['amount']:.1f} / {cap:.0f} ml)", "#34d399"
            summary = ", ".join(f"{s['liquidId']} ({s['amount']:.0f})" for s in stack)
            return f"Liquid [{len(stack)}]: {summary} [{total:.0f}/{cap:.0f} ml]", "#34d399"

        if is_battery_item(item_id, comp):
            bstate = get_battery_state(item, comp)
            btype = bstate["battery_type"] or "No battery"
            ch_pct = bstate["charge_pct"]
            if item_id == "gravbag" and ch_pct <= 0.5:
                return f"Battery: {btype} ({ch_pct:.1f}%) [EXPLOSIVE]", "#f87171"
            return f"Battery: {btype} ({ch_pct:.1f}%)", "#38bdf8"

        if is_magazine_item(item_id, comp):
            mstate = get_magazine_state(item, comp)
            r = mstate["rounds"]
            mr = mstate["max_rounds"]
            ri = mstate["round_item"]
            if r <= 0:
                return f"Ammo: EMPTY (0 / {mr})", "#f87171"
            color = "#34d399" if r == mr else "#fb923c"
            return f"Ammo: {r} / {mr} ({ri})", color

        if is_gun_item(item_id, comp):
            gstate = get_gun_state(item, comp)
            ch_names = {0: "Live", 1: "Spent", 2: "Empty"}
            ch_str = ch_names.get(gstate["round_in_chamber"], "Empty")
            cond_str = f"Dur: {safe_float(item.get('condition'), 1.0) * 100.0:.0f}%"

            if gstate["feed_type"] == "Mag":
                if gstate["has_mag"]:
                    rm = gstate["rounds_in_mag"]
                    mc = gstate["mag_capacity"]
                    color = "#34d399" if rm > 0 else "#fb923c"
                    return f"Mag: {rm}/{mc} | Ch: {ch_str} | {cond_str}", color
                return f"No Mag | Ch: {ch_str} | {cond_str}", "#c084fc"
            rm = gstate["rounds_in_mag"]
            mc = gstate["mag_capacity"]
            color = "#34d399" if rm > 0 else "#fb923c"
            return f"Tube: {rm}/{mc} | Ch: {ch_str} | {cond_str}", color

        cond_pct = safe_float(item.get("condition"), 1.0) * 100.0
        return f"{cond_pct:.1f}%", "#e2e8f0"

    def populate_table(self):
        if not self.data:
            return

        self._is_updating = True
        self.table.setUpdatesEnabled(False)
        self.table.setSortingEnabled(False)
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
        hierarchy = analyze_item_hierarchy(items)

        orphans = [h for h in hierarchy if h["is_orphan"]]
        if orphans:
            self.btn_fix_orphans.setText(f"Fix {len(orphans)} Orphaned Item(s)")
            self.btn_fix_orphans.setVisible(True)
        else:
            self.btn_fix_orphans.setVisible(False)

        total_weight = sum(calculate_item_weight(it) for it in items)
        self.table.setRowCount(len(items))

        filter_text = self.txt_filter.text().strip().lower()
        container_filter = self.combo_filter_container.currentText()
        visible_count = 0

        for row, item in enumerate(items):
            comp = comps[row] if row < len(comps) else {}
            h_info = hierarchy[row] if row < len(hierarchy) else {}

            item_id = str(item.get("id") or "")
            label = str(item.get("label") or "")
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
            if container_filter == "Held in Hands / Back (Slots 0..)":
                matches_container = (safe_int(item.get("slot"), -1) >= 0 and depth == 0 and not is_orphan)
            elif container_filter == "Worn Gear (Root)":
                matches_container = (safe_int(item.get("slot"), -1) < 0 and depth == 0 and not is_orphan)
            elif container_filter == ORPHAN_FILTER_TEXT:
                matches_container = is_orphan
            elif container_filter.startswith("Inside "):
                target = container_filter[7:].split(" (")[0].strip()
                matches_container = (h_info.get("parent_name") == target and not is_orphan)

            hidden = not (matches_text and matches_container)
            self.table.setRowHidden(row, hidden)
            if not hidden:
                visible_count += 1

            it_idx = QTableWidgetItem()
            it_idx.setData(Qt.ItemDataRole.DisplayRole, row)
            it_idx.setData(Qt.ItemDataRole.UserRole, row)
            it_idx.setFlags(it_idx.flags() & ~Qt.ItemFlag.ItemIsEditable)
            swatch = safe_int(item.get("swatch"), 0, 0, 7)
            if swatch > 0:
                sr, sg, sb = SWATCH_COLORS[swatch]
                it_idx.setForeground(QBrush(QColor(sr, sg, sb)))
                it_idx.setBackground(QBrush(QColor(sr, sg, sb, 36)))
                it_idx.setToolTip(f"Swatch {SWATCH_NAMES[swatch]}")
            self.table.setItem(row, 0, it_idx)

            it_id = QTableWidgetItem(item_id)
            icon = get_item_icon(item_id)
            if not icon.isNull():
                it_id.setIcon(icon)
            if is_orphan:
                it_id.setForeground(QBrush(QColor("#f87171")))
            elif h_info.get("is_container"):
                it_id.setForeground(QBrush(QColor("#f472b6")))
            self.table.setItem(row, 1, it_id)

            if is_orphan:
                loc_item = QTableWidgetItem(loc_label)
                loc_item.setForeground(QBrush(QColor("#fb923c")))
            elif depth > 0:
                loc_item = QTableWidgetItem(f"  -> {loc_label}")
                loc_item.setForeground(QBrush(QColor("#38bdf8")))
            else:
                loc_item = QTableWidgetItem(loc_label)
                loc_item.setForeground(QBrush(QColor("#facc15")))
            loc_item.setFlags(loc_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 2, loc_item)

            stat_item = QTableWidgetItem(status_text)
            stat_item.setForeground(QBrush(QColor(status_color)))
            self.table.setItem(row, 3, stat_item)

            w_item = QTableWidgetItem(f"{weight:.2f} kg")
            w_item.setFlags(w_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 4, w_item)

            self.table.setItem(row, 5, QTableWidgetItem(str(safe_int(item.get("slot"), 0))))

            wear = item.get("wearSlot")
            self.table.setItem(row, 6, QTableWidgetItem(str(wear if wear is not None else "")))
            self.table.setItem(row, 7, QTableWidgetItem(label))
            self.table.setItem(row, 8, QTableWidgetItem("Yes" if safe_bool(item.get("favourited")) else "No"))

        if visible_count == len(items):
            self.lbl_total_weight.setText(f"{len(items)} items | {total_weight:.2f} kg")
        else:
            self.lbl_total_weight.setText(f"{visible_count}/{len(items)} items | {total_weight:.2f} kg")

        self._item_sorter.apply()
        self.table.setUpdatesEnabled(True)
        self._is_updating = False

    def _selected_item_index(self) -> int:
        row = self.table.currentRow()
        if row < 0:
            return -1
        it_idx = self.table.item(row, 0)
        if it_idx is not None:
            val = it_idx.data(Qt.ItemDataRole.UserRole)
            if isinstance(val, int):
                return val
        return row

    def _visual_row_for_index(self, item_idx: int) -> int:
        for r in range(self.table.rowCount()):
            it = self.table.item(r, 0)
            if it is not None and it.data(Qt.ItemDataRole.UserRole) == item_idx:
                return r
        return item_idx

    def _update_single_row_display(self, row: int):
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
        if not (0 <= row < len(items)):
            return

        v_row = self._visual_row_for_index(row)
        item = items[row]
        comp = comps[row] if row < len(comps) else {}
        status_text, status_color = self._format_status(item, comp)

        stat_item = self.table.item(v_row, 3)
        if stat_item:
            stat_item.setText(status_text)
            stat_item.setForeground(QBrush(QColor(status_color)))

        weight = calculate_item_weight(item)
        w_item = self.table.item(v_row, 4)
        if w_item:
            w_item.setText(f"{weight:.2f} kg")

        total_weight = sum(calculate_item_weight(it) for it in items)
        self.lbl_total_weight.setText(f"{len(items)} items | {total_weight:.2f} kg")

    def _apply_filter(self):
        self.populate_table()

    def _on_table_context_menu(self, pos):
        if not self.data:
            return
        row = self.table.rowAt(pos.y())
        if row < 0:
            return
        self.table.selectRow(row)

        menu = QMenu(self)
        act_repair = menu.addAction("Repair / Refill / Recharge")
        act_dup = menu.addAction("Duplicate")
        act_fav = menu.addAction("Toggle Favourite")
        act_slot0 = menu.addAction("Move to Slot 0 (Right Hand)")
        menu.addSeparator()
        act_del = menu.addAction("Delete")

        chosen = menu.exec(self.table.viewport().mapToGlobal(pos))
        if chosen == act_repair:
            self._repair_single_item(row)
        elif chosen == act_dup:
            self._on_duplicate()
        elif chosen == act_fav:
            items = self.data.get("items") or []
            if 0 <= row < len(items):
                items[row]["favourited"] = not safe_bool(items[row].get("favourited"))
                self.populate_table()
                self.table.selectRow(row)
        elif chosen == act_slot0:
            items = self.data.get("items") or []
            if 0 <= row < len(items):
                items[row]["slot"] = 0
                items[row]["wearSlot"] = None
                self._update_container_filter_options()
                self._update_destination_options()
                self.populate_table()
                self.table.selectRow(row)
        elif chosen == act_del:
            self._on_delete()

    def _repair_single_item(self, row: int):
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
        if not (0 <= row < len(items)):
            return
        item = items[row]
        comp = comps[row] if row < len(comps) else {}
        item["condition"] = 1.0
        item_id = str(item.get("id") or "")
        if is_liquid_container(item_id, comp):
            refill_liquid(item, comp)
        elif is_battery_item(item_id, comp):
            bstate = get_battery_state(item, comp)
            b_type = bstate["battery_type"] or ("largebattery" if item_id == "gravbag" else "mediumbattery")
            set_battery_state(item, comp, b_type, 100.0)
        elif is_magazine_item(item_id, comp):
            refill_magazine(item, comp)
        elif is_gun_item(item_id, comp):
            refill_gun(item, comp)
        self._update_single_row_display(row)
        self._on_table_selection_changed()

    def _on_table_selection_changed(self):
        if self._is_updating or not self.data:
            return

        row = self._selected_item_index()
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
        if not (0 <= row < len(items)):
            self.lbl_ins_icon.clear()
            self.lbl_ins_item.setText("- None -")
            self.lbl_ins_orphan_warn.setVisible(False)
            for f in (
                self.frame_ins_liquid,
                self.frame_ins_battery,
                self.frame_ins_mag,
                self.frame_ins_gun,
                self.frame_ins_cond,
                self.frame_ins_common,
                self.frame_ins_components,
            ):
                f.setVisible(False)
            self.lbl_ins_placeholder.setVisible(True)
            self.combo_ins_dest.setEnabled(False)
            return

        item = items[row]
        comp = comps[row] if row < len(comps) else {}
        item_id = str(item.get("id") or "")

        self._is_updating = True
        icon = get_item_icon(item_id)
        if not icon.isNull():
            self.lbl_ins_icon.setPixmap(icon.pixmap(24, 24))
        else:
            self.lbl_ins_icon.clear()
        self.lbl_ins_item.setText(f"[{row}] {item_id}")

        hierarchy = analyze_item_hierarchy(items)
        if row < len(hierarchy):
            h_info = hierarchy[row]
            if h_info.get("is_orphan"):
                self.lbl_ins_orphan_warn.setText(
                    "Warning: Parent container is missing. Select a valid Location above to restore this item."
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
        self.frame_ins_components.setVisible(True)
        self.lbl_ins_placeholder.setVisible(False)
        self.combo_ins_dest.setEnabled(True)

        if is_liq:
            self._populate_inspector_liquids(item, comp)

        if is_bat:
            bstate = get_battery_state(item, comp)
            btype = bstate["battery_type"]
            self.combo_ins_bat_type.blockSignals(True)
            bat_map = {"smallbattery": 1, "mediumbattery": 2, "largebattery": 3}
            self.combo_ins_bat_type.setCurrentIndex(bat_map.get(btype, 0))
            self.combo_ins_bat_type.blockSignals(False)

            self.spin_ins_bat_charge.blockSignals(True)
            self.spin_ins_bat_charge.setValue(bstate["charge_pct"])
            self.spin_ins_bat_charge.blockSignals(False)

            if item_id == "gravbag" and bstate["charge_pct"] <= 0.5:
                self.lbl_ins_bat_warn.setText("DANGER: Empty grav bag explodes!")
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
            self.spin_ins_cond.setValue(safe_float(item.get("condition"), 1.0, 0.0, 1.0) * 100.0)
            self.spin_ins_cond.blockSignals(False)

        self.txt_ins_label.blockSignals(True)
        self.txt_ins_label.setText(str(item.get("label") or ""))
        self.txt_ins_label.blockSignals(False)

        self.combo_ins_swatch.blockSignals(True)
        self.combo_ins_swatch.setCurrentIndex(safe_int(item.get("swatch"), 0, 0, 7))
        self.combo_ins_swatch.blockSignals(False)

        self.chk_ins_fav.blockSignals(True)
        self.chk_ins_fav.setChecked(safe_bool(item.get("favourited")))
        self.chk_ins_fav.blockSignals(False)

        self.chk_ins_container.blockSignals(True)
        is_cont = is_storage_container(item_id)
        if row < len(hierarchy):
            is_cont = is_cont or bool(hierarchy[row].get("is_container", False))
        self.chk_ins_container.setChecked(bool(is_cont))
        self.chk_ins_container.blockSignals(False)

        self._populate_inspector_components(comp)
        self._is_updating = False

    def _populate_inspector_components(self, comp: dict):
        self.table_components.blockSignals(True)
        rows = []
        if isinstance(comp, dict):
            for c_key, fields in comp.items():
                short_name = str(c_key).split(",")[0].strip()
                if isinstance(fields, dict):
                    for f_key, val in fields.items():
                        rows.append((c_key, short_name, str(f_key), val))
                else:
                    rows.append((c_key, short_name, "(value)", fields))

        self.table_components.setRowCount(len(rows))
        for r_idx, (c_key, short_name, f_key, val) in enumerate(rows):
            c_item = QTableWidgetItem(short_name)
            c_item.setData(Qt.ItemDataRole.UserRole, c_key)
            c_item.setFlags(c_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table_components.setItem(r_idx, 0, c_item)

            f_item = QTableWidgetItem(f_key)
            f_item.setFlags(f_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table_components.setItem(r_idx, 1, f_item)

            self.table_components.setItem(r_idx, 2, QTableWidgetItem(str(val)))
        self.table_components.blockSignals(False)

    def _on_component_cell_changed(self, c_row: int, col: int):
        if self._is_updating or not self.data or col != 2:
            return
        row = self._selected_item_index()
        comps = self.data.get("itemComponents") or []
        if not (0 <= row < len(comps)):
            return
        comp = comps[row]
        c_item = self.table_components.item(c_row, 0)
        f_item = self.table_components.item(c_row, 1)
        v_item = self.table_components.item(c_row, 2)
        if not (c_item and f_item and v_item):
            return
        c_key = c_item.data(Qt.ItemDataRole.UserRole)
        f_key = f_item.text()
        if c_key not in comp:
            return
        if isinstance(comp[c_key], dict):
            prev = comp[c_key].get(f_key)
            new_val = parse_dynamic_value(v_item.text(), prev)
            comp[c_key][f_key] = new_val
        else:
            new_val = parse_dynamic_value(v_item.text(), comp[c_key])
            comp[c_key] = new_val
        if str(new_val) != v_item.text().strip():
            self.table_components.blockSignals(True)
            v_item.setText(str(new_val))
            self.table_components.blockSignals(False)
        self._update_single_row_display(row)

    def _on_add_component_field(self):
        if not self.data:
            return
        row = self._selected_item_index()
        comps = self.data.get("itemComponents") or []
        if not (0 <= row < len(comps)):
            return
        comp = comps[row]
        existing = list(comp.keys()) if isinstance(comp, dict) else []
        c_key, ok = QInputDialog.getItem(
            self, "Add Component Field", "Component Key:", existing or ["CustomComponent"], 0, True
        )
        if not ok or not c_key.strip():
            return
        f_key, ok = QInputDialog.getText(self, "Add Component Field", "Field Name:")
        if not ok or not f_key.strip():
            return
        val_txt, ok = QInputDialog.getText(self, "Add Component Field", f"Value for '{f_key.strip()}':")
        if not ok:
            return
        c_dict = comp.setdefault(c_key.strip(), {})
        if isinstance(c_dict, dict):
            c_dict[f_key.strip()] = parse_dynamic_value(val_txt)
        self._populate_inspector_components(comp)
        self._update_single_row_display(row)

    def _on_del_component_field(self):
        if not self.data:
            return
        row = self._selected_item_index()
        comps = self.data.get("itemComponents") or []
        c_row = self.table_components.currentRow()
        if not (0 <= row < len(comps)) or c_row < 0:
            return
        comp = comps[row]
        c_item = self.table_components.item(c_row, 0)
        f_item = self.table_components.item(c_row, 1)
        if not (c_item and f_item):
            return
        c_key = c_item.data(Qt.ItemDataRole.UserRole)
        f_key = f_item.text()
        if isinstance(comp.get(c_key), dict):
            comp[c_key].pop(f_key, None)
            if not comp[c_key]:
                comp.pop(c_key, None)
        self._populate_inspector_components(comp)
        self._update_single_row_display(row)

    def _populate_liquid_table(self, table: QTableWidget, stack: list[dict], cap: float, on_edit, on_delete):
        table.blockSignals(True)
        table.setRowCount(len(stack))

        for s_idx, s in enumerate(stack):
            combo = QComboBox()
            combo.setIconSize(QSize(16, 16))
            setup_searchable_combo(combo, LIQUID_IDS, get_liquid_icon)
            idx = combo.findText(s["liquidId"])
            if idx >= 0:
                combo.setCurrentIndex(idx)
            else:
                combo.setCurrentText(s["liquidId"])
            combo.currentTextChanged.connect(lambda _, r=s_idx: on_edit(r))
            table.setCellWidget(s_idx, 0, combo)

            spin = float_spin(0.0, max(1.0, cap))
            spin.setValue(safe_float(s["amount"], 0.0, 0.0, max(1.0, cap)))
            spin.valueChanged.connect(lambda _, r=s_idx: on_edit(r))
            table.setCellWidget(s_idx, 1, spin)

            btn_del = QPushButton("Remove")
            btn_del.setStyleSheet("color: #f87171; font-weight: 600; padding: 2px 6px;")
            btn_del.clicked.connect(lambda _, r=s_idx: on_delete(r))
            table.setCellWidget(s_idx, 2, btn_del)

        table.blockSignals(False)

    def _populate_inspector_liquids(self, item: dict, comp: dict):
        lstate = get_liquid_state(item, comp)
        stack = lstate["stack"]
        cap = lstate["capacity"]
        total = lstate["total_amount"]
        self.lbl_ins_liq_info.setText(f"Liquids ({total:.1f} / {cap:.0f} ml):")
        self._populate_liquid_table(
            self.table_liquids,
            stack,
            cap,
            self._on_liquid_row_edited,
            self._on_liquid_row_delete,
        )

    def _on_liquid_row_edited(self, row_idx: int):
        row = self._selected_item_index()
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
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
        cap = safe_float(meta.get("capacity"), 100.0)
        self.lbl_ins_liq_info.setText(f"Liquids ({total:.1f} / {cap:.0f} ml):")
        self._update_single_row_display(row)

    def _on_liquid_row_delete(self, row_idx: int):
        row = self._selected_item_index()
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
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
        row = self._selected_item_index()
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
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
        row = self._selected_item_index()
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
        if 0 <= row < len(items):
            refill_liquid(items[row], comps[row])
            self._populate_inspector_liquids(items[row], comps[row])
            self._update_single_row_display(row)

    def _on_ins_empty_all_liquids(self):
        row = self._selected_item_index()
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
        if 0 <= row < len(items):
            set_liquid_stack(items[row], comps[row], [])
            self._populate_inspector_liquids(items[row], comps[row])
            self._update_single_row_display(row)

    def _on_ins_battery_changed(self):
        if self._is_updating or not self.data:
            return
        row = self._selected_item_index()
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
        if not (0 <= row < len(items)):
            return

        idx = self.combo_ins_bat_type.currentIndex()
        b_type = ["", "smallbattery", "mediumbattery", "largebattery"][idx]
        ch_pct = self.spin_ins_bat_charge.value()
        set_battery_state(items[row], comps[row], b_type, ch_pct)

        if items[row].get("id") == "gravbag" and ch_pct <= 0.5:
            self.lbl_ins_bat_warn.setText("DANGER: Empty grav bag explodes!")
        else:
            self.lbl_ins_bat_warn.setText("")

        self._update_single_row_display(row)

    def _on_ins_recharge_battery(self):
        self.spin_ins_bat_charge.setValue(100.0)
        self._on_ins_battery_changed()

    def _on_ins_mag_rounds_edited(self):
        if self._is_updating or not self.data:
            return
        row = self._selected_item_index()
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
        if not (0 <= row < len(items)):
            return
        set_magazine_state(items[row], comps[row], rounds=self.spin_ins_mag_rounds.value())
        self._update_single_row_display(row)

    def _on_ins_mag_refill(self):
        row = self._selected_item_index()
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
        if 0 <= row < len(items):
            refill_magazine(items[row], comps[row])
            mstate = get_magazine_state(items[row], comps[row])
            self.spin_ins_mag_rounds.blockSignals(True)
            self.spin_ins_mag_rounds.setValue(mstate["rounds"])
            self.spin_ins_mag_rounds.blockSignals(False)
            self._update_single_row_display(row)

    def _on_ins_mag_empty(self):
        row = self._selected_item_index()
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
        if 0 <= row < len(items):
            set_magazine_state(items[row], comps[row], rounds=0)
            self.spin_ins_mag_rounds.blockSignals(True)
            self.spin_ins_mag_rounds.setValue(0)
            self.spin_ins_mag_rounds.blockSignals(False)
            self._update_single_row_display(row)

    def _sync_gun_from_ui(self):
        if self._is_updating or not self.data:
            return
        row = self._selected_item_index()
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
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

    def _on_ins_gun_has_mag_toggled(self):
        if self._is_updating or not self.data:
            return
        row = self._selected_item_index()
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
        if not (0 <= row < len(items)):
            return
        has_mag = self.chk_ins_gun_has_mag.isChecked()
        self.spin_ins_gun_mag_rounds.setEnabled(has_mag)
        gstate = get_gun_state(items[row], comps[row])
        rounds = gstate["rounds_in_mag"]
        if not has_mag:
            rounds = 0
        elif rounds == 0:
            rounds = gstate["mag_capacity"]
        self.spin_ins_gun_mag_rounds.blockSignals(True)
        self.spin_ins_gun_mag_rounds.setValue(rounds)
        self.spin_ins_gun_mag_rounds.blockSignals(False)
        self._sync_gun_from_ui()

    def _on_ins_gun_refill_mag(self):
        row = self._selected_item_index()
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
        if not (0 <= row < len(items)):
            return
        gstate = get_gun_state(items[row], comps[row])
        self.chk_ins_gun_has_mag.blockSignals(True)
        self.chk_ins_gun_has_mag.setChecked(True)
        self.chk_ins_gun_has_mag.blockSignals(False)
        self.spin_ins_gun_mag_rounds.setEnabled(True)
        self.spin_ins_gun_mag_rounds.blockSignals(True)
        self.spin_ins_gun_mag_rounds.setValue(gstate["mag_capacity"])
        self.spin_ins_gun_mag_rounds.blockSignals(False)
        self._sync_gun_from_ui()

    def _on_ins_gun_eject_mag(self):
        row = self._selected_item_index()
        items = self.data.get("items") or []
        if not (0 <= row < len(items)):
            return
        self.chk_ins_gun_has_mag.blockSignals(True)
        self.chk_ins_gun_has_mag.setChecked(False)
        self.chk_ins_gun_has_mag.blockSignals(False)
        self.spin_ins_gun_mag_rounds.setEnabled(False)
        self.spin_ins_gun_mag_rounds.blockSignals(True)
        self.spin_ins_gun_mag_rounds.setValue(0)
        self.spin_ins_gun_mag_rounds.blockSignals(False)
        self._sync_gun_from_ui()

    def _on_ins_cond_edited(self):
        if self._is_updating or not self.data:
            return
        row = self._selected_item_index()
        items = self.data.get("items") or []
        if 0 <= row < len(items):
            items[row]["condition"] = self.spin_ins_cond.value() / 100.0
            self._update_single_row_display(row)

    def _on_ins_label_edited(self):
        if self._is_updating or not self.data:
            return
        row = self._selected_item_index()
        items = self.data.get("items") or []
        if 0 <= row < len(items):
            items[row]["label"] = self.txt_ins_label.text().strip()
            item_tbl = self.table.item(self._visual_row_for_index(row), 7)
            if item_tbl:
                item_tbl.setText(items[row]["label"])

    def _on_ins_swatch_changed(self):
        if self._is_updating or not self.data:
            return
        row = self._selected_item_index()
        items = self.data.get("items") or []
        if 0 <= row < len(items):
            swatch = self.combo_ins_swatch.currentIndex()
            items[row]["swatch"] = swatch
            it_idx = self.table.item(self._visual_row_for_index(row), 0)
            if it_idx:
                if swatch > 0:
                    sr, sg, sb = SWATCH_COLORS[swatch]
                    it_idx.setForeground(QBrush(QColor(sr, sg, sb)))
                    it_idx.setBackground(QBrush(QColor(sr, sg, sb, 36)))
                    it_idx.setToolTip(f"Swatch {SWATCH_NAMES[swatch]}")
                else:
                    it_idx.setForeground(QBrush())
                    it_idx.setBackground(QBrush())
                    it_idx.setToolTip("")

    def _on_ins_fav_edited(self):
        if self._is_updating or not self.data:
            return
        row = self._selected_item_index()
        items = self.data.get("items") or []
        if 0 <= row < len(items):
            fav = self.chk_ins_fav.isChecked()
            items[row]["favourited"] = fav
            item_tbl = self.table.item(self._visual_row_for_index(row), 8)
            if item_tbl:
                item_tbl.setText("Yes" if fav else "No")

    def _on_ins_container_toggled(self):
        if self._is_updating or not self.data:
            return
        row = self._selected_item_index()
        items = self.data.get("items") or []
        if not (0 <= row < len(items)):
            return
        item_id = items[row].get("id", "")
        if not item_id:
            return
        if self.chk_ins_container.isChecked():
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
        row = self._selected_item_index()
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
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

    # --- Spawn Item Liquid Stack Helpers ---

    def _collect_spawn_liquid_stack(self) -> list[dict]:
        stack = []
        for r in range(self.table_add_liquids.rowCount()):
            combo = self.table_add_liquids.cellWidget(r, 0)
            spin = self.table_add_liquids.cellWidget(r, 1)
            if combo and spin:
                liq = combo.currentText().strip()
                amt = spin.value()
                if liq and amt > 0.0:
                    stack.append({"liquidId": liq, "amount": amt})
        return stack

    def _refresh_spawn_liquid_header(self):
        item_id = self.combo_add_item.currentText().strip()
        meta = get_item_meta(item_id)
        cap = safe_float(meta.get("capacity"), 100.0)
        total = sum(s["amount"] for s in self._collect_spawn_liquid_stack())
        self.lbl_add_liq_cap.setText(f"Liquids ({total:.1f} / {cap:.0f} ml):")

    def _set_spawn_liquid_stack(self, stack: list[dict]):
        item_id = self.combo_add_item.currentText().strip()
        meta = get_item_meta(item_id)
        cap = safe_float(meta.get("capacity"), 100.0)
        self._populate_liquid_table(
            self.table_add_liquids,
            stack,
            cap,
            lambda _r: self._refresh_spawn_liquid_header(),
            self._on_spawn_delete_liquid_row,
        )
        self._refresh_spawn_liquid_header()

    def _on_spawn_add_liquid_row(self):
        item_id = self.combo_add_item.currentText().strip()
        meta = get_item_meta(item_id)
        cap = safe_float(meta.get("capacity"), 100.0)
        stack = self._collect_spawn_liquid_stack()
        rem = max(0.0, cap - sum(s["amount"] for s in stack))
        stack.append({"liquidId": "water" if not stack else "saline", "amount": rem})
        self._set_spawn_liquid_stack(stack)

    def _on_spawn_delete_liquid_row(self, row_idx: int):
        stack = self._collect_spawn_liquid_stack()
        if 0 <= row_idx < len(stack):
            stack.pop(row_idx)
        self._set_spawn_liquid_stack(stack)

    def _on_spawn_reset_liquids(self):
        item_id = self.combo_add_item.currentText().strip()
        meta = get_item_meta(item_id)
        def_contents = meta.get("defaultContents", [])
        if not def_contents:
            def_liq = meta.get("defaultLiquid", "water")
            cap = safe_float(meta.get("capacity"), 100.0)
            def_amt = safe_float(meta.get("defaultLiquidAmount"), cap)
            def_contents = [{"liquidId": def_liq, "amount": def_amt}]
        self._set_spawn_liquid_stack([dict(s) for s in def_contents])

    def _on_spawn_empty_liquids(self):
        self._set_spawn_liquid_stack([])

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

        self.frame_add_liquid.setVisible(is_liq)
        self.combo_add_bat_type.setVisible(is_bat)
        self.spin_add_rounds.setVisible(is_mag)

        if is_liq:
            self.lbl_add_stat.setVisible(False)
            self.spin_add_cond.setVisible(False)
            self.lbl_add_preview.setVisible(False)
            self._on_spawn_reset_liquids()
        elif is_bat:
            self.lbl_add_stat.setVisible(True)
            self.lbl_add_stat.setText("Charge (%):")
            self.spin_add_cond.setVisible(True)
            self.spin_add_cond.setValue(100.0)
            b_type = "largebattery" if item_id == "gravbag" else "mediumbattery"
            self.combo_add_bat_type.setCurrentText(b_type)
            self.lbl_add_preview.setVisible(False)
        elif is_mag:
            m_info = MAGAZINE_DATA.get(item_id, {})
            max_r = safe_int(m_info.get("maxRounds"), 30, 0)
            ri = m_info.get("roundItem", "ammo")
            self.lbl_add_stat.setVisible(True)
            self.lbl_add_stat.setText("Rounds:")
            self.spin_add_cond.setVisible(False)
            self.spin_add_rounds.setRange(0, max(1, max_r))
            self.spin_add_rounds.setValue(max_r)
            self.lbl_add_preview.setText(f"Max {max_r} ({ri})")
            self.lbl_add_preview.setVisible(True)
        elif is_gun:
            self.lbl_add_stat.setVisible(True)
            self.lbl_add_stat.setText("Durability (%):")
            self.spin_add_cond.setVisible(True)
            self.spin_add_cond.setValue(100.0)
            g_info = GUN_DATA.get(item_id, {})
            mc = g_info.get("magCapacity", 30)
            ri = g_info.get("roundItem", "round")
            if g_info.get("feedType") == "Direct":
                self.lbl_add_preview.setText(f"Full Tube ({mc} {ri}) + Live Chamber")
            else:
                self.lbl_add_preview.setText(f"Loaded Mag ({mc} {ri}) + Live Chamber")
            self.lbl_add_preview.setVisible(True)
        else:
            self.lbl_add_stat.setVisible(True)
            self.lbl_add_stat.setText("Condition (%):")
            self.spin_add_cond.setVisible(True)
            self.spin_add_cond.setValue(100.0)
            weight = safe_float(meta.get("weight"), 1.0)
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

        if is_liquid_container(item_id):
            stack = self._collect_spawn_liquid_stack()
            cond = 1.0 if sum(s["amount"] for s in stack) > 0.0 else 0.0
            add_item(self.data, item_id, condition=cond, slot=slot, wear_slot=wear_slot, liquid_stack=stack)
        elif is_battery_item(item_id):
            cond = self.spin_add_cond.value() / 100.0
            b_type = self.combo_add_bat_type.currentText().strip() or (
                "largebattery" if item_id == "gravbag" else "mediumbattery"
            )
            add_item(self.data, item_id, condition=cond, slot=slot, wear_slot=wear_slot, battery_type=b_type)
        elif is_magazine_item(item_id):
            add_item(self.data, item_id, condition=1.0, slot=slot, wear_slot=wear_slot, ammo_rounds=self.spin_add_rounds.value())
        else:
            cond = self.spin_add_cond.value() / 100.0
            add_item(self.data, item_id, condition=cond, slot=slot, wear_slot=wear_slot)

        self._update_container_filter_options()
        self._update_destination_options()
        self.populate_table()

    def _on_duplicate(self):
        if not self.data:
            return
        row = self._selected_item_index()
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
        if not (0 <= row < len(items)):
            return

        orig = items[row]
        orig_comp = comps[row] if row < len(comps) else {}
        item_id = str(orig.get("id") or "splint")
        kwargs = {
            "item_id": item_id,
            "condition": safe_float(orig.get("condition"), 1.0),
            "slot": safe_int(orig.get("slot"), 0),
            "wear_slot": orig.get("wearSlot"),
            "label": str(orig.get("label") or ""),
            "swatch": safe_int(orig.get("swatch"), 0),
        }

        if is_liquid_container(item_id, orig_comp):
            kwargs["liquid_stack"] = get_liquid_state(orig, orig_comp)["stack"]
        elif is_battery_item(item_id, orig_comp):
            kwargs["battery_type"] = get_battery_state(orig, orig_comp)["battery_type"]
        elif is_magazine_item(item_id, orig_comp):
            kwargs["ammo_rounds"] = get_magazine_state(orig, orig_comp)["rounds"]
        elif is_gun_item(item_id, orig_comp):
            gstate = get_gun_state(orig, orig_comp)
            kwargs["has_mag"] = gstate["has_mag"]
            kwargs["rounds_in_mag"] = gstate["rounds_in_mag"]
            kwargs["round_in_chamber"] = gstate["round_in_chamber"]

        add_item(self.data, **kwargs)
        self._update_container_filter_options()
        self._update_destination_options()
        self.populate_table()

    def _on_delete(self):
        if not self.data:
            return
        row = self._selected_item_index()
        items = self.data.get("items") or []
        if not (0 <= row < len(items)):
            return

        item = items[row]
        item_id = item.get("id", "")
        children_indices = get_container_children(items, row)

        if children_indices:
            child_names = [items[c].get("id", "") for c in children_indices]
            items_str = "\n".join(f"  - {name}" for name in child_names[:8])
            if len(child_names) > 8:
                items_str += f"\n  ...and {len(child_names) - 8} more"

            msg = QMessageBox(self)
            msg.setIcon(QMessageBox.Icon.Warning)
            msg.setWindowTitle("Delete Storage Container")
            msg.setText(
                f"'{item_id}' contains {len(children_indices)} item(s):\n{items_str}\n\n"
                f"What would you like to do with its contents?"
            )

            btn_del_all = msg.addButton("Delete Container and Contents", QMessageBox.ButtonRole.DestructiveRole)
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
                for idx in sorted([row] + children_indices, reverse=True):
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

        items = self.data.get("items") or []
        orphan_indices = get_orphaned_indices(items)
        if not orphan_indices:
            QMessageBox.information(self, "No Orphans", "No orphaned items found.")
            return

        orphan_names = [
            f"[{i}] {items[i].get('id')} ({items[i].get('wearSlot') or items[i].get('slot')})"
            for i in orphan_indices
        ]
        names_str = "\n".join(f"  - {n}" for n in orphan_names[:8])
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
        btn_move.setStyleSheet("background-color: #059669; color: white; font-weight: 600;")
        btn_del = QPushButton("Delete All Orphaned Items")
        btn_del.setStyleSheet("background-color: #b91c1c; color: white;")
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
