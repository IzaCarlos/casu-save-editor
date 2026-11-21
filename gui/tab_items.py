import random
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidgetItem,
    QAbstractItemView,
    QPushButton,
    QLineEdit,
    QLabel,
    QHeaderView,
    QGroupBox,
    QSplitter,
    QFrame,
    QCheckBox,
    QMessageBox,
    QDialog,
    QMenu,
    QInputDialog,
    QScrollArea,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QStyle,
)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QColor, QBrush, QPixmap, QIcon, QPainter

from core.constants import safe_int, safe_float, safe_bool, SWATCH_COLORS, SWATCH_NAMES, parse_dynamic_value
from core.item_db import ITEM_IDS
from core.item_meta import (
    ITEM_METADATA,
    LIQUID_IDS,
    MAGAZINE_DATA,
    GUN_DATA,
    PLUSHIE_SPRITES,
    STANDARD_MANAGED_COMPONENTS,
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
    is_plushie_item,
    get_plushie_state,
    set_plushie_index,
    calculate_item_weight,
    calculate_max_encumbrance,
    calculate_total_encumbrance,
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
from core.modifier import repair_all_items, add_item, remove_item, normalize_item_indices, find_free_slot
from gui.widgets import (
    NoWheelComboBox,
    NoTrapTableWidget,
    NoOverscrollTableWidget,
    NoOverscrollTreeWidget,
    enable_smooth_scrolling,
    confirm_dialog,
    int_spin,
    float_spin,
    make_slider_spin_control,
    sync_slider_groups,
    get_item_icon,
    get_plushie_icon,
    get_item_display_icon,
    get_liquid_icon,
    get_liquid_color,
    setup_searchable_combo,
    attach_three_state_sorting,
)

ORPHAN_FILTER_TEXT = "Orphaned Items (Missing Container)"
LIQUID_STACK_ROLE = Qt.ItemDataRole.UserRole + 1
LIQUID_CAP_ROLE = Qt.ItemDataRole.UserRole + 2


class LiquidStackDelegate(QStyledItemDelegate):
    """Paints multi-liquid entries inline as: Liquid: [droplet] name amt, ..."""

    def paint(self, painter: QPainter, option, index):
        stack = index.data(LIQUID_STACK_ROLE)
        if not isinstance(stack, list) or not stack:
            super().paint(painter, option, index)
            return

        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ""
        opt.icon = QIcon()
        style = opt.widget.style() if opt.widget else None
        if style:
            style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)

        painter.save()
        rect = option.rect.adjusted(6, 0, -6, 0)
        painter.setClipRect(rect)
        fm = painter.fontMetrics()
        is_sel = bool(opt.state & QStyle.StateFlag.State_Selected)
        base_color = opt.palette.highlightedText().color() if is_sel else QColor("#34d399")
        sep_color = opt.palette.highlightedText().color() if is_sel else QColor("#94a3b8")

        x = rect.left()
        y_base = rect.top() + (rect.height() + fm.ascent() - fm.descent()) // 2
        icon_y = rect.top() + (rect.height() - 16) // 2

        prefix = "Liquid: "
        painter.setPen(base_color)
        painter.drawText(x, y_base, prefix)
        x += fm.horizontalAdvance(prefix)

        cap = index.data(LIQUID_CAP_ROLE)
        single = len(stack) == 1
        for idx, (liq_id, amt) in enumerate(stack):
            if idx > 0:
                sep = ", "
                if x + fm.horizontalAdvance(sep) + 20 > rect.right():
                    painter.setPen(sep_color)
                    painter.drawText(x, y_base, "...")
                    break
                painter.setPen(sep_color)
                painter.drawText(x, y_base, sep)
                x += fm.horizontalAdvance(sep)

            amt_str = f"{amt:.1f} / {cap:.0f} ml" if (single and cap and cap > 0) else (f"{amt:.1f}" if single else f"{amt:.0f}")
            label = f"{liq_id} ({amt_str})" if single else f"{liq_id} {amt_str}"
            needed = 19 + fm.horizontalAdvance(label)
            if idx > 0 and x + needed + 14 > rect.right():
                painter.setPen(sep_color)
                painter.drawText(x, y_base, "...")
                break

            licon = get_liquid_icon(liq_id)
            if not licon.isNull():
                painter.drawPixmap(x, icon_y, licon.pixmap(16, 16))
                x += 19

            if is_sel:
                painter.setPen(opt.palette.highlightedText().color())
            else:
                r, g, b = get_liquid_color(liq_id)
                # Mix toward white for dark-theme readability
                painter.setPen(QColor(min(255, (r + 180) // 2), min(255, (g + 180) // 2), min(255, (b + 180) // 2)))
            painter.drawText(x, y_base, label)
            x += fm.horizontalAdvance(label)

        painter.restore()


class _InventoryTreeItem(QTreeWidgetItem):
    """Tree row supporting numeric sorting on Idx (0), Weight (4), and Slot (5)."""

    def __lt__(self, other: QTreeWidgetItem) -> bool:
        tree = self.treeWidget()
        col = tree.sortColumn() if tree else 0
        if col in (0, 4, 5):
            a = self.data(col, Qt.ItemDataRole.UserRole)
            b = other.data(col, Qt.ItemDataRole.UserRole)
            if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                return a < b
        return self.text(col).lower() < other.text(col).lower()


class ItemsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = None
        self._is_updating = False
        self._nodes_by_idx: dict[int, QTreeWidgetItem] = {}
        self._collapsed_keys: set[tuple] = set()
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
            "Some items may be weighed wrong.\n"
            "Modded items do not carry weight data in the .sv file (defaulting to 1.0 u),\n"
            "and modded containers may use custom encumbrance multipliers, so this reading may be inaccurate."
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
        hdr = self.table.header()
        hdr.setStretchLastSection(False)
        for col_i in (0, 1, 4, 5, 6, 7, 8):
            hdr.setSectionResizeMode(col_i, QHeaderView.ResizeMode.Interactive)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 74)
        self.table.setColumnWidth(1, 200)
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

        self.table_liquids = NoTrapTableWidget()
        self.table_liquids.setColumnCount(3)
        self.table_liquids.setHorizontalHeaderLabels(["Liquid Type", "Amount (ml)", "Remove"])
        self.table_liquids.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table_liquids.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table_liquids.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table_liquids.verticalHeader().setVisible(False)
        self.table_liquids.verticalHeader().setDefaultSectionSize(30)
        self.table_liquids.setMinimumHeight(96)
        self.table_liquids.setMaximumHeight(240)
        liq_box_layout.addWidget(self.table_liquids)

        inspect_layout.addWidget(self.frame_ins_liquid)

        self.frame_ins_battery = QFrame()
        bat_layout = QHBoxLayout(self.frame_ins_battery)
        bat_layout.setContentsMargins(0, 0, 0, 0)

        bat_layout.addWidget(QLabel("Battery:"))
        self.combo_ins_bat_type = NoWheelComboBox()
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

        self.frame_ins_plushie = QFrame()
        plush_layout = QHBoxLayout(self.frame_ins_plushie)
        plush_layout.setContentsMargins(0, 0, 0, 0)
        plush_layout.addWidget(QLabel("Plushie Style:"))
        self.combo_ins_plush = NoWheelComboBox()
        self.combo_ins_plush.setIconSize(QSize(18, 18))
        self.combo_ins_plush.addItem("Random (Game Pool)")
        for p_idx, p_name in enumerate(PLUSHIE_SPRITES):
            self.combo_ins_plush.addItem(get_plushie_icon(p_idx), f"{p_idx}: {p_name}")
        self.combo_ins_plush.currentIndexChanged.connect(self._on_ins_plush_changed)
        plush_layout.addWidget(self.combo_ins_plush, 1)
        self.btn_ins_plush_rand = QPushButton("Randomize")
        self.btn_ins_plush_rand.clicked.connect(self._on_ins_plush_randomize)
        plush_layout.addWidget(self.btn_ins_plush_rand)
        inspect_layout.addWidget(self.frame_ins_plushie)

        self.frame_ins_cond = QFrame()
        cond_layout = QHBoxLayout(self.frame_ins_cond)
        cond_layout.setContentsMargins(0, 0, 0, 0)

        cond_layout.addWidget(QLabel("Condition (%):"))
        self.spin_ins_cond = float_spin(0.0, 100.0)
        self.spin_ins_cond.setValue(100.0)
        self.spin_ins_cond.valueChanged.connect(self._on_ins_cond_edited)
        cond_layout.addWidget(make_slider_spin_control(self.spin_ins_cond), 1)

        inspect_layout.addWidget(self.frame_ins_cond)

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

        # Generic itemComponents inspector for modded / unrecognized components
        self.frame_ins_components = QGroupBox("Components (Raw / Modded)")
        comp_box_layout = QVBoxLayout(self.frame_ins_components)
        comp_box_layout.setContentsMargins(8, 12, 8, 8)
        comp_box_layout.setSpacing(6)

        self.table_components = NoTrapTableWidget()
        self.table_components.setColumnCount(3)
        self.table_components.setHorizontalHeaderLabels(["Component", "Field", "Value"])
        self.table_components.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table_components.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table_components.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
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

        for f in (
            self.frame_ins_liquid,
            self.frame_ins_battery,
            self.frame_ins_mag,
            self.frame_ins_gun,
            self.frame_ins_plushie,
            self.frame_ins_cond,
            self.frame_ins_common,
            self.frame_ins_components,
        ):
            f.setVisible(False)
        self.combo_ins_dest.setEnabled(False)

        self.inspect_scroll.setWidget(self.inspect_box)
        bottom_layout.addWidget(self.inspect_scroll, 4)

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

        self.table_add_liquids = NoTrapTableWidget()
        self.table_add_liquids.setColumnCount(3)
        self.table_add_liquids.setHorizontalHeaderLabels(["Liquid Type", "Amount (ml)", "Remove"])
        self.table_add_liquids.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table_add_liquids.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table_add_liquids.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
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

    def _pick_default_free_spawn_dest(self):
        if not self.data or not self.chk_spawn_autofill.isChecked():
            return
        free_slot = find_free_slot(self.data.get("items") or [])
        if free_slot is not None:
            for idx, d in enumerate(getattr(self, "dest_list", [])):
                if d.get("slot") == free_slot and d.get("wearSlot") is None and d.get("container_idx") is None:
                    self.combo_add_dest.setCurrentIndex(idx)
                    break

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

    def _format_status(self, item: dict, comp: dict):
        item_id = str(item.get("id") or "")
        if is_liquid_container(item_id, comp):
            lstate = get_liquid_state(item, comp)
            stack = lstate["stack"]
            cap = lstate["capacity"]
            total = lstate["total_amount"]
            if not stack or total <= 0.0:
                cap_str = f" (0 / {cap:.0f} ml)" if cap > 0 else " (0 ml)"
                return f"Liquid: EMPTY{cap_str}", "#f87171", QIcon()
            if len(stack) == 1:
                cap_str = f" / {cap:.0f} ml" if cap > 0 else " ml"
                return f"Liquid: {stack[0]['liquidId']} ({stack[0]['amount']:.1f}{cap_str})", "#34d399", QIcon()
            summary = ", ".join(f"{s['liquidId']} ({s['amount']:.0f})" for s in stack)
            cap_str = f"[{total:.0f}/{cap:.0f} ml]" if cap > 0 else f"[{total:.0f} ml]"
            return f"Liquid [{len(stack)}]: {summary} {cap_str}", "#34d399", QIcon()

        if is_battery_item(item_id, comp):
            bstate = get_battery_state(item, comp)
            btype = bstate["battery_type"] or "No battery"
            ch_pct = bstate["charge_pct"]
            b_icon = get_item_icon(btype) if bstate["battery_type"] else get_item_icon(item_id)
            if item_id == "gravbag" and ch_pct <= 0.5:
                return f"Battery: {btype} ({ch_pct:.1f}%) [EXPLOSIVE]", "#f87171", b_icon
            return f"Battery: {btype} ({ch_pct:.1f}%)", "#38bdf8", b_icon

        if is_magazine_item(item_id, comp):
            mstate = get_magazine_state(item, comp)
            r = mstate["rounds"]
            mr = mstate["max_rounds"]
            ri = mstate["round_item"]
            r_icon = get_item_icon(ri) or get_item_icon(item_id)
            if r <= 0:
                return f"Ammo: EMPTY (0 / {mr})", "#f87171", r_icon
            color = "#34d399" if r == mr else "#fb923c"
            return f"Ammo: {r} / {mr} ({ri})", color, r_icon

        if is_gun_item(item_id, comp):
            gstate = get_gun_state(item, comp)
            ch_names = {0: "Live", 1: "Spent", 2: "Empty"}
            ch_str = ch_names.get(gstate["round_in_chamber"], "Empty")
            cond_str = f"Dur: {safe_float(item.get('condition'), 1.0) * 100.0:.0f}%"
            g_icon = get_item_icon(gstate["mag_item"] or gstate["round_item"]) or get_item_icon(item_id)

            if gstate["feed_type"] == "Mag":
                if gstate["has_mag"]:
                    rm = gstate["rounds_in_mag"]
                    mc = gstate["mag_capacity"]
                    color = "#34d399" if rm > 0 else "#fb923c"
                    return f"Mag: {rm}/{mc} | Ch: {ch_str} | {cond_str}", color, g_icon
                return f"No Mag | Ch: {ch_str} | {cond_str}", "#c084fc", g_icon
            rm = gstate["rounds_in_mag"]
            mc = gstate["mag_capacity"]
            color = "#34d399" if rm > 0 else "#fb923c"
            return f"Tube: {rm}/{mc} | Ch: {ch_str} | {cond_str}", color, g_icon

        cond_pct = safe_float(item.get("condition"), 1.0) * 100.0
        return f"{cond_pct:.1f}%", "#e2e8f0", QIcon()

    def _apply_status_cell_data(self, stat_item: QTreeWidgetItem, item: dict, comp: dict, col: int = 3):
        status_text, status_color, status_icon = self._format_status(item, comp)
        stat_item.setText(col, status_text)
        stat_item.setIcon(col, status_icon)
        stat_item.setForeground(col, QBrush(QColor(status_color)))
        item_id = str(item.get("id") or "")
        if is_liquid_container(item_id, comp):
            lstate = get_liquid_state(item, comp)
            stack = lstate["stack"]
            if stack:
                stat_item.setData(col, LIQUID_STACK_ROLE, [(s["liquidId"], s["amount"]) for s in stack])
                stat_item.setData(col, LIQUID_CAP_ROLE, lstate["capacity"])
                lines = [f"• {s['liquidId']}: {s['amount']:.1f} ml" for s in stack]
                if lstate["capacity"] > 0:
                    lines.append(f"Total: {lstate['total_amount']:.1f} / {lstate['capacity']:.0f} ml")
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
        comps = self.data.get("itemComponents") or []
        if not (0 <= src_idx < len(items)) or src_idx == dst_idx:
            return
        hierarchy = analyze_item_hierarchy(items)
        # Prevent dropping a container into itself or its own descendant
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
                it = items.pop(src_idx)
                cp = comps.pop(src_idx) if src_idx < len(comps) else {}
                items.insert(dst_idx, it)
                comps.insert(dst_idx, cp)
        else:
            items[src_idx]["slot"] = find_free_slot(items)
            items[src_idx]["wearSlot"] = None

        normalize_item_indices(self.data)
        new_row = next((i for i, x in enumerate(self.data.get("items") or []) if x is moved_item), 0)
        self._update_container_filter_options()
        self._update_destination_options()
        self.populate_table()
        self._select_item_by_index(new_row)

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
        comps = self.data.get("itemComponents") or []
        hierarchy = analyze_item_hierarchy(items)

        orphans = [h for h in hierarchy if h["is_orphan"]]
        if orphans:
            self.btn_fix_orphans.setText(f"Fix {len(orphans)} Orphaned Item(s)")
            self.btn_fix_orphans.setVisible(True)
        else:
            self.btn_fix_orphans.setVisible(False)

        eff_weight, raw_weight, has_estimated = calculate_total_encumbrance(self.data)

        child_counts: dict[int, int] = {}
        for h_info in hierarchy:
            p_idx = h_info.get("parent_idx")
            if p_idx is not None and not h_info.get("is_orphan"):
                child_counts[p_idx] = child_counts.get(p_idx, 0) + 1

        filter_text = self.txt_filter.text().strip().lower()
        container_filter = self.combo_filter_container.currentText()
        is_filtering = bool(filter_text) or (container_filter != "All Items")
        direct_matches: dict[int, bool] = {}

        for row, item in enumerate(items):
            comp = comps[row] if row < len(comps) else {}
            h_info = hierarchy[row] if row < len(hierarchy) else {}

            item_id = str(item.get("id") or "")
            label = str(item.get("label") or "")
            loc_label = h_info.get("location_label", "")
            depth = h_info.get("depth", 0)
            is_orphan = h_info.get("is_orphan", False)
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
                matches_container = (h_info.get("parent_name") == target and not is_orphan)

            direct_matches[row] = bool(matches_text and matches_container)

            node = _InventoryTreeItem()
            node.setText(0, str(row))
            node.setData(0, Qt.ItemDataRole.UserRole, row)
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
            elif h_info.get("is_container"):
                node.setForeground(1, QBrush(QColor("#f472b6")))

            if is_orphan:
                node.setText(2, loc_label)
                node.setForeground(2, QBrush(QColor("#fb923c")))
            elif depth > 0:
                p_name = h_info.get("parent_name") or "container"
                node.setText(2, f"\u251c\u2500 In {p_name}")
                node.setForeground(2, QBrush(QColor("#38bdf8")))
            else:
                cnt = child_counts.get(row, 0)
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
            self._nodes_by_idx[row] = node

        # Attach child nodes cleanly under parent containers
        for row, node in self._nodes_by_idx.items():
            h_info = hierarchy[row] if row < len(hierarchy) else {}
            p_idx = h_info.get("parent_idx")
            if p_idx is not None and not h_info.get("is_orphan") and p_idx in self._nodes_by_idx and p_idx != row:
                self._nodes_by_idx[p_idx].addChild(node)
            else:
                self.table.addTopLevelItem(node)

        # Apply visibility (show ancestors if a nested child matches) & preserve expand/collapse state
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

        # Use └─ (U+2514 U+2500) on the last visible child inside each bag, ├─ (U+251C U+2500) on others
        for idx, p_node in self._nodes_by_idx.items():
            vis_children = [p_node.child(c_i) for c_i in range(p_node.childCount()) if not p_node.child(c_i).isHidden()]
            for c_pos, ch in enumerate(vis_children):
                ch_idx = ch.data(0, Qt.ItemDataRole.UserRole)
                h_info = hierarchy[ch_idx] if isinstance(ch_idx, int) and ch_idx < len(hierarchy) else {}
                p_name = h_info.get("parent_name") or "container"
                prefix = "\u2514\u2500" if c_pos == len(vis_children) - 1 else "\u251c\u2500"
                ch.setText(2, f"{prefix} In {p_name}")

        self._update_encumbrance_badge(eff_weight, raw_weight, has_estimated, len(items), visible_count)

        self._item_sorter.apply()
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

    def _update_single_row_display(self, row: int):
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
        if not (0 <= row < len(items)):
            return

        node = self._nodes_by_idx.get(row)
        item = items[row]
        comp = comps[row] if row < len(comps) else {}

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
        row = clicked_node.data(0, Qt.ItemDataRole.UserRole)
        if not isinstance(row, int):
            return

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
                self._select_item_by_index(row)
        elif chosen == act_slot0:
            items = self.data.get("items") or []
            if 0 <= row < len(items):
                items[row]["slot"] = 0
                items[row]["wearSlot"] = None
                self._update_container_filter_options()
                self._update_destination_options()
                self.populate_table()
                self._select_item_by_index(row)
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
                self.frame_ins_plushie,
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
        icon = get_item_display_icon(item, comp)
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

        is_vanilla = (item_id in ITEM_METADATA)
        is_liq = is_liquid_container(item_id, comp)
        is_bat = is_battery_item(item_id, comp)
        is_mag = is_magazine_item(item_id, comp)
        is_gun = is_gun_item(item_id, comp)
        is_plush = is_plushie_item(item_id, comp)

        self.frame_ins_liquid.setVisible(is_liq)
        self.frame_ins_battery.setVisible(is_bat)
        self.frame_ins_mag.setVisible(is_mag)
        self.frame_ins_gun.setVisible(is_gun)
        self.frame_ins_plushie.setVisible(is_plush)
        self.frame_ins_cond.setVisible(not is_liq and not is_bat)
        self.frame_ins_common.setVisible(True)
        self.chk_ins_container.setVisible(not is_vanilla)
        self.lbl_ins_placeholder.setVisible(False)
        self.combo_ins_dest.setEnabled(True)

        if is_liq:
            self._populate_inspector_liquids(item, comp)

        if is_plush:
            p_idx = get_plushie_state(item, comp)
            self.combo_ins_plush.blockSignals(True)
            self.combo_ins_plush.setCurrentIndex(p_idx + 1 if 0 <= p_idx < len(PLUSHIE_SPRITES) else 0)
            self.combo_ins_plush.blockSignals(False)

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
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
        if not (0 <= row < len(comps)) or not (0 <= row < len(items)):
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
        is_van = str(items[row].get("id") or "") in ITEM_METADATA
        self._populate_inspector_components(comp, is_vanilla=is_van)
        self._update_single_row_display(row)

    def _on_del_component_field(self):
        if not self.data:
            return
        row = self._selected_item_index()
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
        c_row = self.table_components.currentRow()
        if not (0 <= row < len(comps)) or not (0 <= row < len(items)) or c_row < 0:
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
        is_van = str(items[row].get("id") or "") in ITEM_METADATA
        self._populate_inspector_components(comp, is_vanilla=is_van)
        self._update_single_row_display(row)

    def _populate_liquid_table(self, table: QTableWidget, stack: list[dict], cap: float, on_edit, on_delete):
        table.blockSignals(True)
        table.setRowCount(len(stack))
        max_amt = max([100000.0, cap] + [safe_float(s.get("amount"), 0.0, 0.0) for s in stack])

        for s_idx, s in enumerate(stack):
            combo = NoWheelComboBox()
            combo.setIconSize(QSize(16, 16))
            combo.setMinimumWidth(160)
            combo.view().setMinimumWidth(230)
            setup_searchable_combo(combo, LIQUID_IDS, get_liquid_icon)
            combo.setToolTip("Select a liquid, type to filter, or enter a custom modded liquid ID")
            idx = combo.findText(s["liquidId"])
            if idx >= 0:
                combo.setCurrentIndex(idx)
            else:
                combo.setCurrentText(s["liquidId"])
            combo.currentIndexChanged.connect(lambda _, r=s_idx: on_edit(r))
            if combo.lineEdit():
                combo.lineEdit().editingFinished.connect(lambda r=s_idx: on_edit(r))
            table.setCellWidget(s_idx, 0, combo)

            spin = float_spin(0.0, max_amt)
            spin.setValue(safe_float(s["amount"], 0.0, 0.0, max_amt))
            spin.valueChanged.connect(lambda _, r=s_idx: on_edit(r))
            table.setCellWidget(s_idx, 1, spin)

            btn_del = QPushButton("Remove")
            btn_del.setStyleSheet("color: #f87171; font-weight: 600; padding: 2px 6px;")
            btn_del.clicked.connect(lambda _, r=s_idx: on_delete(r))
            table.setCellWidget(s_idx, 2, btn_del)

        table.setMinimumHeight(min(240, max(96, 32 + 30 * len(stack))))
        table.blockSignals(False)

    def _populate_inspector_liquids(self, item: dict, comp: dict):
        lstate = get_liquid_state(item, comp)
        stack = lstate["stack"]
        cap = lstate["capacity"]
        total = lstate["total_amount"]
        cap_str = f"{cap:.0f}" if cap > 0 else "?"
        self.lbl_ins_liq_info.setText(f"Liquids ({total:.1f} / {cap_str} ml):")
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
        lstate = get_liquid_state(items[row], comps[row])
        cap = lstate["capacity"]
        total = lstate["total_amount"]
        cap_str = f"{cap:.0f}" if cap > 0 else "?"
        self.lbl_ins_liq_info.setText(f"Liquids ({total:.1f} / {cap_str} ml):")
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

    def _on_ins_plush_changed(self):
        if self._is_updating or not self.data:
            return
        row = self._selected_item_index()
        items = self.data.get("items") or []
        comps = self.data.get("itemComponents") or []
        if not (0 <= row < len(items)):
            return
        while len(comps) <= row:
            comps.append({})
        p_idx = self.combo_ins_plush.currentIndex() - 1
        set_plushie_index(comps[row], p_idx)
        icon = get_item_display_icon(items[row], comps[row])
        if not icon.isNull():
            self.lbl_ins_icon.setPixmap(icon.pixmap(24, 24))
        self._update_single_row_display(row)

    def _on_ins_plush_randomize(self):
        if not self.data:
            return
        self.combo_ins_plush.setCurrentIndex(random.randrange(len(PLUSHIE_SPRITES)) + 1)

    def _on_ins_label_edited(self):
        if self._is_updating or not self.data:
            return
        row = self._selected_item_index()
        items = self.data.get("items") or []
        if 0 <= row < len(items):
            lbl = self.txt_ins_label.text().strip()
            items[row]["label"] = lbl
            node = self._nodes_by_idx.get(row)
            if node is not None:
                node.setText(7, lbl if lbl else "[N/a]")
                node.setForeground(7, QBrush(QColor("#e2e8f0" if lbl else "#64748b")))

    def _on_ins_swatch_changed(self):
        if self._is_updating or not self.data:
            return
        row = self._selected_item_index()
        items = self.data.get("items") or []
        if 0 <= row < len(items):
            swatch = self.combo_ins_swatch.currentIndex()
            items[row]["swatch"] = swatch
            node = self._nodes_by_idx.get(row)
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
        row = self._selected_item_index()
        items = self.data.get("items") or []
        if 0 <= row < len(items):
            fav = self.chk_ins_fav.isChecked()
            items[row]["favourited"] = fav
            node = self._nodes_by_idx.get(row)
            if node is not None:
                node.setText(8, "Yes" if fav else "No")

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
        self._select_item_by_index(row)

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

            target_item = items[c_idx if (c_idx is not None and row < c_idx) else row]
            normalize_item_indices(self.data)
            new_row = next((i for i, x in enumerate(self.data.get("items") or []) if x is target_item), 0)

            self._update_container_filter_options()
            self._update_destination_options()
            self.populate_table()
            self._select_item_by_index(new_row)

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

        autofill = self.chk_spawn_autofill.isChecked()
        if autofill and "wearSlot" in meta:
            target_wear = meta["wearSlot"]
            for idx, d in enumerate(getattr(self, "dest_list", [])):
                if d.get("wearSlot") == target_wear and d.get("slot") == -1 and d.get("container_idx") is None:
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
            b_type = "largebattery" if item_id == "gravbag" else "mediumbattery"
            self.combo_add_bat_type.setCurrentText(b_type)
            self.lbl_add_preview.setVisible(not autofill)
            if not autofill:
                self.lbl_add_preview.setText("No battery (Autofill off)")
        elif is_mag:
            m_info = MAGAZINE_DATA.get(item_id, {})
            max_r = safe_int(m_info.get("maxRounds"), 30, 0)
            ri = m_info.get("roundItem", "ammo")
            self.lbl_add_stat.setVisible(True)
            self.lbl_add_stat.setText("Rounds:" if autofill else "Condition (%):")
            self.spin_add_cond.setVisible(not autofill)
            self.spin_add_rounds.setRange(0, max(1, max_r))
            self.spin_add_rounds.setValue(max_r if autofill else 0)
            self.lbl_add_preview.setText(f"Max {max_r} ({ri})" if autofill else f"Empty (0/{max_r})")
            self.lbl_add_preview.setVisible(True)
        elif is_gun:
            self.lbl_add_stat.setVisible(True)
            self.lbl_add_stat.setText("Durability (%):")
            self.spin_add_cond.setVisible(True)
            self.spin_add_cond.setValue(100.0)
            g_info = GUN_DATA.get(item_id, {})
            mc = g_info.get("magCapacity", 30)
            ri = g_info.get("roundItem", "round")
            if not autofill:
                self.lbl_add_preview.setText("Unloaded (Autofill off)")
            elif g_info.get("feedType") == "Direct":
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
            self.lbl_add_preview.setText(f"Base Weight: {weight:.2f} u")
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
            is_root_dest = (d.get("container_idx") is None)
        else:
            slot = 0
            wear_slot = None
            is_root_dest = True

        items = self.data.get("items") or []
        pack_existing_inside_new = False
        existing_root_idx = None

        if is_root_dest:
            hierarchy = analyze_item_hierarchy(items)
            for h in hierarchy:
                if h["depth"] == 0 and not h["is_orphan"]:
                    if slot >= 0 and h["slot"] == slot:
                        existing_root_idx = h["index"]
                        break
                    if slot < 0 and wear_slot and h["wearSlot"] == wear_slot:
                        existing_root_idx = h["index"]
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
                if clicked == btn_cancel:
                    return
                if btn_free and clicked == btn_free:
                    slot = free_slot
                    wear_slot = None
                elif btn_swap and clicked == btn_swap:
                    pack_existing_inside_new = True
                elif btn_move_old and clicked == btn_move_old:
                    ex_item["slot"] = free_slot
                    ex_item["wearSlot"] = None
            elif self.chk_spawn_autofill.isChecked() and slot >= 0 and free_slot is not None and not ex_is_cont:
                slot = free_slot
                wear_slot = None

        autofill = self.chk_spawn_autofill.isChecked()
        if is_liquid_container(item_id):
            stack = self._collect_spawn_liquid_stack()
            cond = 1.0 if sum(s["amount"] for s in stack) > 0.0 else 0.0
            new_it = add_item(self.data, item_id, condition=cond, slot=slot, wear_slot=wear_slot, liquid_stack=stack)
        elif is_battery_item(item_id):
            cond = self.spin_add_cond.value() / 100.0
            b_type = (
                self.combo_add_bat_type.currentText().strip() or ("largebattery" if item_id == "gravbag" else "mediumbattery")
            ) if autofill else ""
            new_it = add_item(self.data, item_id, condition=cond, slot=slot, wear_slot=wear_slot, battery_type=b_type)
        elif is_magazine_item(item_id):
            rounds = self.spin_add_rounds.value() if autofill else 0
            new_it = add_item(self.data, item_id, condition=1.0, slot=slot, wear_slot=wear_slot, ammo_rounds=rounds)
        elif is_gun_item(item_id) and not autofill:
            cond = self.spin_add_cond.value() / 100.0
            new_it = add_item(self.data, item_id, condition=cond, slot=slot, wear_slot=wear_slot, has_mag=False, rounds_in_mag=0, round_in_chamber=2)
        else:
            cond = self.spin_add_cond.value() / 100.0
            new_it = add_item(self.data, item_id, condition=cond, slot=slot, wear_slot=wear_slot)

        if pack_existing_inside_new:
            items_list = self.data.get("items") or []
            comps_list = self.data.get("itemComponents") or []
            new_idx = next((i for i, x in enumerate(items_list) if x is new_it), -1)
            ex_idx = next((i for i, x in enumerate(items_list) if x is ex_item), -1)
            if 0 <= ex_idx < new_idx:
                it = items_list.pop(new_idx)
                cp = comps_list.pop(new_idx) if new_idx < len(comps_list) else {}
                items_list.insert(ex_idx, it)
                comps_list.insert(ex_idx, cp)
                normalize_item_indices(self.data)

        self._update_container_filter_options()
        self._update_destination_options()
        self.populate_table()
        self._pick_default_free_spawn_dest()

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
            if self.isVisible():
                if not confirm_dialog(self, "Delete Item", f"Delete '{item_id}' from inventory?"):
                    return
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

        combo_dest = NoWheelComboBox()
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
