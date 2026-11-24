from PyQt6.QtWidgets import (
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QGroupBox,
    QFrame,
    QCheckBox,
    QMessageBox,
)
from PyQt6.QtCore import QSize

from core.constants import safe_int, safe_float
from core.item_db import ITEM_IDS
from core.item_meta import (
    MAGAZINE_DATA,
    GUN_DATA,
    analyze_item_hierarchy,
    get_available_destinations,
    get_item_meta,
    is_liquid_container,
    is_battery_item,
    is_magazine_item,
    is_gun_item,
    is_storage_container,
    default_battery_for_item,
)
from core.modifier import add_item, find_free_slot, normalize_item_indices
from gui.widgets import (
    NoWheelComboBox,
    NoTrapTableWidget,
    enable_responsive_columns,
    float_spin,
    int_spin,
    get_item_icon,
    setup_searchable_combo,
)
from gui.items_tree import populate_liquid_table


class ItemsSpawnerMixin:
    def _build_spawner_panel(self) -> QGroupBox:
        self.add_box = QGroupBox("Spawn Item")
        add_layout = QVBoxLayout(self.add_box)
        add_layout.setSpacing(8)

        add_row1 = QHBoxLayout()
        add_row1.addWidget(QLabel("Item:"))
        self.combo_add_item = NoWheelComboBox()
        self.combo_add_item.setIconSize(QSize(18, 18))
        setup_searchable_combo(self.combo_add_item, ITEM_IDS, get_item_icon)
        self.combo_add_item.currentTextChanged.connect(self._on_add_item_selection_changed)
        add_row1.addWidget(self.combo_add_item, 2)

        add_row1.addWidget(QLabel("Destination:"))
        self.combo_add_dest = NoWheelComboBox()
        add_row1.addWidget(self.combo_add_dest, 2)

        self.chk_spawn_autofill = QCheckBox("Autofill")
        self.chk_spawn_autofill.setChecked(True)
        self.chk_spawn_autofill.setToolTip("Automatically fill wear slot, default liquids, battery, and loaded ammo when spawning")
        self.chk_spawn_autofill.stateChanged.connect(self._on_add_item_selection_changed)
        add_row1.addWidget(self.chk_spawn_autofill)
        add_layout.addLayout(add_row1)

        # liquid stack customization for new WaterContainerItems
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

        self.table_add_liquids = NoTrapTableWidget()
        self.table_add_liquids.setColumnCount(3)
        self.table_add_liquids.setHorizontalHeaderLabels(["Liquid Type", "Amount (ml)", "Remove"])
        enable_responsive_columns(self.table_add_liquids, (185, 95, 75), flex_cols=(0,))
        self.table_add_liquids.verticalHeader().setVisible(False)
        self.table_add_liquids.verticalHeader().setDefaultSectionSize(30)
        self.table_add_liquids.setMinimumHeight(96)
        self.table_add_liquids.setMaximumHeight(160)
        add_liq_layout.addWidget(self.table_add_liquids)
        self.frame_add_liquid.setVisible(False)
        add_layout.addWidget(self.frame_add_liquid)

        self.add_row2 = QHBoxLayout()
        self.lbl_add_stat = QLabel("Condition (%):")
        self.add_row2.addWidget(self.lbl_add_stat)

        self.combo_add_bat_type = NoWheelComboBox()
        self.combo_add_bat_type.setEditable(True)
        self.combo_add_bat_type.addItems(["smallbattery", "mediumbattery", "largebattery"])
        self.combo_add_bat_type.setToolTip("Select battery size or type a modded batteryType ID")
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
        return self.add_box

    def _pick_default_free_spawn_dest(self):
        if not self.data or not self.chk_spawn_autofill.isChecked():
            return
        free_slot = find_free_slot(self.data.get("items") or [])
        if free_slot is not None:
            for idx, dest in enumerate(getattr(self, "dest_list", [])):
                if dest.get("slot") == free_slot and dest.get("wearSlot") is None and dest.get("container_idx") is None:
                    self.combo_add_dest.setCurrentIndex(idx)
                    break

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
        total = sum(layer["amount"] for layer in self._collect_spawn_liquid_stack())
        self.lbl_add_liq_cap.setText(f"Liquids ({total:.1f} / {cap:.0f} ml):")

    def _set_spawn_liquid_stack(self, stack: list[dict]):
        item_id = self.combo_add_item.currentText().strip()
        meta = get_item_meta(item_id)
        cap = safe_float(meta.get("capacity"), 100.0)
        populate_liquid_table(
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
        rem = max(0.0, cap - sum(layer["amount"] for layer in stack))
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
        self._set_spawn_liquid_stack([dict(layer) for layer in def_contents])

    def _on_spawn_empty_liquids(self):
        self._set_spawn_liquid_stack([])

    def _on_add_item_selection_changed(self):
        item_id = self.combo_add_item.currentText().strip()
        if not item_id:
            return

        meta = get_item_meta(item_id)
        if self.data is not None:
            add_dests = get_available_destinations(self.data.get("items") or [], item_id=item_id)
            self.add_dest_list = add_dests
            prev_lbl = self.combo_add_dest.currentText()
            self.combo_add_dest.blockSignals(True)
            self.combo_add_dest.clear()
            for dest in add_dests:
                self.combo_add_dest.addItem(dest["label"])
            prev_idx = self.combo_add_dest.findText(prev_lbl)
            if prev_idx >= 0:
                self.combo_add_dest.setCurrentIndex(prev_idx)
            self.combo_add_dest.blockSignals(False)

        is_liq = is_liquid_container(item_id)
        is_bat = is_battery_item(item_id)
        is_mag = is_magazine_item(item_id)
        is_gun = is_gun_item(item_id)

        autofill = self.chk_spawn_autofill.isChecked()
        if autofill and "wearSlot" in meta:
            target_wear = meta["wearSlot"]
            for idx, dest in enumerate(getattr(self, "add_dest_list", getattr(self, "dest_list", []))):
                if dest.get("wearSlot") == target_wear and dest.get("slot") == -1 and dest.get("container_idx") is None:
                    self.combo_add_dest.setCurrentIndex(idx)
                    break

        self.frame_add_liquid.setVisible(is_liq)
        self.combo_add_bat_type.setVisible(is_bat and autofill)
        self.spin_add_rounds.setVisible(is_mag and autofill)

        if is_liq:
            self.lbl_add_stat.setVisible(False)
            self.spin_add_cond.setVisible(False)
            self.lbl_add_preview.setVisible(False)
            if autofill:
                self._on_spawn_reset_liquids()
            else:
                self._on_spawn_empty_liquids()
        elif is_bat:
            self.lbl_add_stat.setVisible(True)
            self.lbl_add_stat.setText("Charge (%):" if autofill else "Condition (%):")
            self.spin_add_cond.setVisible(True)
            self.spin_add_cond.setValue(100.0)
            self.combo_add_bat_type.setCurrentText(default_battery_for_item(item_id))
            self.lbl_add_preview.setVisible(not autofill)
            if not autofill:
                self.lbl_add_preview.setText("No battery (Autofill off)")
        elif is_mag:
            mag_info = MAGAZINE_DATA.get(item_id, {})
            max_rounds = safe_int(mag_info.get("maxRounds"), 30, 0)
            round_item = mag_info.get("roundItem", "ammo")
            self.lbl_add_stat.setVisible(True)
            self.lbl_add_stat.setText("Rounds:" if autofill else "Condition (%):")
            self.spin_add_cond.setVisible(not autofill)
            self.spin_add_rounds.setRange(0, max(1, max_rounds))
            self.spin_add_rounds.setValue(max_rounds if autofill else 0)
            self.lbl_add_preview.setText(f"Max {max_rounds} ({round_item})" if autofill else f"Empty (0/{max_rounds})")
            self.lbl_add_preview.setVisible(True)
        elif is_gun:
            self.lbl_add_stat.setVisible(True)
            self.lbl_add_stat.setText("Durability (%):")
            self.spin_add_cond.setVisible(True)
            self.spin_add_cond.setValue(100.0)
            gun_info = GUN_DATA.get(item_id, {})
            mag_cap = gun_info.get("magCapacity", 30)
            round_item = gun_info.get("roundItem", "round")
            if not autofill:
                self.lbl_add_preview.setText("Unloaded (Autofill off)")
            elif gun_info.get("feedType") == "Direct":
                self.lbl_add_preview.setText(f"Full Tube ({mag_cap} {round_item}) + Live Chamber")
            else:
                self.lbl_add_preview.setText(f"Loaded Mag ({mag_cap} {round_item}) + Live Chamber")
            self.lbl_add_preview.setVisible(True)
        else:
            self.lbl_add_stat.setVisible(True)
            self.lbl_add_stat.setText("Condition (%):")
            self.spin_add_cond.setVisible(True)
            self.spin_add_cond.setValue(100.0)
            weight = safe_float(meta.get("weight"), 1.0)
            self.lbl_add_preview.setText(f"Base Weight: {weight:.2f} u")
            self.lbl_add_preview.setVisible(True)

    def _on_add_item(self):
        if not self.data:
            return
        item_id = self.combo_add_item.currentText().strip()
        if not item_id:
            return

        dest_idx = self.combo_add_dest.currentIndex()
        dest_list = getattr(self, "add_dest_list", None)
        if dest_list is None:
            dest_list = getattr(self, "dest_list", [])
        if 0 <= dest_idx < len(dest_list):
            dest = dest_list[dest_idx]
            slot = dest["slot"]
            wear_slot = dest["wearSlot"]
            is_root_dest = (dest.get("container_idx") is None)
        else:
            slot = 0
            wear_slot = None
            is_root_dest = True

        items = self.data.get("items") or []
        pack_existing_inside_new = False
        existing_root_idx = None

        if is_root_dest:
            hierarchy = analyze_item_hierarchy(items)
            for node in hierarchy:
                if node["depth"] == 0 and not node["is_orphan"]:
                    if slot >= 0 and node["slot"] == slot:
                        existing_root_idx = node["index"]
                        break
                    if slot < 0 and wear_slot and node["wearSlot"] == wear_slot:
                        existing_root_idx = node["index"]
                        break

        if existing_root_idx is not None:
            ex_item = items[existing_root_idx]
            ex_id = ex_item.get("id", "item")
            ex_is_cont = is_storage_container(ex_id)
            new_is_cont = is_storage_container(item_id)
            free_slot = find_free_slot(items)

            if self.isVisible():
                msg = QMessageBox(self)
                msg.setIcon(QMessageBox.Icon.Question)
                msg.setWindowTitle("Destination Slot Occupied")
                loc_name = f"Slot {slot}" if slot >= 0 else f"Worn ({wear_slot})"
                msg.setText(f"{loc_name} already holds '{ex_id}'. How should '{item_id}' be placed?")
                btn_free = msg.addButton(f"Use Free Slot {free_slot}", QMessageBox.ButtonRole.AcceptRole) if (free_slot is not None and slot >= 0) else None
                btn_swap = msg.addButton(f"Pack '{ex_id}' Inside '{item_id}'", QMessageBox.ButtonRole.ActionRole) if new_is_cont else None
                btn_inside = msg.addButton(f"Put Inside '{ex_id}'", QMessageBox.ButtonRole.ActionRole) if ex_is_cont else None
                btn_move_old = msg.addButton(f"Move '{ex_id}' to Slot {free_slot}", QMessageBox.ButtonRole.ActionRole) if (free_slot is not None and btn_swap is None) else None
                btn_cancel = msg.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
                msg.exec()
                clicked = msg.clickedButton()
                if clicked is None or clicked == btn_cancel:
                    return
                if btn_free and clicked == btn_free:
                    slot = free_slot
                    wear_slot = None
                elif btn_swap and clicked == btn_swap:
                    pack_existing_inside_new = True
                elif btn_inside and clicked == btn_inside:
                    pass
                elif btn_move_old and clicked == btn_move_old:
                    ex_item["slot"] = free_slot
                    ex_item["wearSlot"] = None
            elif self.chk_spawn_autofill.isChecked() and slot >= 0 and free_slot is not None and not ex_is_cont:
                slot = free_slot
                wear_slot = None

        autofill = self.chk_spawn_autofill.isChecked()
        if is_liquid_container(item_id):
            stack = self._collect_spawn_liquid_stack()
            cond = 1.0 if sum(layer["amount"] for layer in stack) > 0.0 else 0.0
            new_item = add_item(self.data, item_id, condition=cond, slot=slot, wear_slot=wear_slot, liquid_stack=stack)
        elif is_battery_item(item_id):
            cond = self.spin_add_cond.value() / 100.0
            bat_type = (
                self.combo_add_bat_type.currentText().strip() or default_battery_for_item(item_id)
            ) if autofill else ""
            new_item = add_item(self.data, item_id, condition=cond, slot=slot, wear_slot=wear_slot, battery_type=bat_type)
        elif is_magazine_item(item_id):
            rounds = self.spin_add_rounds.value() if autofill else 0
            new_item = add_item(self.data, item_id, condition=1.0, slot=slot, wear_slot=wear_slot, ammo_rounds=rounds)
        elif is_gun_item(item_id) and not autofill:
            cond = self.spin_add_cond.value() / 100.0
            new_item = add_item(self.data, item_id, condition=cond, slot=slot, wear_slot=wear_slot, has_mag=False, rounds_in_mag=0, round_in_chamber=2)
        else:
            cond = self.spin_add_cond.value() / 100.0
            new_item = add_item(self.data, item_id, condition=cond, slot=slot, wear_slot=wear_slot)

        if pack_existing_inside_new:
            items_list = self.data.get("items") or []
            comps_list = self.data.get("itemComponents") or []
            new_idx = next((i for i, x in enumerate(items_list) if x is new_item), -1)
            ex_idx = next((i for i, x in enumerate(items_list) if x is ex_item), -1)
            if 0 <= ex_idx < new_idx:
                popped_item = items_list.pop(new_idx)
                popped_comp = comps_list.pop(new_idx) if new_idx < len(comps_list) else {}
                items_list.insert(ex_idx, popped_item)
                comps_list.insert(ex_idx, popped_comp)
                normalize_item_indices(self.data)

        self._update_container_filter_options()
        self._update_destination_options()
        self.populate_table()
        self._pick_default_free_spawn_dest()
