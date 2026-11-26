import random
from PyQt6.QtWidgets import (
    QVBoxLayout,
    QHBoxLayout,
    QTableWidgetItem,
    QPushButton,
    QLineEdit,
    QLabel,
    QGroupBox,
    QFrame,
    QCheckBox,
    QInputDialog,
    QScrollArea,
)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QColor, QBrush, QPixmap, QIcon

from core.constants import safe_int, safe_float, safe_bool, SWATCH_COLORS, SWATCH_NAMES, parse_dynamic_value
from core.item_meta import (
    ITEM_METADATA,
    PLUSHIE_SPRITES,
    BATTERY_CHARGES,
    STANDARD_MANAGED_COMPONENTS,
    EPDA_COMP_KEY,
    CUSTOM_CONTAINER_IDS,
    CUSTOM_NON_CONTAINER_IDS,
    DYNAMIC_CONTAINER_IDS,
    analyze_item_hierarchy,
    get_available_destinations,
    get_liquid_state,
    set_liquid_stack,
    refill_liquid,
    get_battery_state,
    set_battery_state,
    default_battery_for_item,
    get_magazine_state,
    set_magazine_state,
    refill_magazine,
    get_gun_state,
    set_gun_state,
    is_plushie_item,
    get_plushie_state,
    set_plushie_index,
    is_liquid_container,
    is_battery_item,
    is_magazine_item,
    is_gun_item,
    is_storage_container,
)
from core.modifier import normalize_item_indices
from gui.widgets import (
    NoWheelComboBox,
    NoTrapTableWidget,
    enable_smooth_scrolling,
    enable_responsive_columns,
    float_spin,
    int_spin,
    make_slider_spin_control,
    sync_slider_groups,
    get_item_display_icon,
)
from gui.items_tree import populate_liquid_table


class ItemsInspectorMixin:
    def _build_inspector_panel(self) -> QScrollArea:
        self.inspect_scroll = QScrollArea()
        self.inspect_scroll.setWidgetResizable(True)
        self.inspect_scroll.setFrameShape(QFrame.Shape.NoFrame)
        enable_smooth_scrolling(self.inspect_scroll, contain_overscroll=False)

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
        self.combo_ins_dest = NoWheelComboBox()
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

        # Liquids editor
        self.frame_ins_liquid = QFrame()
        liq_box_layout = QVBoxLayout(self.frame_ins_liquid)
        liq_box_layout.setContentsMargins(0, 0, 0, 0)
        liq_box_layout.setSpacing(6)

        liq_hdr = QHBoxLayout()
        self.lbl_ins_liq_info = QLabel("Liquids (0 / 0 ml):")
        self.lbl_ins_liq_info.setStyleSheet("font-weight: 600; color: #38bdf8;")
        self.lbl_ins_liq_info.setToolTip(
            "Total / container max (ml). Modded liquid container maximums are estimated from total / condition and may be inaccurate."
        )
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

        self.table_liquids = NoTrapTableWidget()
        self.table_liquids.setColumnCount(3)
        self.table_liquids.setHorizontalHeaderLabels(["Liquid Type", "Amount (ml)", "Remove"])
        enable_responsive_columns(self.table_liquids, (190, 95, 75), flex_cols=(0,))
        self.table_liquids.verticalHeader().setVisible(False)
        self.table_liquids.verticalHeader().setDefaultSectionSize(30)
        self.table_liquids.setMinimumHeight(96)
        self.table_liquids.setMaximumHeight(240)
        liq_box_layout.addWidget(self.table_liquids)
        inspect_layout.addWidget(self.frame_ins_liquid)

        # Battery editor (presets + custom/modded battery types)
        self.frame_ins_battery = QFrame()
        bat_layout = QHBoxLayout(self.frame_ins_battery)
        bat_layout.setContentsMargins(0, 0, 0, 0)

        bat_layout.addWidget(QLabel("Battery:"))
        self.combo_ins_bat_type = NoWheelComboBox()
        self.combo_ins_bat_type.setEditable(True)
        self.combo_ins_bat_type.setInsertPolicy(NoWheelComboBox.InsertPolicy.NoInsert)
        self.combo_ins_bat_type.setToolTip("Select a vanilla battery size or type a modded batteryType ID")
        self._reset_inspector_battery_choices()
        self.combo_ins_bat_type.currentIndexChanged.connect(self._on_ins_battery_changed)
        if self.combo_ins_bat_type.lineEdit():
            self.combo_ins_bat_type.lineEdit().editingFinished.connect(self._on_ins_battery_changed)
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

        # Magazine editor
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

        # Gun editor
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
        self.combo_ins_gun_chamber = NoWheelComboBox()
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

        # Plushie selector
        self.frame_ins_plushie = QFrame()
        plush_layout = QHBoxLayout(self.frame_ins_plushie)
        plush_layout.setContentsMargins(0, 0, 0, 0)
        plush_layout.addWidget(QLabel("Plushie Style:"))
        self.combo_ins_plush = NoWheelComboBox()
        self.combo_ins_plush.setIconSize(QSize(18, 18))
        self.combo_ins_plush.addItem("Random (Game Pool)")
        for p_idx, p_name in enumerate(PLUSHIE_SPRITES):
            from gui.widgets import get_plushie_icon
            self.combo_ins_plush.addItem(get_plushie_icon(p_idx), f"{p_idx}: {p_name}")
        self.combo_ins_plush.currentIndexChanged.connect(self._on_ins_plush_changed)
        plush_layout.addWidget(self.combo_ins_plush, 1)
        self.btn_ins_plush_rand = QPushButton("Randomize")
        self.btn_ins_plush_rand.clicked.connect(self._on_ins_plush_randomize)
        plush_layout.addWidget(self.btn_ins_plush_rand)
        inspect_layout.addWidget(self.frame_ins_plushie)

        # ePDA read flag
        self.frame_ins_epda = QFrame()
        epda_layout = QHBoxLayout(self.frame_ins_epda)
        epda_layout.setContentsMargins(0, 0, 0, 0)
        self.chk_ins_epda_read = QCheckBox("ePDA Has Been Read")
        self.chk_ins_epda_read.setToolTip("Maps to EPdaScript.hasBeenRead")
        self.chk_ins_epda_read.stateChanged.connect(self._on_ins_epda_read_toggled)
        epda_layout.addWidget(self.chk_ins_epda_read)
        epda_layout.addStretch()
        inspect_layout.addWidget(self.frame_ins_epda)

        # Condition editor
        self.frame_ins_cond = QFrame()
        cond_layout = QHBoxLayout(self.frame_ins_cond)
        cond_layout.setContentsMargins(0, 0, 0, 0)
        cond_layout.addWidget(QLabel("Condition (%):"))
        self.spin_ins_cond = float_spin(0.0, 100.0)
        self.spin_ins_cond.setValue(100.0)
        self.spin_ins_cond.valueChanged.connect(self._on_ins_cond_edited)
        cond_layout.addWidget(make_slider_spin_control(self.spin_ins_cond), 1)
        inspect_layout.addWidget(self.frame_ins_cond)

        # Common fields (label / swatch / fav / container override)
        self.frame_ins_common = QFrame()
        common_layout = QHBoxLayout(self.frame_ins_common)
        common_layout.setContentsMargins(0, 0, 0, 0)

        common_layout.addWidget(QLabel("Label:"))
        self.txt_ins_label = QLineEdit()
        self.txt_ins_label.setPlaceholderText("Optional label")
        self.txt_ins_label.textChanged.connect(self._on_ins_label_edited)
        common_layout.addWidget(self.txt_ins_label)

        common_layout.addWidget(QLabel("Swatch:"))
        self.combo_ins_swatch = NoWheelComboBox()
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
        self.chk_ins_container.setToolTip("Mark this modded/unknown item as a container so other items can be placed inside it")
        self.chk_ins_container.stateChanged.connect(self._on_ins_container_toggled)
        common_layout.addWidget(self.chk_ins_container)
        inspect_layout.addWidget(self.frame_ins_common)

        # Raw / modded components table
        self.frame_ins_components = QGroupBox("Components (Raw / Modded)")
        comp_box_layout = QVBoxLayout(self.frame_ins_components)
        comp_box_layout.setContentsMargins(8, 12, 8, 8)
        comp_box_layout.setSpacing(6)

        self.table_components = NoTrapTableWidget()
        self.table_components.setColumnCount(3)
        self.table_components.setHorizontalHeaderLabels(["Component", "Field", "Value"])
        enable_responsive_columns(self.table_components, (150, 140, 200), flex_cols=(2,))
        self.table_components.verticalHeader().setVisible(False)
        self.table_components.setMinimumHeight(90)
        self.table_components.setMaximumHeight(180)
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

        for frame in (
            self.frame_ins_liquid,
            self.frame_ins_battery,
            self.frame_ins_mag,
            self.frame_ins_gun,
            self.frame_ins_plushie,
            self.frame_ins_epda,
            self.frame_ins_cond,
            self.frame_ins_common,
            self.frame_ins_components,
        ):
            frame.setVisible(False)
        self.combo_ins_dest.setEnabled(False)

        self.inspect_scroll.setWidget(self.inspect_box)
        return self.inspect_scroll

    def _reset_inspector_battery_choices(self):
        self.combo_ins_bat_type.clear()
        self.combo_ins_bat_type.addItem("None", "")
        self.combo_ins_bat_type.addItem("smallbattery (50)", "smallbattery")
        self.combo_ins_bat_type.addItem("mediumbattery (100)", "mediumbattery")
        self.combo_ins_bat_type.addItem("largebattery (300)", "largebattery")

    def _resolve_inspector_battery_type(self) -> str:
        idx = self.combo_ins_bat_type.currentIndex()
        txt = self.combo_ins_bat_type.currentText().strip()
        if 0 <= idx < self.combo_ins_bat_type.count() and txt == self.combo_ins_bat_type.itemText(idx):
            data_val = self.combo_ins_bat_type.itemData(idx)
            if data_val is not None:
                return str(data_val)
        if txt.lower() in ("none", ""):
            return ""
        # strip optional "(cap)" suffix if user edited display text
        return txt.split(" (", 1)[0].strip()

    def _on_table_selection_changed(self):
        if self._is_updating or not self.data:
            return

        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if not (0 <= item_idx < len(items)):
            self.lbl_ins_icon.clear()
            self.lbl_ins_item.setText("- None -")
            self.lbl_ins_orphan_warn.setVisible(False)
            for frame in (
                self.frame_ins_liquid,
                self.frame_ins_battery,
                self.frame_ins_mag,
                self.frame_ins_gun,
                self.frame_ins_plushie,
                self.frame_ins_cond,
                self.frame_ins_common,
                self.frame_ins_components,
            ):
                frame.setVisible(False)
            self.lbl_ins_placeholder.setVisible(True)
            self.combo_ins_dest.setEnabled(False)
            return

        item = items[item_idx]
        comp = item_comps[item_idx] if item_idx < len(item_comps) else {}
        item_id = str(item.get("id") or "")

        self._is_updating = True
        icon = get_item_display_icon(item, comp)
        if not icon.isNull():
            self.lbl_ins_icon.setPixmap(icon.pixmap(24, 24))
        else:
            self.lbl_ins_icon.clear()
        self.lbl_ins_item.setText(f"[{item_idx}] {item_id}")

        hierarchy = analyze_item_hierarchy(items)
        self.ins_dest_list = get_available_destinations(items, item_id=item_id)
        self.combo_ins_dest.blockSignals(True)
        self.combo_ins_dest.clear()
        for dest in self.ins_dest_list:
            self.combo_ins_dest.addItem(dest["label"])

        if item_idx < len(hierarchy):
            node_info = hierarchy[item_idx]
            loc_lbl = node_info.get("location_label", "")
            if node_info.get("is_orphan"):
                if "Invalid wearable" in loc_lbl:
                    warn_txt = "Warning: This item cannot be worn in that slot (and no container is worn there). Move it to a valid slot or container above."
                elif "held item is not a container" in loc_lbl:
                    warn_txt = "Warning: That held slot already holds a non-container item. Move this item to a free slot or container above."
                elif "Unassigned" in loc_lbl:
                    warn_txt = "Warning: Item has no slot or wear slot assigned. Select a valid Location above to restore it."
                else:
                    warn_txt = "Warning: Parent container is missing. Select a valid Location above to restore this item."
                self.lbl_ins_orphan_warn.setText(warn_txt)
                self.lbl_ins_orphan_warn.setVisible(True)
            else:
                self.lbl_ins_orphan_warn.setVisible(False)

            target_slot = node_info["slot"]
            target_wear = node_info["wearSlot"]
            parent_idx = node_info.get("parent_idx")
            matched_idx = -1
            for idx, dest in enumerate(self.ins_dest_list):
                if (
                    dest.get("slot") == target_slot
                    and dest.get("wearSlot") == target_wear
                    and dest.get("container_idx") == parent_idx
                ):
                    matched_idx = idx
                    break
            self.combo_ins_dest.setCurrentIndex(matched_idx)
        self.combo_ins_dest.blockSignals(False)

        is_vanilla = (item_id in ITEM_METADATA)
        is_liq = is_liquid_container(item_id, comp)
        is_bat = is_battery_item(item_id, comp)
        is_mag = is_magazine_item(item_id, comp)
        is_gun = is_gun_item(item_id, comp)
        is_plush = is_plushie_item(item_id, comp)
        is_epda = (item_id == "epda") or (isinstance(comp, dict) and EPDA_COMP_KEY in comp)

        self.frame_ins_liquid.setVisible(is_liq)
        self.frame_ins_battery.setVisible(is_bat)
        self.frame_ins_mag.setVisible(is_mag)
        self.frame_ins_gun.setVisible(is_gun)
        self.frame_ins_plushie.setVisible(is_plush)
        self.frame_ins_epda.setVisible(is_epda)
        self.frame_ins_cond.setVisible(not is_liq and not is_bat)
        self.frame_ins_common.setVisible(True)
        # TODO: custom modded container toggle resets between app runs
        self.chk_ins_container.setVisible(not is_vanilla)
        self.lbl_ins_placeholder.setVisible(False)
        self.combo_ins_dest.setEnabled(True)

        if is_liq:
            self._populate_inspector_liquids(item, comp)

        if is_plush:
            plush_idx = get_plushie_state(item, comp)
            self.combo_ins_plush.blockSignals(True)
            self.combo_ins_plush.setCurrentIndex(plush_idx + 1 if 0 <= plush_idx < len(PLUSHIE_SPRITES) else 0)
            self.combo_ins_plush.blockSignals(False)

        if is_epda:
            epda_comp = (comp or {}).get(EPDA_COMP_KEY) or {}
            self.chk_ins_epda_read.blockSignals(True)
            self.chk_ins_epda_read.setChecked(safe_bool(epda_comp.get("hasBeenRead"), False))
            self.chk_ins_epda_read.blockSignals(False)

        if is_bat:
            bat_state = get_battery_state(item, comp)
            bat_type = bat_state["battery_type"]
            self.combo_ins_bat_type.blockSignals(True)
            self._reset_inspector_battery_choices()
            found_idx = self.combo_ins_bat_type.findData(bat_type)
            if found_idx < 0 and bat_type:
                max_ch = bat_state["max_charge"]
                self.combo_ins_bat_type.addItem(f"{bat_type} ({max_ch:.0f} modded)", bat_type)
                found_idx = self.combo_ins_bat_type.count() - 1
            self.combo_ins_bat_type.setCurrentIndex(max(0, found_idx))
            self.combo_ins_bat_type.blockSignals(False)

            self.spin_ins_bat_charge.blockSignals(True)
            self.spin_ins_bat_charge.setValue(bat_state["charge_pct"])
            self.spin_ins_bat_charge.blockSignals(False)

            if item_id == "gravbag" and bat_state["charge_pct"] <= 0.5:
                self.lbl_ins_bat_warn.setText("DANGER: Empty grav bag explodes!")
            else:
                self.lbl_ins_bat_warn.setText("")

        if is_mag:
            mag_state = get_magazine_state(item, comp)
            self.lbl_ins_mag_info.setText(f"Rounds ({mag_state['round_item']}):")
            self.spin_ins_mag_rounds.blockSignals(True)
            self.spin_ins_mag_rounds.setRange(0, mag_state["max_rounds"])
            self.spin_ins_mag_rounds.setValue(mag_state["rounds"])
            self.spin_ins_mag_rounds.blockSignals(False)

        if is_gun:
            gun_state = get_gun_state(item, comp)
            is_direct = (gun_state["feed_type"] == "Direct")
            self.chk_ins_gun_has_mag.setVisible(not is_direct)
            self.btn_ins_gun_eject_mag.setVisible(not is_direct)

            if is_direct:
                self.lbl_ins_gun_mag_rounds.setText(f"Rounds in Tube ({gun_state['round_item']}):")
                self.btn_ins_gun_refill_mag.setText("Refill Tube")
                self.spin_ins_gun_mag_rounds.setEnabled(True)
            else:
                self.lbl_ins_gun_mag_rounds.setText(f"Rounds in Mag ({gun_state['round_item']}):")
                self.btn_ins_gun_refill_mag.setText("Load / Refill Mag")
                self.spin_ins_gun_mag_rounds.setEnabled(gun_state["has_mag"])

            self.chk_ins_gun_has_mag.blockSignals(True)
            self.chk_ins_gun_has_mag.setChecked(gun_state["has_mag"])
            self.chk_ins_gun_has_mag.blockSignals(False)

            self.spin_ins_gun_mag_rounds.blockSignals(True)
            self.spin_ins_gun_mag_rounds.setRange(0, gun_state["mag_capacity"])
            self.spin_ins_gun_mag_rounds.setValue(gun_state["rounds_in_mag"])
            self.spin_ins_gun_mag_rounds.blockSignals(False)

            self.combo_ins_gun_chamber.blockSignals(True)
            self.combo_ins_gun_chamber.setCurrentIndex(max(0, min(2, gun_state["round_in_chamber"])))
            self.combo_ins_gun_chamber.blockSignals(False)

            self.chk_ins_gun_racked.blockSignals(True)
            self.chk_ins_gun_racked.setChecked(gun_state["racked"])
            self.chk_ins_gun_racked.blockSignals(False)

            self.chk_ins_gun_safe.blockSignals(True)
            self.chk_ins_gun_safe.setChecked(gun_state["safe"])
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
        if item_idx < len(hierarchy):
            is_cont = is_cont or bool(hierarchy[item_idx].get("is_container", False))
        self.chk_ins_container.setChecked(bool(is_cont))
        self.chk_ins_container.blockSignals(False)

        self._populate_inspector_components(comp, is_vanilla=(item_id in ITEM_METADATA))
        self._is_updating = False
        sync_slider_groups(self)

    def _populate_inspector_components(self, comp: dict, is_vanilla: bool = False):
        self.table_components.blockSignals(True)
        rows = []
        if isinstance(comp, dict):
            for c_key, fields in comp.items():
                if c_key in STANDARD_MANAGED_COMPONENTS:
                    continue
                short_name = str(c_key).split(",")[0].strip()
                if isinstance(fields, dict):
                    for f_key, val in fields.items():
                        if isinstance(val, (list, dict)):
                            continue
                        rows.append((c_key, short_name, str(f_key), val))
                elif not isinstance(fields, (list, dict)):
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
        self.table_components.setMinimumHeight(min(180, max(72, 30 + 28 * len(rows))))
        self.frame_ins_components.setVisible((not is_vanilla) or (len(rows) > 0))
        self.table_components.blockSignals(False)

    def _on_component_cell_changed(self, comp_row: int, col: int):
        if self._is_updating or not self.data or col != 2:
            return
        item_idx = self._selected_item_index()
        item_comps = self.data.get("itemComponents") or []
        if not (0 <= item_idx < len(item_comps)):
            return
        comp = item_comps[item_idx]
        comp_cell = self.table_components.item(comp_row, 0)
        field_cell = self.table_components.item(comp_row, 1)
        val_cell = self.table_components.item(comp_row, 2)
        if not (comp_cell and field_cell and val_cell):
            return
        comp_key = comp_cell.data(Qt.ItemDataRole.UserRole)
        field_key = field_cell.text()
        if comp_key not in comp:
            return
        # yes, Unity really jams arbitrary per-component dicts inside a parallel array indexed by item order
        if isinstance(comp[comp_key], dict):
            prev = comp[comp_key].get(field_key)
            new_val = parse_dynamic_value(val_cell.text(), prev)
            comp[comp_key][field_key] = new_val
        else:
            new_val = parse_dynamic_value(val_cell.text(), comp[comp_key])
            comp[comp_key] = new_val
        if str(new_val) != val_cell.text().strip():
            self.table_components.blockSignals(True)
            val_cell.setText(str(new_val))
            self.table_components.blockSignals(False)
        self._update_single_row_display(item_idx)

    def _on_add_component_field(self):
        if not self.data:
            return
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if not (0 <= item_idx < len(item_comps)) or not (0 <= item_idx < len(items)):
            return
        comp = item_comps[item_idx]
        existing = list(comp.keys()) if isinstance(comp, dict) else []
        comp_key, ok = QInputDialog.getItem(
            self, "Add Component Field", "Component Key:", existing or ["CustomComponent"], 0, True
        )
        if not ok or not comp_key.strip():
            return
        field_key, ok = QInputDialog.getText(self, "Add Component Field", "Field Name:")
        if not ok or not field_key.strip():
            return
        val_txt, ok = QInputDialog.getText(self, "Add Component Field", f"Value for '{field_key.strip()}':")
        if not ok:
            return
        comp_dict = comp.setdefault(comp_key.strip(), {})
        if isinstance(comp_dict, dict):
            comp_dict[field_key.strip()] = parse_dynamic_value(val_txt)
        is_van = str(items[item_idx].get("id") or "") in ITEM_METADATA
        self._populate_inspector_components(comp, is_vanilla=is_van)
        self._update_single_row_display(item_idx)

    def _on_del_component_field(self):
        if not self.data:
            return
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        comp_row = self.table_components.currentRow()
        if not (0 <= item_idx < len(item_comps)) or not (0 <= item_idx < len(items)) or comp_row < 0:
            return
        comp = item_comps[item_idx]
        comp_cell = self.table_components.item(comp_row, 0)
        field_cell = self.table_components.item(comp_row, 1)
        if not (comp_cell and field_cell):
            return
        comp_key = comp_cell.data(Qt.ItemDataRole.UserRole)
        field_key = field_cell.text()
        if isinstance(comp.get(comp_key), dict):
            comp[comp_key].pop(field_key, None)
            if not comp[comp_key]:
                comp.pop(comp_key, None)
        is_van = str(items[item_idx].get("id") or "") in ITEM_METADATA
        self._populate_inspector_components(comp, is_vanilla=is_van)
        self._update_single_row_display(item_idx)

    def _populate_inspector_liquids(self, item: dict, comp: dict):
        liq_state = get_liquid_state(item, comp)
        stack = liq_state["stack"]
        cap = liq_state["capacity"]
        total = liq_state["total_amount"]
        cap_str = f"{cap:.0f}" if cap > 0 else "?"
        self.lbl_ins_liq_info.setText(f"Liquids ({total:.1f} / {cap_str} ml):")
        populate_liquid_table(
            self.table_liquids,
            stack,
            cap,
            self._on_liquid_row_edited,
            self._on_liquid_row_delete,
        )

    def _on_liquid_row_edited(self, _row_idx: int):
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if not (0 <= item_idx < len(items)):
            return

        new_stack = []
        for r in range(self.table_liquids.rowCount()):
            combo = self.table_liquids.cellWidget(r, 0)
            spin = self.table_liquids.cellWidget(r, 1)
            if combo and spin:
                new_stack.append({"liquidId": combo.currentText().strip(), "amount": spin.value()})

        set_liquid_stack(items[item_idx], item_comps[item_idx], new_stack)
        liq_state = get_liquid_state(items[item_idx], item_comps[item_idx])
        cap = liq_state["capacity"]
        total = liq_state["total_amount"]
        cap_str = f"{cap:.0f}" if cap > 0 else "?"
        self.lbl_ins_liq_info.setText(f"Liquids ({total:.1f} / {cap_str} ml):")
        self._update_single_row_display(item_idx)

    def _on_liquid_row_delete(self, row_idx: int):
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if not (0 <= item_idx < len(items)):
            return

        liq_state = get_liquid_state(items[item_idx], item_comps[item_idx])
        stack = liq_state["stack"]
        if 0 <= row_idx < len(stack):
            stack.pop(row_idx)
            set_liquid_stack(items[item_idx], item_comps[item_idx], stack)
            self._populate_inspector_liquids(items[item_idx], item_comps[item_idx])
            self._update_single_row_display(item_idx)

    def _on_ins_add_liquid_row(self):
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if not (0 <= item_idx < len(items)):
            return

        liq_state = get_liquid_state(items[item_idx], item_comps[item_idx])
        stack = liq_state["stack"]
        cap = liq_state["capacity"]
        total = liq_state["total_amount"]
        rem = max(0.0, cap - total)
        def_liq = "water" if not stack else "saline"

        stack.append({"liquidId": def_liq, "amount": rem})
        set_liquid_stack(items[item_idx], item_comps[item_idx], stack)
        self._populate_inspector_liquids(items[item_idx], item_comps[item_idx])
        self._update_single_row_display(item_idx)

    def _on_ins_refill_default(self):
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if 0 <= item_idx < len(items):
            refill_liquid(items[item_idx], item_comps[item_idx])
            self._populate_inspector_liquids(items[item_idx], item_comps[item_idx])
            self._update_single_row_display(item_idx)

    def _on_ins_empty_all_liquids(self):
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if 0 <= item_idx < len(items):
            set_liquid_stack(items[item_idx], item_comps[item_idx], [])
            self._populate_inspector_liquids(items[item_idx], item_comps[item_idx])
            self._update_single_row_display(item_idx)

    def _on_ins_battery_changed(self):
        if self._is_updating or not self.data:
            return
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if not (0 <= item_idx < len(items)):
            return

        bat_type = self._resolve_inspector_battery_type()
        charge_pct = self.spin_ins_bat_charge.value()
        set_battery_state(items[item_idx], item_comps[item_idx], bat_type, charge_pct)

        if bat_type and bat_type not in BATTERY_CHARGES and self.combo_ins_bat_type.findData(bat_type) < 0:
            self.combo_ins_bat_type.blockSignals(True)
            max_ch = get_battery_state(items[item_idx], item_comps[item_idx])["max_charge"]
            self.combo_ins_bat_type.addItem(f"{bat_type} ({max_ch:.0f} modded)", bat_type)
            self.combo_ins_bat_type.setCurrentIndex(self.combo_ins_bat_type.count() - 1)
            self.combo_ins_bat_type.blockSignals(False)

        if items[item_idx].get("id") == "gravbag" and charge_pct <= 0.5:
            self.lbl_ins_bat_warn.setText("DANGER: Empty grav bag explodes!")
        else:
            self.lbl_ins_bat_warn.setText("")

        self._update_single_row_display(item_idx)

    def _on_ins_recharge_battery(self):
        self.spin_ins_bat_charge.setValue(100.0)
        self._on_ins_battery_changed()

    def _on_ins_mag_rounds_edited(self):
        if self._is_updating or not self.data:
            return
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if not (0 <= item_idx < len(items)):
            return
        set_magazine_state(items[item_idx], item_comps[item_idx], rounds=self.spin_ins_mag_rounds.value())
        self._update_single_row_display(item_idx)

    def _on_ins_mag_refill(self):
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if 0 <= item_idx < len(items):
            refill_magazine(items[item_idx], item_comps[item_idx])
            mag_state = get_magazine_state(items[item_idx], item_comps[item_idx])
            self.spin_ins_mag_rounds.blockSignals(True)
            self.spin_ins_mag_rounds.setValue(mag_state["rounds"])
            self.spin_ins_mag_rounds.blockSignals(False)
            self._update_single_row_display(item_idx)

    def _on_ins_mag_empty(self):
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if 0 <= item_idx < len(items):
            set_magazine_state(items[item_idx], item_comps[item_idx], rounds=0)
            self.spin_ins_mag_rounds.blockSignals(True)
            self.spin_ins_mag_rounds.setValue(0)
            self.spin_ins_mag_rounds.blockSignals(False)
            self._update_single_row_display(item_idx)

    def _sync_gun_from_ui(self):
        if self._is_updating or not self.data:
            return
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if not (0 <= item_idx < len(items)):
            return
        gun_state = get_gun_state(items[item_idx], item_comps[item_idx])
        is_direct = (gun_state["feed_type"] == "Direct")
        has_mag = True if is_direct else self.chk_ins_gun_has_mag.isChecked()
        set_gun_state(
            items[item_idx],
            item_comps[item_idx],
            has_mag=has_mag,
            rounds_in_mag=self.spin_ins_gun_mag_rounds.value(),
            round_in_chamber=self.combo_ins_gun_chamber.currentIndex(),
            safe=self.chk_ins_gun_safe.isChecked(),
            racked=self.chk_ins_gun_racked.isChecked(),
        )
        self._update_single_row_display(item_idx)

    def _on_ins_gun_has_mag_toggled(self):
        if self._is_updating or not self.data:
            return
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if not (0 <= item_idx < len(items)):
            return
        has_mag = self.chk_ins_gun_has_mag.isChecked()
        self.spin_ins_gun_mag_rounds.setEnabled(has_mag)
        gun_state = get_gun_state(items[item_idx], item_comps[item_idx])
        rounds = gun_state["rounds_in_mag"]
        if not has_mag:
            rounds = 0
        elif rounds == 0:
            rounds = gun_state["mag_capacity"]
        self.spin_ins_gun_mag_rounds.blockSignals(True)
        self.spin_ins_gun_mag_rounds.setValue(rounds)
        self.spin_ins_gun_mag_rounds.blockSignals(False)
        self._sync_gun_from_ui()

    def _on_ins_gun_refill_mag(self):
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if not (0 <= item_idx < len(items)):
            return
        gun_state = get_gun_state(items[item_idx], item_comps[item_idx])
        self.chk_ins_gun_has_mag.blockSignals(True)
        self.chk_ins_gun_has_mag.setChecked(True)
        self.chk_ins_gun_has_mag.blockSignals(False)
        self.spin_ins_gun_mag_rounds.setEnabled(True)
        self.spin_ins_gun_mag_rounds.blockSignals(True)
        self.spin_ins_gun_mag_rounds.setValue(gun_state["mag_capacity"])
        self.spin_ins_gun_mag_rounds.blockSignals(False)
        self._sync_gun_from_ui()

    def _on_ins_gun_eject_mag(self):
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        if not (0 <= item_idx < len(items)):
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
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        if 0 <= item_idx < len(items):
            items[item_idx]["condition"] = self.spin_ins_cond.value() / 100.0
            self._update_single_row_display(item_idx)

    def _on_ins_plush_changed(self):
        if self._is_updating or not self.data:
            return
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if not (0 <= item_idx < len(items)):
            return
        while len(item_comps) <= item_idx:
            item_comps.append({})
        plush_idx = self.combo_ins_plush.currentIndex() - 1
        set_plushie_index(item_comps[item_idx], plush_idx)
        icon = get_item_display_icon(items[item_idx], item_comps[item_idx])
        if not icon.isNull():
            self.lbl_ins_icon.setPixmap(icon.pixmap(24, 24))
        self._update_single_row_display(item_idx)

    def _on_ins_plush_randomize(self):
        if not self.data:
            return
        self.combo_ins_plush.setCurrentIndex(random.randrange(len(PLUSHIE_SPRITES)) + 1)

    def _on_ins_epda_read_toggled(self):
        if self._is_updating or not self.data:
            return
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if not (0 <= item_idx < len(items)):
            return
        while len(item_comps) <= item_idx:
            item_comps.append({})
        comp = item_comps[item_idx]
        if not isinstance(comp, dict):
            comp = {}
            item_comps[item_idx] = comp
        epda = comp.setdefault(EPDA_COMP_KEY, {"savedIndex": -1, "hasBeenRead": False})
        epda["hasBeenRead"] = self.chk_ins_epda_read.isChecked()
        is_van = str(items[item_idx].get("id") or "") in ITEM_METADATA
        self._populate_inspector_components(comp, is_vanilla=is_van)
        self._update_single_row_display(item_idx)

    def _on_ins_label_edited(self):
        if self._is_updating or not self.data:
            return
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        if 0 <= item_idx < len(items):
            lbl = self.txt_ins_label.text().strip()
            items[item_idx]["label"] = lbl
            node = self._nodes_by_idx.get(item_idx)
            if node is not None:
                node.setText(7, lbl if lbl else "[N/a]")
                node.setForeground(7, QBrush(QColor("#e2e8f0" if lbl else "#64748b")))

    def _on_ins_swatch_changed(self):
        if self._is_updating or not self.data:
            return
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        if 0 <= item_idx < len(items):
            swatch = self.combo_ins_swatch.currentIndex()
            items[item_idx]["swatch"] = swatch
            node = self._nodes_by_idx.get(item_idx)
            if node is not None:
                if swatch > 0:
                    sr, sg, sb = SWATCH_COLORS[swatch]
                    node.setForeground(0, QBrush(QColor(sr, sg, sb)))
                    node.setBackground(0, QBrush(QColor(sr, sg, sb, 36)))
                    node.setToolTip(0, f"Swatch {SWATCH_NAMES[swatch]}")
                else:
                    node.setForeground(0, QBrush())
                    node.setBackground(0, QBrush())
                    node.setToolTip(0, "")

    def _on_ins_fav_edited(self):
        if self._is_updating or not self.data:
            return
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        if 0 <= item_idx < len(items):
            fav = self.chk_ins_fav.isChecked()
            items[item_idx]["favourited"] = fav
            node = self._nodes_by_idx.get(item_idx)
            if node is not None:
                node.setText(8, "Yes" if fav else "No")

    def _on_ins_container_toggled(self):
        if self._is_updating or not self.data:
            return
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        if not (0 <= item_idx < len(items)):
            return
        item_id = items[item_idx].get("id", "")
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
        self._select_item_by_index(item_idx)

    def _on_ins_dest_changed(self):
        if self._is_updating or not self.data:
            return
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if not (0 <= item_idx < len(items)):
            return

        idx = self.combo_ins_dest.currentIndex()
        dest_list = getattr(self, "ins_dest_list", None)
        if dest_list is None:
            dest_list = getattr(self, "dest_list", [])
        if not (0 <= idx < len(dest_list)):
            return

        dest = dest_list[idx]
        moved_item = items[item_idx]
        c_idx = dest.get("container_idx")

        # block putting an item inside itself
        if c_idx == item_idx:
            return

        moved_item["slot"] = dest["slot"]
        moved_item["wearSlot"] = dest["wearSlot"]

        if c_idx is not None and 0 <= c_idx < len(items):
            cont_obj = items[c_idx]
            if item_idx < c_idx:
                popped_item = items.pop(item_idx)
                popped_comp = item_comps.pop(item_idx) if item_idx < len(item_comps) else {}
                new_cont_idx = next((i for i, x in enumerate(items) if x is cont_obj), len(items) - 1)
                items.insert(new_cont_idx + 1, popped_item)
                item_comps.insert(new_cont_idx + 1, popped_comp)

        normalize_item_indices(self.data)
        new_idx = next((i for i, x in enumerate(self.data.get("items") or []) if x is moved_item), 0)

        self._update_container_filter_options()
        self._update_destination_options()
        self.populate_table()
        self._select_item_by_index(new_idx)
