from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QAbstractItemView,
    QPushButton,
    QLineEdit,
    QLabel,
    QSplitter,
    QMessageBox,
    QMenu,
    QDialog,
    QTreeWidgetItem,
)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QColor, QBrush, QIcon

from core.constants import safe_int, safe_float, safe_bool, SWATCH_COLORS, SWATCH_NAMES
from core.item_meta import (
    ITEM_METADATA,
    analyze_item_hierarchy,
    get_container_children,
    get_orphaned_indices,
    get_available_destinations,
    get_liquid_state,
    refill_liquid,
    get_battery_state,
    set_battery_state,
    default_battery_for_item,
    get_magazine_state,
    refill_magazine,
    get_gun_state,
    refill_gun,
    calculate_item_weight,
    calculate_max_encumbrance,
    calculate_total_encumbrance,
    is_liquid_container,
    is_battery_item,
    is_magazine_item,
    is_gun_item,
)
from core.modifier import (
    repair_all_items,
    add_item,
    remove_item,
    normalize_item_indices,
    find_free_slot,
)
from gui.widgets import (
    NoWheelComboBox,
    NoOverscrollTreeWidget,
    enable_smooth_scrolling,
    enable_responsive_columns,
    confirm_dialog,
    get_item_icon,
    get_item_display_icon,
    attach_three_state_sorting,
)
from gui.items_tree import (
    ORPHAN_FILTER_TEXT,
    LIQUID_STACK_ROLE,
    LIQUID_CAP_ROLE,
    LiquidStackDelegate,
    _InventoryTreeItem,
)
from gui.items_orphans import OrphanFixDialog
from gui.items_inspector import ItemsInspectorMixin
from gui.items_spawner import ItemsSpawnerMixin


class ItemsTab(ItemsInspectorMixin, ItemsSpawnerMixin, QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = None
        self._is_updating = False
        self._nodes_by_idx: dict[int, QTreeWidgetItem] = {}
        self._collapsed_keys: set[tuple] = set()
        self._cols_sized = False
        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        top_bar = QHBoxLayout()
        top_bar.setSpacing(8)

        top_bar.addWidget(QLabel("Container Filter:"))
        self.combo_filter_container = NoWheelComboBox()
        self.combo_filter_container.addItem("All Items")
        self.combo_filter_container.currentIndexChanged.connect(self._apply_filter)
        top_bar.addWidget(self.combo_filter_container, 1)

        top_bar.addWidget(QLabel("Search:"))
        self.txt_filter = QLineEdit()
        self.txt_filter.setPlaceholderText("Filter by ID, label, liquid, or container...")
        self.txt_filter.setClearButtonEnabled(True)
        self.txt_filter.textChanged.connect(self._apply_filter)
        top_bar.addWidget(self.txt_filter, 2)

        self.lbl_total_weight = QLabel("0 items | 0.00 / 11.00 u")
        self.lbl_total_weight.setStyleSheet("font-weight: 600; color: #34d399; padding: 0 2px 0 8px;")
        top_bar.addWidget(self.lbl_total_weight)

        self.lbl_weight_help = QLabel("[?]")
        self.lbl_weight_help.setStyleSheet("font-weight: 700; color: #94a3b8; padding-right: 6px;")
        self.lbl_weight_help.setCursor(Qt.CursorShape.WhatsThisCursor)
        self.lbl_weight_help.setToolTip(
            "Some weights and liquid capacities may be wrong.\n"
            "Modded items do not carry weight data in the .sv file (defaulting to 1.0 u),\n"
            "and modded containers may use custom encumbrance multipliers.\n"
            "Maximum capacities for water/liquid containers are also not stored for mods and may be wildly inaccurate (best guess only)."
        )
        top_bar.addWidget(self.lbl_weight_help)
        main_layout.addLayout(top_bar)

        action_bar = QHBoxLayout()
        action_bar.setSpacing(8)

        self.btn_fix_orphans = QPushButton("Fix Orphaned Items")
        self.btn_fix_orphans.setStyleSheet(
            "QPushButton { background-color: #dc2626; border-color: #ef4444; color: #ffffff; font-weight: 600; }"
            "QPushButton:hover { background-color: #ef4444; }"
        )
        self.btn_fix_orphans.setVisible(False)
        self.btn_fix_orphans.clicked.connect(self._on_fix_orphans)
        action_bar.addWidget(self.btn_fix_orphans)

        self.btn_repair_all = QPushButton("Repair, Recharge and Refill All")
        self.btn_repair_all.setToolTip(
            "Sets condition to 100%, recharges batteries, tops up existing liquids (keeps custom liquids, fills empty ones to default), and refills ammo"
        )
        self.btn_repair_all.clicked.connect(self._on_repair_all)
        action_bar.addWidget(self.btn_repair_all)

        self.btn_norm_order = QPushButton("Normalize Order")
        self.btn_norm_order.setToolTip("Reorder item indices to match the game's canonical slot and container serialization order")
        self.btn_norm_order.clicked.connect(self._on_normalize_order)
        action_bar.addWidget(self.btn_norm_order)

        self.btn_expand_all = QPushButton("Expand All")
        self.btn_expand_all.clicked.connect(self._on_expand_all)
        action_bar.addWidget(self.btn_expand_all)

        self.btn_collapse_all = QPushButton("Collapse All")
        self.btn_collapse_all.clicked.connect(self._on_collapse_all)
        action_bar.addWidget(self.btn_collapse_all)

        action_bar.addStretch()

        self.btn_dup = QPushButton("Duplicate")
        self.btn_dup.clicked.connect(self._on_duplicate)
        action_bar.addWidget(self.btn_dup)

        self.btn_del = QPushButton("Delete")
        self.btn_del.setStyleSheet(
            "QPushButton { background-color: #b91c1c; border-color: #dc2626; color: #ffffff; }"
            "QPushButton:hover { background-color: #dc2626; }"
        )
        self.btn_del.clicked.connect(self._on_delete)
        action_bar.addWidget(self.btn_del)
        main_layout.addLayout(action_bar)

        splitter = QSplitter(Qt.Orientation.Vertical)

        self.table = NoOverscrollTreeWidget(on_item_dropped=self._on_tree_item_dropped)
        self.table.setColumnCount(9)
        self.table.setIconSize(QSize(20, 20))
        self.table.setIndentation(22)
        self.table.setRootIsDecorated(True)
        self.table.setAlternatingRowColors(True)
        self.table.setUniformRowHeights(True)
        self.table.setHeaderLabels([
            "Idx", "Item ID", "Location / Container", "Condition / Liquids / Battery",
            "Weight", "Slot", "Wear Slot", "Label", "Fav"
        ])
        enable_responsive_columns(self.table, (74, 195, 235, 270, 72, 48, 86, 108, 44), flex_cols=(2, 3))
        self.table.itemSelectionChanged.connect(self._on_table_selection_changed)
        self.table.itemExpanded.connect(self._on_tree_item_toggled)
        self.table.itemCollapsed.connect(self._on_tree_item_toggled)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setDragEnabled(True)
        self.table.setAcceptDrops(True)
        self.table.setDropIndicatorShown(True)
        self.table.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._on_table_context_menu)
        self._item_sorter = attach_three_state_sorting(self.table, default_col=0)
        self.table.setItemDelegateForColumn(3, LiquidStackDelegate(self.table))
        enable_smooth_scrolling(self.table)
        splitter.addWidget(self.table)

        bottom_widget = QWidget()
        bottom_layout = QHBoxLayout(bottom_widget)
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.setSpacing(10)
        bottom_layout.addWidget(self._build_inspector_panel(), 4)
        bottom_layout.addWidget(self._build_spawner_panel(), 3)

        splitter.addWidget(bottom_widget)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([340, 290])
        main_layout.addWidget(splitter)

    def load_data(self, data: dict):
        self.data = data
        self._update_container_filter_options()
        self._update_destination_options()
        self.populate_table()
        self._pick_default_free_spawn_dest()
        self._on_add_item_selection_changed()

    def _on_normalize_order(self):
        if not self.data:
            return
        normalize_item_indices(self.data)
        self._update_container_filter_options()
        self._update_destination_options()
        self.populate_table()
        self._on_table_selection_changed()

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
            for node in hierarchy:
                if node["is_container"] and not node["is_orphan"]:
                    opt = f"Inside {node['item_id']} ({node['location_label']})"
                    if opt not in seen:
                        seen.add(opt)
                        self.combo_filter_container.addItem(opt)

            if any(node["is_orphan"] for node in hierarchy):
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
            for dest in destinations:
                combo.addItem(dest["label"])
            idx = combo.findText(curr)
            if idx >= 0:
                combo.setCurrentIndex(idx)
            combo.blockSignals(False)

    def _format_status(self, item: dict, comp: dict):
        item_id = str(item.get("id") or "")
        if is_liquid_container(item_id, comp):
            liq_state = get_liquid_state(item, comp)
            stack = liq_state["stack"]
            cap = liq_state["capacity"]
            total = liq_state["total_amount"]
            if not stack or total <= 0.0:
                cap_str = f" (0 / {cap:.0f} ml)" if cap > 0 else " (0 ml)"
                return f"Liquid: EMPTY{cap_str}", "#f87171", QIcon()
            if len(stack) == 1:
                cap_str = f" / {cap:.0f} ml" if cap > 0 else " ml"
                return f"Liquid: {stack[0]['liquidId']} ({stack[0]['amount']:.1f}{cap_str})", "#34d399", QIcon()
            summary = ", ".join(f"{layer['liquidId']} ({layer['amount']:.0f})" for layer in stack)
            cap_str = f"[{total:.0f}/{cap:.0f} ml]" if cap > 0 else f"[{total:.0f} ml]"
            return f"Liquid [{len(stack)}]: {summary} {cap_str}", "#34d399", QIcon()

        if is_battery_item(item_id, comp):
            bat_state = get_battery_state(item, comp)
            bat_type = bat_state["battery_type"] or "No battery"
            charge_pct = bat_state["charge_pct"]
            bat_icon = get_item_icon(bat_type) if bat_state["battery_type"] else get_item_icon(item_id)
            if item_id == "gravbag" and charge_pct <= 0.5:
                return f"Battery: {bat_type} ({charge_pct:.1f}%) [EXPLOSIVE]", "#f87171", bat_icon
            return f"Battery: {bat_type} ({charge_pct:.1f}%)", "#38bdf8", bat_icon

        if is_magazine_item(item_id, comp):
            mag_state = get_magazine_state(item, comp)
            rounds = mag_state["rounds"]
            max_rounds = mag_state["max_rounds"]
            round_item = mag_state["round_item"]
            round_icon = get_item_icon(round_item) or get_item_icon(item_id)
            if rounds <= 0:
                return f"Ammo: EMPTY (0 / {max_rounds})", "#f87171", round_icon
            color = "#34d399" if rounds == max_rounds else "#fb923c"
            return f"Ammo: {rounds} / {max_rounds} ({round_item})", color, round_icon

        if is_gun_item(item_id, comp):
            gun_state = get_gun_state(item, comp)
            ch_names = {0: "Live", 1: "Spent", 2: "Empty"}
            ch_str = ch_names.get(gun_state["round_in_chamber"], "Empty")
            cond_str = f"Dur: {safe_float(item.get('condition'), 1.0) * 100.0:.0f}%"
            gun_icon = get_item_icon(gun_state["mag_item"] or gun_state["round_item"]) or get_item_icon(item_id)

            if gun_state["feed_type"] == "Mag":
                if gun_state["has_mag"]:
                    rm = gun_state["rounds_in_mag"]
                    mc = gun_state["mag_capacity"]
                    color = "#34d399" if rm > 0 else "#fb923c"
                    return f"Mag: {rm}/{mc} | Ch: {ch_str} | {cond_str}", color, gun_icon
                return f"No Mag | Ch: {ch_str} | {cond_str}", "#c084fc", gun_icon
            rm = gun_state["rounds_in_mag"]
            mc = gun_state["mag_capacity"]
            color = "#34d399" if rm > 0 else "#fb923c"
            return f"Tube: {rm}/{mc} | Ch: {ch_str} | {cond_str}", color, gun_icon

        cond_pct = safe_float(item.get("condition"), 1.0) * 100.0
        return f"{cond_pct:.1f}%", "#e2e8f0", QIcon()

    def _apply_status_cell_data(self, stat_item: QTreeWidgetItem, item: dict, comp: dict, col: int = 3):
        status_text, status_color, status_icon = self._format_status(item, comp)
        stat_item.setText(col, status_text)
        stat_item.setIcon(col, status_icon)
        stat_item.setForeground(col, QBrush(QColor(status_color)))
        item_id = str(item.get("id") or "")
        if is_liquid_container(item_id, comp):
            liq_state = get_liquid_state(item, comp)
            stack = liq_state["stack"]
            if stack:
                stat_item.setData(col, LIQUID_STACK_ROLE, [(layer["liquidId"], layer["amount"]) for layer in stack])
                stat_item.setData(col, LIQUID_CAP_ROLE, liq_state["capacity"])
                lines = [f"• {layer['liquidId']}: {layer['amount']:.1f} ml" for layer in stack]
                if liq_state["capacity"] > 0:
                    lines.append(f"Total: {liq_state['total_amount']:.1f} / {liq_state['capacity']:.0f} ml")
                stat_item.setToolTip(col, "\n".join(lines))
                return
        stat_item.setData(col, LIQUID_STACK_ROLE, None)
        stat_item.setData(col, LIQUID_CAP_ROLE, None)
        stat_item.setToolTip(col, "")

    def _update_encumbrance_badge(
        self,
        eff_weight: float,
        raw_weight: float,
        has_estimated: bool,
        total_count: int,
        visible_count: int | None = None,
    ):
        max_enc = calculate_max_encumbrance(self.data or {})
        cnt_str = f"{total_count} items" if (visible_count is None or visible_count == total_count) else f"{visible_count}/{total_count} items"
        self.lbl_total_weight.setText(f"{cnt_str} | {eff_weight:.2f} / {max_enc:.2f} u")
        if eff_weight > max_enc:
            color, state = "#f87171", "Overencumbered"
        elif eff_weight >= max_enc * 0.85:
            color, state = "#facc15", "Near encumbrance limit"
        else:
            color, state = "#34d399", "Normal encumbrance"
        self.lbl_total_weight.setStyleSheet(f"font-weight: 600; color: {color}; padding: 0 2px 0 8px;")
        tip_lines = [
            f"{state}: {eff_weight:.2f} u effective / {max_enc:.2f} u max",
            f"Raw item sum (before container reductions): {raw_weight:.2f} u",
            "(Uses Body.GetTotalEncumberance + STR/RES/hunger/thirst/sickness formula)",
        ]
        if has_estimated:
            tip_lines.append("Note: Modded items/containers without metadata use fallback 1.0 u / 1.0x mult.")
        self.lbl_total_weight.setToolTip("\n".join(tip_lines))

    def _node_collapse_key(self, item: dict) -> tuple:
        return (str(item.get("id") or ""), safe_int(item.get("slot"), -1), item.get("wearSlot"))

    def _on_tree_item_toggled(self, node: QTreeWidgetItem):
        if self._is_updating or not self.data:
            return
        idx = node.data(0, Qt.ItemDataRole.UserRole)
        items = self.data.get("items") or []
        if isinstance(idx, int) and 0 <= idx < len(items):
            key = self._node_collapse_key(items[idx])
            if node.isExpanded():
                self._collapsed_keys.discard(key)
            else:
                self._collapsed_keys.add(key)

    def _on_expand_all(self):
        self._collapsed_keys.clear()
        self.table.expandAll()

    def _on_collapse_all(self):
        if self.data:
            items = self.data.get("items") or []
            for idx, node in self._nodes_by_idx.items():
                if node.childCount() > 0 and 0 <= idx < len(items):
                    self._collapsed_keys.add(self._node_collapse_key(items[idx]))
        self.table.collapseAll()

    def _on_tree_item_dropped(self, src_idx: int, dst_idx: int | None):
        if not self.data:
            return
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if not (0 <= src_idx < len(items)) or src_idx == dst_idx:
            return
        hierarchy = analyze_item_hierarchy(items)
        # don't drop a bag inside itself or one of its own kids
        if dst_idx is not None and 0 <= dst_idx < len(items):
            cur = dst_idx
            seen = set()
            while cur is not None and cur not in seen:
                if cur == src_idx:
                    return
                seen.add(cur)
                cur = hierarchy[cur].get("parent_idx") if cur < len(hierarchy) else None

        moved_item = items[src_idx]
        if dst_idx is not None and 0 <= dst_idx < len(items) and hierarchy[dst_idx].get("is_container"):
            items[src_idx]["slot"] = items[dst_idx].get("slot", -1)
            items[src_idx]["wearSlot"] = items[dst_idx].get("wearSlot")
            if src_idx < dst_idx:
                item = items.pop(src_idx)
                comp = item_comps.pop(src_idx) if src_idx < len(item_comps) else {}
                items.insert(dst_idx, item)
                item_comps.insert(dst_idx, comp)
        else:
            items[src_idx]["slot"] = find_free_slot(items)
            items[src_idx]["wearSlot"] = None

        normalize_item_indices(self.data)
        new_idx = next((i for i, x in enumerate(self.data.get("items") or []) if x is moved_item), 0)
        self._update_container_filter_options()
        self._update_destination_options()
        self.populate_table()
        self._select_item_by_index(new_idx)

    def populate_table(self):
        if not self.data:
            return

        self._is_updating = True
        self.table.blockSignals(True)
        self.table.setUpdatesEnabled(False)
        self.table.setSortingEnabled(False)
        self.table.clear()
        self._nodes_by_idx.clear()

        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        hierarchy = analyze_item_hierarchy(items)

        orphans = [h for h in hierarchy if h["is_orphan"]]
        if orphans:
            self.btn_fix_orphans.setText(f"Fix {len(orphans)} Orphaned Item(s)")
            self.btn_fix_orphans.setVisible(True)
        else:
            self.btn_fix_orphans.setVisible(False)

        eff_weight, raw_weight, has_estimated = calculate_total_encumbrance(self.data)

        child_counts: dict[int, int] = {}
        for node_info in hierarchy:
            p_idx = node_info.get("parent_idx")
            if p_idx is not None and not node_info.get("is_orphan"):
                child_counts[p_idx] = child_counts.get(p_idx, 0) + 1

        filter_text = self.txt_filter.text().strip().lower()
        container_filter = self.combo_filter_container.currentText()
        is_filtering = bool(filter_text) or (container_filter != "All Items")
        direct_matches: dict[int, bool] = {}

        for item_idx, item in enumerate(items):
            comp = item_comps[item_idx] if item_idx < len(item_comps) else {}
            node_info = hierarchy[item_idx] if item_idx < len(hierarchy) else {}

            item_id = str(item.get("id") or "")
            label = str(item.get("label") or "")
            loc_label = node_info.get("location_label", "")
            depth = node_info.get("depth", 0)
            is_orphan = node_info.get("is_orphan", False)
            weight = calculate_item_weight(item)
            status_text, _, _ = self._format_status(item, comp)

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
                matches_container = (node_info.get("parent_name") == target and not is_orphan)

            direct_matches[item_idx] = bool(matches_text and matches_container)

            node = _InventoryTreeItem()
            node.setText(0, str(item_idx))
            node.setData(0, Qt.ItemDataRole.UserRole, item_idx)
            swatch = safe_int(item.get("swatch"), 0, 0, 7)
            if swatch > 0:
                sr, sg, sb = SWATCH_COLORS[swatch]
                node.setForeground(0, QBrush(QColor(sr, sg, sb)))
                node.setBackground(0, QBrush(QColor(sr, sg, sb, 36)))
                node.setToolTip(0, f"Swatch {SWATCH_NAMES[swatch]}")

            node.setText(1, item_id)
            icon = get_item_display_icon(item, comp)
            if not icon.isNull():
                node.setIcon(1, icon)
            if is_orphan:
                node.setForeground(1, QBrush(QColor("#f87171")))
            elif node_info.get("is_container"):
                node.setForeground(1, QBrush(QColor("#f472b6")))

            if is_orphan:
                node.setText(2, loc_label)
                node.setForeground(2, QBrush(QColor("#fb923c")))
            elif depth > 0:
                p_name = node_info.get("parent_name") or "container"
                node.setText(2, f"\u251c\u2500 In {p_name}")
                node.setForeground(2, QBrush(QColor("#38bdf8")))
            else:
                cnt = child_counts.get(item_idx, 0)
                node.setText(2, f"{loc_label} ({cnt} items)" if cnt > 0 else loc_label)
                node.setForeground(2, QBrush(QColor("#facc15")))

            self._apply_status_cell_data(node, item, comp, col=3)

            node.setText(4, f"{weight:.2f} u")
            node.setData(4, Qt.ItemDataRole.UserRole, float(weight))

            slot_num = safe_int(item.get("slot"), 0)
            node.setText(5, str(slot_num))
            node.setData(5, Qt.ItemDataRole.UserRole, slot_num)

            wear = item.get("wearSlot")
            node.setText(6, str(wear) if wear else "N/a")
            if not wear:
                node.setForeground(6, QBrush(QColor("#64748b")))

            node.setText(7, label if label else "[N/a]")
            if not label:
                node.setForeground(7, QBrush(QColor("#64748b")))

            node.setText(8, "Yes" if safe_bool(item.get("favourited")) else "No")
            self._nodes_by_idx[item_idx] = node

        for item_idx, node in self._nodes_by_idx.items():
            node_info = hierarchy[item_idx] if item_idx < len(hierarchy) else {}
            p_idx = node_info.get("parent_idx")
            if p_idx is not None and not node_info.get("is_orphan") and p_idx in self._nodes_by_idx and p_idx != item_idx:
                self._nodes_by_idx[p_idx].addChild(node)
            else:
                self.table.addTopLevelItem(node)

        visible_count = 0

        def _apply_node_visibility(node: QTreeWidgetItem, idx: int) -> bool:
            nonlocal visible_count
            child_vis = False
            for c_i in range(node.childCount()):
                ch = node.child(c_i)
                ch_idx = ch.data(0, Qt.ItemDataRole.UserRole)
                if _apply_node_visibility(ch, ch_idx):
                    child_vis = True
            mine = direct_matches.get(idx, True)
            if mine:
                visible_count += 1
            vis = mine or child_vis
            node.setHidden(not vis)
            if node.childCount() > 0:
                if is_filtering and child_vis:
                    node.setExpanded(True)
                else:
                    it = items[idx] if 0 <= idx < len(items) else {}
                    node.setExpanded(self._node_collapse_key(it) not in self._collapsed_keys)
            return vis

        for t_i in range(self.table.topLevelItemCount()):
            top_node = self.table.topLevelItem(t_i)
            _apply_node_visibility(top_node, top_node.data(0, Qt.ItemDataRole.UserRole))

        for _, p_node in self._nodes_by_idx.items():
            vis_children = [p_node.child(c_i) for c_i in range(p_node.childCount()) if not p_node.child(c_i).isHidden()]
            for c_pos, ch in enumerate(vis_children):
                ch_idx = ch.data(0, Qt.ItemDataRole.UserRole)
                node_info = hierarchy[ch_idx] if isinstance(ch_idx, int) and ch_idx < len(hierarchy) else {}
                p_name = node_info.get("parent_name") or "container"
                prefix = "\u2514\u2500" if c_pos == len(vis_children) - 1 else "\u251c\u2500"
                ch.setText(2, f"{prefix} In {p_name}")

        self._update_encumbrance_badge(eff_weight, raw_weight, has_estimated, len(items), visible_count)

        self._item_sorter.apply()
        if not self._cols_sized:
            self._cols_sized = True
            for col_i in (0, 4, 5, 6, 8):
                self.table.resizeColumnToContents(col_i)
            self.table.setColumnWidth(0, max(76, self.table.columnWidth(0) + 6))
        self.table.setUpdatesEnabled(True)
        self.table.blockSignals(False)
        self._is_updating = False

    def _selected_item_index(self) -> int:
        node = self.table.currentItem()
        if node is None:
            return -1
        val = node.data(0, Qt.ItemDataRole.UserRole)
        return val if isinstance(val, int) else -1

    def _select_item_by_index(self, item_idx: int):
        node = self._nodes_by_idx.get(item_idx)
        if node is not None:
            p = node.parent()
            while p is not None:
                p.setExpanded(True)
                p = p.parent()
            self.table.setCurrentItem(node)

    def _update_single_row_display(self, item_idx: int):
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if not (0 <= item_idx < len(items)):
            return

        node = self._nodes_by_idx.get(item_idx)
        item = items[item_idx]
        comp = item_comps[item_idx] if item_idx < len(item_comps) else {}

        if node is not None:
            icon = get_item_display_icon(item, comp)
            node.setIcon(1, icon if not icon.isNull() else QIcon())
            self._apply_status_cell_data(node, item, comp, col=3)
            weight = calculate_item_weight(item)
            node.setText(4, f"{weight:.2f} u")
            node.setData(4, Qt.ItemDataRole.UserRole, float(weight))

        eff_weight, raw_weight, has_estimated = calculate_total_encumbrance(self.data)
        self._update_encumbrance_badge(eff_weight, raw_weight, has_estimated, len(items))

    def _apply_filter(self):
        self.populate_table()

    def _on_table_context_menu(self, pos):
        if not self.data:
            return
        clicked_node = self.table.itemAt(pos)
        if clicked_node is None:
            return
        self.table.setCurrentItem(clicked_node)
        item_idx = clicked_node.data(0, Qt.ItemDataRole.UserRole)
        if not isinstance(item_idx, int):
            return

        menu = QMenu(self)
        act_repair = menu.addAction("Repair / Refill / Recharge")
        act_dup = menu.addAction("Duplicate")
        act_fav = menu.addAction("Toggle Favourite")
        act_free = menu.addAction("Move to Free Slot")
        menu.addSeparator()
        act_del = menu.addAction("Delete")

        chosen = menu.exec(self.table.viewport().mapToGlobal(pos))
        if chosen == act_repair:
            self._repair_single_item(item_idx)
        elif chosen == act_dup:
            self._on_duplicate()
        elif chosen == act_fav:
            items = self.data.get("items") or []
            if 0 <= item_idx < len(items):
                items[item_idx]["favourited"] = not safe_bool(items[item_idx].get("favourited"))
                self.populate_table()
                self._select_item_by_index(item_idx)
        elif chosen == act_free:
            items = self.data.get("items") or []
            if 0 <= item_idx < len(items):
                free_s = find_free_slot(items)
                items[item_idx]["slot"] = free_s if free_s is not None else 0
                items[item_idx]["wearSlot"] = None
                normalize_item_indices(self.data)
                self._update_container_filter_options()
                self._update_destination_options()
                self.populate_table()
        elif chosen == act_del:
            self._on_delete()

    def _repair_single_item(self, item_idx: int):
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if not (0 <= item_idx < len(items)):
            return
        item = items[item_idx]
        comp = item_comps[item_idx] if item_idx < len(item_comps) else {}
        item["condition"] = 1.0
        item_id = str(item.get("id") or "")
        if is_liquid_container(item_id, comp):
            refill_liquid(item, comp, preserve_contents=True)
        elif is_battery_item(item_id, comp):
            bat_state = get_battery_state(item, comp)
            bat_type = bat_state["battery_type"] or default_battery_for_item(item_id)
            set_battery_state(item, comp, bat_type, 100.0, max_charge=bat_state.get("max_charge") or None)
        elif is_magazine_item(item_id, comp):
            refill_magazine(item, comp)
        elif is_gun_item(item_id, comp):
            refill_gun(item, comp)
        self._update_single_row_display(item_idx)
        self._on_table_selection_changed()

    def _on_duplicate(self):
        if not self.data:
            return
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        item_comps = self.data.get("itemComponents") or []
        if not (0 <= item_idx < len(items)):
            return

        orig = items[item_idx]
        orig_comp = item_comps[item_idx] if item_idx < len(item_comps) else {}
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
            gun_state = get_gun_state(orig, orig_comp)
            kwargs["has_mag"] = gun_state["has_mag"]
            kwargs["rounds_in_mag"] = gun_state["rounds_in_mag"]
            kwargs["round_in_chamber"] = gun_state["round_in_chamber"]

        add_item(self.data, **kwargs)
        self._update_container_filter_options()
        self._update_destination_options()
        self.populate_table()

    def _on_delete(self):
        if not self.data:
            return
        item_idx = self._selected_item_index()
        items = self.data.get("items") or []
        if not (0 <= item_idx < len(items)):
            return

        item = items[item_idx]
        item_id = item.get("id", "")
        children_indices = get_container_children(items, item_idx)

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
            btn_move = msg.addButton("Move Contents to Free Slots", QMessageBox.ButtonRole.ActionRole)
            btn_cancel = msg.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
            msg.exec()
            clicked = msg.clickedButton()

            if clicked is None or clicked == btn_cancel:
                return

            if clicked == btn_move:
                child_objs = [items[c] for c in children_indices]
                remove_item(self.data, item_idx)
                for obj in child_objs:
                    free_s = find_free_slot(self.data.get("items") or [])
                    obj["slot"] = free_s if free_s is not None else -1
                    obj["wearSlot"] = None
                normalize_item_indices(self.data)
            elif clicked == btn_del_all:
                for idx in sorted([item_idx] + children_indices, reverse=True):
                    remove_item(self.data, idx)
        else:
            if self.isVisible():
                if not confirm_dialog(self, "Delete Item", f"Delete '{item_id}' from inventory?"):
                    return
            remove_item(self.data, item_idx)

        self._update_container_filter_options()
        self._update_destination_options()
        self.populate_table()
        self._on_table_selection_changed()

    def _on_fix_orphans(self):
        if not self.data:
            return
        orphan_indices = get_orphaned_indices(self.data.get("items") or [])
        if not orphan_indices:
            if self.isVisible():
                QMessageBox.information(self, "No Orphans", "No orphaned items found.")
            return

        dialog = OrphanFixDialog(self, self.data, orphan_indices)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._update_container_filter_options()
            self._update_destination_options()
            self.populate_table()
            self._on_table_selection_changed()
            if dialog.remaining_orphans and self.isVisible():
                QMessageBox.warning(
                    self,
                    "Some Orphans Remain",
                    f"{len(dialog.remaining_orphans)} item(s) still have no free container or slot.\n"
                    "Clear a held/wear slot or delete them before saving.",
                )

    def _on_repair_all(self):
        if not self.data:
            return
        if self.isVisible():
            if not confirm_dialog(
                self,
                "Repair, Recharge & Refill All",
                "Set condition to 100%, recharge all batteries, and refill all liquids & ammo across your inventory?",
            ):
                return
        repair_all_items(self.data)
        self.populate_table()
        self._on_table_selection_changed()
