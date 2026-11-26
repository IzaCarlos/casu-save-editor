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
    QLineEdit,
    QSplitter,
    QInputDialog,
    QScrollArea,
    QMessageBox,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QBrush

from core.constants import LIMB_NAMES, safe_int, safe_float, safe_bool, parse_dynamic_value
from core.config import get_preferences
from core.modifier import (
    heal_limbs,
    set_limb_prosthetic,
    apply_prosthetic_to_limb,
    apply_prosthetic_to_stump,
    set_limb_dismembered,
    clear_limb_tourniquets,
    clear_limb_splints,
    get_limb_splint,
    set_limb_splint,
    get_limb_chilled,
    set_limb_chilled,
)
from gui.widgets import (
    int_spin,
    float_spin,
    make_slider_spin_control,
    make_sublabel_pair,
    sync_slider_groups,
    NoWheelComboBox,
    NoOverscrollTableWidget,
    enable_smooth_scrolling,
    enable_responsive_columns,
    confirm_dialog,
)
from gui.paperdoll import PaperdollWidget

INSPECTOR_LIMB_KEYS = {
    "prostheticInfo",
    "skinHealth",
    "muscleHealth",
    "broken",
    "dislocated",
    "dismembered",
    "infected",
    "blockedBleeding",
    "bleedAmount",
    "pain",
    "shrapnel",
    "infectionAmount",
    "boneHealTimer",
    "dislocationTimer",
    "bandageSlowAmount",
    "disinfectionTime",
    "splinted",
}


class LimbsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = None
        self._is_updating = False
        self._show_all_fields = bool(get_preferences().get("show_all_limb_fields", False))
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        top_bar = QHBoxLayout()
        top_bar.setSpacing(8)

        self.btn_fix_all = QPushButton("Heal All Limbs")
        self.btn_fix_all.setStyleSheet(
            "QPushButton { background-color: #0d9488; border-color: #14b8a6; color: #ffffff; font-weight: 600; }"
            "QPushButton:hover { background-color: #14b8a6; }"
        )
        self.btn_fix_all.clicked.connect(self._on_fix_all)
        top_bar.addWidget(self.btn_fix_all)

        self.combo_quick_pros = QComboBox()
        self.combo_quick_pros.setEditable(True)
        self.combo_quick_pros.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.combo_quick_pros.setMinimumContentsLength(17)
        self.combo_quick_pros.setMinimumWidth(170)
        self.combo_quick_pros.addItems(["steelprosthesis", "peglimb", "peo"])
        self.combo_quick_pros.setToolTip("Select a vanilla prosthetic or type a custom modded item ID")
        top_bar.addWidget(self.combo_quick_pros)

        self.btn_prosthetic_dismembered = QPushButton("Attach to Dismembered")
        self.btn_prosthetic_dismembered.clicked.connect(self._on_attach_all_prosthetics)
        top_bar.addWidget(self.btn_prosthetic_dismembered)

        self.btn_remove_prosthetics = QPushButton("Remove All Prosthetics")
        self.btn_remove_prosthetics.clicked.connect(self._on_remove_all_prosthetics)
        top_bar.addWidget(self.btn_remove_prosthetics)

        top_bar.addStretch()
        layout.addLayout(top_bar)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        left_pane = QWidget()
        left_pane_layout = QVBoxLayout(left_pane)
        left_pane_layout.setContentsMargins(0, 0, 0, 0)
        left_pane_layout.setSpacing(8)

        self.doll_box = QGroupBox("Wound View")
        doll_layout = QVBoxLayout(self.doll_box)
        doll_layout.setContentsMargins(6, 10, 6, 6)
        doll_layout.setSpacing(2)

        self.paperdoll = PaperdollWidget()
        self.paperdoll.limb_selected.connect(self._on_paperdoll_limb_clicked)
        doll_layout.addWidget(self.paperdoll, 1)

        left_pane_layout.addWidget(self.doll_box, 3)

        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["Limb", "Skin", "Muscle", "Status"])
        enable_responsive_columns(self.table, (145, 52, 56, 115), flex_cols=(0, 3))
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        enable_smooth_scrolling(self.table)
        left_pane_layout.addWidget(self.table, 2)

        splitter.addWidget(left_pane)

        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        enable_smooth_scrolling(right_scroll)
        right_container = QWidget()
        right_layout = QVBoxLayout(right_container)
        right_layout.setContentsMargins(8, 0, 8, 8)
        right_layout.setSpacing(10)

        self.inspect_box = QGroupBox("Selected Limb Inspector")
        ins_box_layout = QVBoxLayout(self.inspect_box)
        ins_box_layout.setSpacing(8)

        header_row = QHBoxLayout()
        self.lbl_selected_limb = QLabel("- Select a limb in table -")
        self.lbl_selected_limb.setStyleSheet("font-weight: 600; font-size: 14px; color: #34d399;")
        header_row.addWidget(self.lbl_selected_limb)
        header_row.addStretch()

        self.btn_heal_selected_limb = QPushButton("Heal This Limb")
        self.btn_heal_selected_limb.setStyleSheet(
            "QPushButton { background-color: #0d9488; border-color: #14b8a6; color: #ffffff; font-weight: 600; }"
            "QPushButton:hover { background-color: #14b8a6; }"
        )
        self.btn_heal_selected_limb.clicked.connect(self._on_heal_selected_limb)
        header_row.addWidget(self.btn_heal_selected_limb)
        ins_box_layout.addLayout(header_row)

        health_grid = QGridLayout()
        health_grid.setHorizontalSpacing(12)
        health_grid.setVerticalSpacing(8)
        health_grid.setColumnStretch(1, 1)
        health_grid.setColumnStretch(3, 1)

        self.lbl_skin = QLabel("Skin Health:")
        health_grid.addWidget(self.lbl_skin, 0, 0)
        self.spin_skin = float_spin(0.0, 100.0, decimals=1)
        self.spin_skin.valueChanged.connect(self._on_inspector_stat_changed)
        health_grid.addWidget(make_slider_spin_control(self.spin_skin), 0, 1)

        self.lbl_muscle = QLabel("Muscle Health:")
        health_grid.addWidget(self.lbl_muscle, 0, 2)
        self.spin_muscle = float_spin(0.0, 100.0, decimals=1)
        self.spin_muscle.valueChanged.connect(self._on_inspector_stat_changed)
        health_grid.addWidget(make_slider_spin_control(self.spin_muscle), 0, 3)

        health_grid.addWidget(QLabel("Bleed Amount:"), 1, 0)
        self.spin_bleed = float_spin(0.0, 100.0, decimals=1)
        self.spin_bleed.valueChanged.connect(self._on_inspector_stat_changed)
        health_grid.addWidget(make_slider_spin_control(self.spin_bleed), 1, 1)

        health_grid.addWidget(QLabel("Pain:"), 1, 2)
        self.spin_pain = float_spin(0.0, 100.0, decimals=1)
        self.spin_pain.valueChanged.connect(self._on_inspector_stat_changed)
        health_grid.addWidget(make_slider_spin_control(self.spin_pain), 1, 3)

        health_grid.addWidget(QLabel("Shrapnel:"), 2, 0)
        self.spin_shrapnel = int_spin(0, 9999)
        self.spin_shrapnel.valueChanged.connect(self._on_inspector_stat_changed)
        health_grid.addWidget(self.spin_shrapnel, 2, 1)

        health_grid.addWidget(QLabel("Infection:"), 2, 2)
        self.spin_infection = float_spin(0.0, 100.0, decimals=1)
        self.spin_infection.valueChanged.connect(self._on_inspector_stat_changed)
        health_grid.addWidget(make_slider_spin_control(self.spin_infection), 2, 3)

        self.spin_bone_timer = float_spin(-9999.0, 100.0, decimals=2)
        self.spin_bone_timer.valueChanged.connect(self._on_inspector_stat_changed)
        bone_lbl, bone_wrap, self.lbl_bone_time = self._make_timer_pair("Bone Heal Timer:", self.spin_bone_timer)
        health_grid.addWidget(bone_lbl, 3, 0)
        health_grid.addWidget(bone_wrap, 3, 1)

        self.spin_disloc_timer = float_spin(-9999.0, 100.0, decimals=2)
        self.spin_disloc_timer.valueChanged.connect(self._on_inspector_stat_changed)
        disloc_lbl, disloc_wrap, self.lbl_disloc_time = self._make_timer_pair("Dislocation Timer:", self.spin_disloc_timer)
        health_grid.addWidget(disloc_lbl, 3, 2)
        health_grid.addWidget(disloc_wrap, 3, 3)

        health_grid.addWidget(QLabel("Bandage Slow:"), 4, 0)
        self.spin_bandage = float_spin(0.0, 1000.0, decimals=2)
        self.spin_bandage.valueChanged.connect(self._on_inspector_stat_changed)
        health_grid.addWidget(make_slider_spin_control(self.spin_bandage, slider_min=0.0, slider_max=100.0), 4, 1)

        health_grid.addWidget(QLabel("Disinfection Time:"), 4, 2)
        self.spin_disinfection = float_spin(0.0, 9999.0, decimals=1)
        self.spin_disinfection.valueChanged.connect(self._on_inspector_stat_changed)
        health_grid.addWidget(make_slider_spin_control(self.spin_disinfection, slider_min=0.0, slider_max=220.0), 4, 3)

        ins_box_layout.addLayout(health_grid)

        cond_box = QGroupBox("Conditions")
        cond_layout = QGridLayout(cond_box)
        cond_layout.setHorizontalSpacing(12)
        cond_layout.setVerticalSpacing(8)

        self.chk_broken = QCheckBox("Broken Bone")
        self.chk_broken.stateChanged.connect(self._on_inspector_flag_changed)
        cond_layout.addWidget(self.chk_broken, 0, 0)

        self.chk_dislocated = QCheckBox("Dislocated")
        self.chk_dislocated.stateChanged.connect(self._on_inspector_flag_changed)
        cond_layout.addWidget(self.chk_dislocated, 0, 1)

        self.chk_dismembered = QCheckBox("Dismembered")
        self.chk_dismembered.stateChanged.connect(self._on_inspector_flag_changed)
        cond_layout.addWidget(self.chk_dismembered, 1, 0)

        self.chk_has_shrapnel = QCheckBox("Has Shrapnel")
        self.chk_has_shrapnel.stateChanged.connect(self._on_inspector_flag_changed)
        cond_layout.addWidget(self.chk_has_shrapnel, 1, 1)

        self.chk_infected = QCheckBox("Infected")
        self.chk_infected.stateChanged.connect(self._on_inspector_flag_changed)
        cond_layout.addWidget(self.chk_infected, 2, 0)

        self.chk_blocked_bleed = QCheckBox("Blocked Bleeding (Tourniquet)")
        self.chk_blocked_bleed.stateChanged.connect(self._on_inspector_flag_changed)
        cond_layout.addWidget(self.chk_blocked_bleed, 2, 1)

        self.chk_bandaged = QCheckBox("Bandaged")
        self.chk_bandaged.setToolTip("Wrap limb bleeding in a bandage (shows bandaged bleed droplet on Wound View)")
        self.chk_bandaged.stateChanged.connect(self._on_inspector_flag_changed)
        cond_layout.addWidget(self.chk_bandaged, 3, 0, 1, 2)

        splint_row = QHBoxLayout()
        splint_row.setSpacing(8)
        splint_row.addWidget(QLabel("Splint:"))
        self.combo_splint = NoWheelComboBox()
        self.combo_splint.addItem("None", "")
        self.combo_splint.addItem("splint (Regular Splint)", "splint")
        self.combo_splint.addItem("carcasssplint (Carcass Splint)", "carcasssplint")
        self.combo_splint.currentIndexChanged.connect(self._on_splint_changed)
        splint_row.addWidget(self.combo_splint, 1)

        splint_row.addWidget(QLabel("Condition (%):"))
        self.spin_splint_cond = float_spin(1.0, 100.0, decimals=1)
        self.spin_splint_cond.setValue(100.0)
        self.spin_splint_cond.valueChanged.connect(self._on_splint_changed)
        splint_row.addWidget(make_slider_spin_control(self.spin_splint_cond), 1)
        cond_layout.addLayout(splint_row, 4, 0, 1, 2)

        chill_row = QHBoxLayout()
        chill_row.setSpacing(8)
        self.chk_chilled = QCheckBox("Chilled (Icepack)")
        self.chk_chilled.setToolTip("Attach/remove ChilledLimb component (shows chilled icon on Wound View)")
        self.chk_chilled.stateChanged.connect(self._on_chilled_changed)
        chill_row.addWidget(self.chk_chilled)

        chill_row.addWidget(QLabel("Time Left (s):"))
        self.spin_chill_time = float_spin(0.0, 9999.0, decimals=1)
        self.spin_chill_time.valueChanged.connect(self._on_chilled_changed)
        chill_row.addWidget(self.spin_chill_time, 1)

        chill_row.addWidget(QLabel("Max Time (s):"))
        self.spin_chill_max = float_spin(1.0, 9999.0, decimals=1)
        self.spin_chill_max.setValue(60.0)
        self.spin_chill_max.valueChanged.connect(self._on_chilled_changed)
        chill_row.addWidget(self.spin_chill_max, 1)
        cond_layout.addLayout(chill_row, 5, 0, 1, 2)

        ins_box_layout.addWidget(cond_box)

        self.pros_box = QGroupBox("Prosthetic Setup")
        pros_layout = QVBoxLayout(self.pros_box)
        pros_layout.setSpacing(8)

        p_row1 = QHBoxLayout()
        p_row1.addWidget(QLabel("Preset:"))
        self.combo_prosthetic = NoWheelComboBox()
        self.combo_prosthetic.addItems([
            "None / Natural Limb",
            "steelprosthesis (Steel Prosthesis)",
            "peglimb (Peg Limb)",
            "peo (PEO Cybernetic)",
            "Custom ID...",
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

        self.btn_apply_pros_stump = QPushButton("Apply Here && Below")
        self.btn_apply_pros_stump.setToolTip(
            "Only attaches or removes on the selected segment and segments below it (e.g. Forearm + Hand, leaving Upper Arm as flesh)"
        )
        self.btn_apply_pros_stump.clicked.connect(self._on_apply_prosthetic_stump)
        p_row2.addWidget(self.btn_apply_pros_stump)

        self.btn_apply_pros_chain = QPushButton("Apply to Whole Arm / Leg")
        self.btn_apply_pros_chain.setToolTip("Apply or clear this prosthetic across the entire arm or leg (matches vanilla AttachProsthetic)")
        self.btn_apply_pros_chain.clicked.connect(self._on_apply_prosthetic_chain)
        p_row2.addWidget(self.btn_apply_pros_chain)
        pros_layout.addLayout(p_row2)

        self.chk_pros_stump_only = QCheckBox("Only edit selected segment && below (keep upper arm/thigh)")
        self.chk_pros_stump_only.setToolTip(
            "Off (Vanilla): preset/ID edits replace the full arm or leg.\n"
            "On (Modded / Partial): only edits the selected limb and segments below it."
        )
        pros_layout.addWidget(self.chk_pros_stump_only)

        ins_box_layout.addWidget(self.pros_box)

        custom_box = QGroupBox("Custom Limb Fields")
        custom_layout = QVBoxLayout(custom_box)
        custom_layout.setSpacing(8)

        self.table_custom = NoOverscrollTableWidget(contain_when_empty=True)
        self.table_custom.setMinimumHeight(200)
        self.table_custom.setColumnCount(2)
        self.table_custom.setHorizontalHeaderLabels(["Field Name", "Value"])
        enable_responsive_columns(self.table_custom, (175, 240), flex_cols=(1,))
        self.table_custom.cellChanged.connect(self._on_custom_cell_changed)
        enable_smooth_scrolling(self.table_custom, contain_overscroll=True)
        custom_layout.addWidget(self.table_custom)

        custom_btn_row = QHBoxLayout()
        self.btn_add_custom_field = QPushButton("Add Field")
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

        splitter.setSizes([380, 780])
        layout.addWidget(splitter)

    # Limb.cs uses %/s rates (0.043 bone, 0.07 disloc), NOT raw seconds; splint speeds them 2.5x / 2.0x
    BONE_HEAL_SPEED = 0.043
    DISLOC_HEAL_SPEED = 0.07

    @staticmethod
    def _get_healing_rate(data: dict | None) -> float:
        if not data:
            return 1.0
        for entry in data.get("runSettings") or []:
            if isinstance(entry, dict) and entry.get("Item1") == "healingrate":
                return safe_float(entry.get("Item2"), 1.0, 0.01)
        return 1.0

    @classmethod
    def _format_injury_time(
        cls,
        timer_val: float,
        base_speed: float,
        splint_mult: float,
        has_splint: bool = False,
        has_pros: bool = False,
        heal_rate: float = 1.0,
    ) -> str:
        if timer_val <= 0.0:
            return "0m 00s"
        if has_pros:
            # Limb.cs zeros passive heal rate on prosthetics (WoundView just shows raw %)
            return "Prosthetic (no auto-heal)"
        speed = base_speed * (splint_mult if has_splint else 1.0) * max(0.01, heal_rate)
        total_secs = int(timer_val / speed)
        mins, secs = divmod(total_secs, 60)
        suffix = " (splinted)" if has_splint else ""
        return f"{mins}m {secs:02d}s{suffix}"

    def _update_timer_readouts(self):
        limbs = (self.data or {}).get("limbs") or []
        row = self.table.currentRow()
        has_pros = False
        has_splint = False
        if self.data and 0 <= row < len(limbs):
            limb = limbs[row]
            has_pros = safe_bool((limb.get("prostheticInfo") or {}).get("hasProsthetic"))
            has_splint = bool(get_limb_splint(self.data, row)[0])
        heal_rate = self._get_healing_rate(self.data)
        self.lbl_bone_time.setText(
            self._format_injury_time(self.spin_bone_timer.value(), self.BONE_HEAL_SPEED, 2.5, has_splint, has_pros, heal_rate)
        )
        self.lbl_disloc_time.setText(
            self._format_injury_time(self.spin_disloc_timer.value(), self.DISLOC_HEAL_SPEED, 2.0, has_splint, has_pros, heal_rate)
        )

    def _sync_prosthetic_field_labels(self, limb: dict | None):
        has_pros = safe_bool(((limb or {}).get("prostheticInfo") or {}).get("hasProsthetic"))
        if has_pros:
            self.lbl_skin.setText("Skin (Prosthetic --):")
            self.lbl_muscle.setText("Integrity (Muscle):")
            self.chk_broken.setText("Material Loss (Broken)")
            self.chk_dislocated.setText("Bent Limb (Dislocated)")
            self.spin_skin.setToolTip(
                "Prosthetics ignore skinHealth (Limb.cs resets it to 100 and converts excess skin damage to muscleHealth * 0.05)."
            )
        else:
            self.lbl_skin.setText("Skin Health:")
            self.lbl_muscle.setText("Muscle Health:")
            self.chk_broken.setText("Broken Bone")
            self.chk_dislocated.setText("Dislocated")
            self.spin_skin.setToolTip("")

    def _make_timer_pair(self, title: str, spin) -> tuple[QWidget, QWidget, QLabel]:
        ctrl = make_slider_spin_control(spin, slider_min=0.0, slider_max=100.0)
        lbl_wrap, ctrl_wrap, sub_lbl = make_sublabel_pair(title, ctrl, "0m 00s")
        spin.valueChanged.connect(lambda _val: self._update_timer_readouts())
        return lbl_wrap, ctrl_wrap, sub_lbl

    def set_show_all_fields(self, enabled: bool):
        enabled = bool(enabled)
        if self._show_all_fields == enabled:
            return
        self._show_all_fields = enabled
        if self.data:
            self._on_selection_changed()

    def _on_paperdoll_limb_clicked(self, idx: int):
        if 0 <= idx < self.table.rowCount():
            self.table.selectRow(idx)

    def _sync_paperdoll(self):
        if not self.data:
            return
        species = safe_int(self.data.get("character"), 0, 0, 2)
        self.paperdoll.set_data(
            self.data.get("limbs") or [],
            species=species,
            selected_limb=max(0, self.table.currentRow()),
            limb_components=self.data.get("limbComponents") or [],
        )

    def load_data(self, data: dict):
        self.data = data
        self.populate_table()
        if self.data and self.data.get("limbs"):
            self.table.selectRow(0)

    def _limb_status_summary(self, limb: dict) -> str:
        tags = []
        pros_info = limb.get("prostheticInfo") or {}
        if safe_bool(pros_info.get("hasProsthetic")):
            tags.append(str(pros_info.get("itemId") or "prosthetic"))
        if safe_bool(limb.get("dismembered")):
            tags.append("Dismembered")
        if safe_bool(limb.get("broken")):
            tags.append("Broken")
        if safe_bool(limb.get("dislocated")):
            tags.append("Disloc")
        if safe_float(limb.get("bleedAmount"), 0.0) > 0.0:
            tags.append("Bleed")
        if safe_bool(limb.get("infected")):
            tags.append("Infected")
        if safe_int(limb.get("shrapnel"), 0) > 0:
            tags.append("Shrapnel")
        limbs = (self.data or {}).get("limbs") or []
        try:
            limb_idx = limbs.index(limb)
        except ValueError:
            limb_idx = -1
        if limb_idx >= 0 and self.data:
            splint_id, _ = get_limb_splint(self.data, limb_idx)
            if splint_id:
                tags.append(f"Splint ({splint_id})")
            if get_limb_chilled(self.data, limb_idx)[0]:
                tags.append("Chilled")
        return ", ".join(tags) if tags else "OK"

    def populate_table(self):
        if not self.data:
            return

        self._is_updating = True
        limbs = self.data.get("limbs") or []
        self.table.setRowCount(len(limbs))

        for row, limb in enumerate(limbs):
            name = LIMB_NAMES[row] if row < len(LIMB_NAMES) else f"Limb {row}"
            is_dism = safe_bool(limb.get("dismembered"))
            is_brk = safe_bool(limb.get("broken"))
            is_disl = safe_bool(limb.get("dislocated"))
            skin_hp = safe_float(limb.get("skinHealth"), 100.0, 0.0, 100.0)
            muscle_hp = safe_float(limb.get("muscleHealth"), 100.0, 0.0, 100.0)

            name_item = QTableWidgetItem(name)
            if is_dism:
                name_item.setForeground(QBrush(QColor("#f87171")))
            elif is_brk or is_disl:
                name_item.setForeground(QBrush(QColor("#fb923c")))
            elif skin_hp < 100.0 or muscle_hp < 100.0:
                name_item.setForeground(QBrush(QColor("#facc15")))
            else:
                name_item.setForeground(QBrush(QColor("#34d399")))
            self.table.setItem(row, 0, name_item)

            self.table.setItem(row, 1, QTableWidgetItem(f"{skin_hp:.0f}%"))
            self.table.setItem(row, 2, QTableWidgetItem(f"{muscle_hp:.0f}%"))

            status_str = self._limb_status_summary(limb)
            st_item = QTableWidgetItem(status_str)
            if is_dism:
                st_item.setForeground(QBrush(QColor("#f87171")))
            elif safe_bool((limb.get("prostheticInfo") or {}).get("hasProsthetic")):
                st_item.setForeground(QBrush(QColor("#38bdf8")))
            elif status_str != "OK":
                st_item.setForeground(QBrush(QColor("#fb923c")))
            else:
                st_item.setForeground(QBrush(QColor("#34d399")))
            self.table.setItem(row, 3, st_item)

        self._is_updating = False
        self._on_selection_changed()
        self._sync_paperdoll()

    def _on_selection_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        self.paperdoll.set_selected_limb(row)
        limbs = self.data.get("limbs") or []
        if not (0 <= row < len(limbs)):
            self.lbl_selected_limb.setText("- Select a limb in table -")
            return

        limb = limbs[row]
        name = LIMB_NAMES[row] if row < len(LIMB_NAMES) else f"Limb {row}"
        self.lbl_selected_limb.setText(f"[{row}] {name}")

        self._is_updating = True

        self.spin_skin.setValue(safe_float(limb.get("skinHealth"), 100.0, 0.0, 100.0))
        self.spin_muscle.setValue(safe_float(limb.get("muscleHealth"), 100.0, 0.0, 100.0))
        self.spin_bleed.setValue(safe_float(limb.get("bleedAmount"), 0.0, 0.0, 100.0))
        self.spin_pain.setValue(safe_float(limb.get("pain"), 0.0, 0.0, 100.0))
        shrap_val = safe_int(limb.get("shrapnel"), 0, 0, 9999)
        self.spin_shrapnel.setValue(shrap_val)
        self.spin_infection.setValue(safe_float(limb.get("infectionAmount"), 0.0, 0.0, 100.0))
        self.spin_bone_timer.setValue(safe_float(limb.get("boneHealTimer"), 0.0, -9999.0, 100.0))
        self.spin_disloc_timer.setValue(safe_float(limb.get("dislocationTimer"), 0.0, -9999.0, 100.0))
        band_val = safe_float(limb.get("bandageSlowAmount"), 0.0, 0.0, 1000.0)
        self.spin_bandage.setValue(band_val)
        self.spin_disinfection.setValue(safe_float(limb.get("disinfectionTime"), 0.0, 0.0, 9999.0))

        can_amputate_or_pros = row > 2
        self.chk_broken.setChecked(safe_bool(limb.get("broken")))
        self.chk_dislocated.setChecked(safe_bool(limb.get("dislocated")))
        self.chk_dismembered.setEnabled(can_amputate_or_pros)
        self.chk_dismembered.setChecked(safe_bool(limb.get("dismembered")) if can_amputate_or_pros else False)
        self.chk_has_shrapnel.setChecked(shrap_val > 0)
        self.chk_infected.setChecked(safe_bool(limb.get("infected")))
        self.chk_blocked_bleed.setChecked(safe_bool(limb.get("blockedBleeding")))
        self.chk_bandaged.setChecked(band_val > 0.0)
        self.pros_box.setVisible(can_amputate_or_pros)

        can_splint = row > 1
        splint_id, splint_cond = get_limb_splint(self.data, row)
        self.combo_splint.setEnabled(can_splint)
        splint_idx = max(0, self.combo_splint.findData(splint_id)) if can_splint else 0
        self.combo_splint.setCurrentIndex(splint_idx)
        self.spin_splint_cond.setEnabled(can_splint and bool(splint_id))
        self.spin_splint_cond.setValue(round(splint_cond * 100.0, 1))

        is_chilled, chill_t, chill_max = get_limb_chilled(self.data, row)
        self.chk_chilled.setChecked(is_chilled)
        self.spin_chill_time.setEnabled(is_chilled)
        self.spin_chill_max.setEnabled(is_chilled)
        self.spin_chill_time.setValue(chill_t)
        self.spin_chill_max.setValue(chill_max)

        pros_info = limb.get("prostheticInfo") or {}
        has_pros = safe_bool(pros_info.get("hasProsthetic"))
        pros_id = str(pros_info.get("itemId") or "") if has_pros else ""

        self.txt_pros_id.setText(pros_id)
        if pros_id == "steelprosthesis":
            self.combo_prosthetic.setCurrentIndex(1)
        elif pros_id == "peglimb":
            self.combo_prosthetic.setCurrentIndex(2)
        elif pros_id == "peo":
            self.combo_prosthetic.setCurrentIndex(3)
        elif has_pros:
            self.combo_prosthetic.setCurrentIndex(4)
        else:
            self.combo_prosthetic.setCurrentIndex(0)

        if self._show_all_fields:
            custom_keys = [k for k, v in limb.items() if not isinstance(v, (dict, list))]
        else:
            custom_keys = [k for k in limb.keys() if k not in INSPECTOR_LIMB_KEYS]
        self.table_custom.setRowCount(len(custom_keys))
        for c_idx, k in enumerate(sorted(custom_keys)):
            val = limb[k]
            k_item = QTableWidgetItem(k)
            k_item.setFlags(k_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table_custom.setItem(c_idx, 0, k_item)
            self.table_custom.setItem(c_idx, 1, QTableWidgetItem(str(val)))

        self._is_updating = False
        self._sync_prosthetic_field_labels(limb)
        self._update_timer_readouts()
        sync_slider_groups(self)

    def _on_inspector_stat_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        limbs = self.data.get("limbs") or []
        if not (0 <= row < len(limbs)):
            return

        limb = limbs[row]
        limb["skinHealth"] = self.spin_skin.value()
        limb["muscleHealth"] = self.spin_muscle.value()
        limb["bleedAmount"] = self.spin_bleed.value()
        limb["pain"] = self.spin_pain.value()
        shrap_val = self.spin_shrapnel.value()
        limb["shrapnel"] = shrap_val
        limb["infectionAmount"] = self.spin_infection.value()
        limb["boneHealTimer"] = self.spin_bone_timer.value()
        limb["dislocationTimer"] = self.spin_disloc_timer.value()
        band_val = self.spin_bandage.value()
        limb["bandageSlowAmount"] = band_val
        limb["disinfectionTime"] = self.spin_disinfection.value()

        self._is_updating = True
        self.chk_has_shrapnel.setChecked(shrap_val > 0)
        self.chk_bandaged.setChecked(band_val > 0.0)
        self._is_updating = False

        self._update_table_row(row)

    def _on_inspector_flag_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        limbs = self.data.get("limbs") or []
        if not (0 <= row < len(limbs)):
            return

        limb = limbs[row]
        broken = self.chk_broken.isChecked()
        dislocated = self.chk_dislocated.isChecked()
        was_broken = safe_bool(limb.get("broken"))
        was_disloc = safe_bool(limb.get("dislocated"))
        limb["broken"] = broken
        limb["dislocated"] = dislocated
        limb["infected"] = self.chk_infected.isChecked()

        if broken != was_broken:
            new_bt = 100.0 if (broken and safe_float(limb.get("boneHealTimer"), 0.0) <= 0.0) else (0.0 if not broken else safe_float(limb.get("boneHealTimer"), 100.0))
            limb["boneHealTimer"] = new_bt
            self._is_updating = True
            self.spin_bone_timer.setValue(new_bt)
            self._is_updating = False
        if dislocated != was_disloc:
            new_dt = 100.0 if (dislocated and safe_float(limb.get("dislocationTimer"), 0.0) <= 0.0) else (0.0 if not dislocated else safe_float(limb.get("dislocationTimer"), 100.0))
            limb["dislocationTimer"] = new_dt
            self._is_updating = True
            self.spin_disloc_timer.setValue(new_dt)
            self._is_updating = False
        blocked = self.chk_blocked_bleed.isChecked()
        limb["blockedBleeding"] = blocked
        if not blocked:
            clear_limb_tourniquets(self.data.get("limbComponents"), [row])

        has_shrap = self.chk_has_shrapnel.isChecked()
        cur_shrap = safe_int(limb.get("shrapnel"), 0, 0, 9999)
        if has_shrap and cur_shrap <= 0:
            limb["shrapnel"] = 1
            self._is_updating = True
            self.spin_shrapnel.setValue(1)
            self._is_updating = False
        elif not has_shrap and cur_shrap > 0:
            limb["shrapnel"] = 0
            self._is_updating = True
            self.spin_shrapnel.setValue(0)
            self._is_updating = False

        is_bandaged = self.chk_bandaged.isChecked()
        cur_band = safe_float(limb.get("bandageSlowAmount"), 0.0, 0.0, 1000.0)
        if is_bandaged and cur_band <= 0.0:
            limb["bandageSlowAmount"] = 1.0
            self._is_updating = True
            self.spin_bandage.setValue(1.0)
            self._is_updating = False
        elif not is_bandaged and cur_band > 0.0:
            limb["bandageSlowAmount"] = 0.0
            self._is_updating = True
            self.spin_bandage.setValue(0.0)
            self._is_updating = False

        dism = self.chk_dismembered.isChecked() if row > 2 else False
        dism_changed = dism != safe_bool(limb.get("dismembered")) or (row <= 2 and safe_bool(limb.get("dismembered")))
        affected = set_limb_dismembered(limbs, row, dism) or [row] if dism_changed else [row]
        for i in affected:
            self._update_table_row(i)
        if dism_changed:
            # restoring or amputating mutates parent/child skin, muscle & prosthetic fields; re-sync widgets + sliders
            self._on_selection_changed()

    def _sync_limb_health_widgets(self, limb: dict, row: int):
        self._is_updating = True
        self.spin_skin.setValue(safe_float(limb.get("skinHealth"), 100.0, 0.0, 100.0))
        self.spin_muscle.setValue(safe_float(limb.get("muscleHealth"), 100.0, 0.0, 100.0))
        self.spin_bleed.setValue(safe_float(limb.get("bleedAmount"), 0.0, 0.0, 100.0))
        self.chk_dismembered.setChecked(safe_bool(limb.get("dismembered")) if row > 2 else False)
        self._is_updating = False
        self._sync_prosthetic_field_labels(limb)
        self._update_timer_readouts()
        sync_slider_groups(self)

    def _on_splint_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        limbs = self.data.get("limbs") or []
        if row <= 1 or not (0 <= row < len(limbs)):
            return
        splint_id = self.combo_splint.currentData() or ""
        cond = self.spin_splint_cond.value() / 100.0
        set_limb_splint(self.data, row, splint_id, condition=cond)
        self.spin_splint_cond.setEnabled(bool(splint_id))
        self._update_timer_readouts()
        self._update_table_row(row)

    def _on_chilled_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        limbs = self.data.get("limbs") or []
        if not (0 <= row < len(limbs)):
            return
        chilled = self.chk_chilled.isChecked()
        t_left = self.spin_chill_time.value()
        max_t = self.spin_chill_max.value()
        if chilled and t_left <= 0.0:
            t_left = 60.0
            max_t = max(max_t, 60.0)
            self._is_updating = True
            self.spin_chill_time.setValue(t_left)
            self.spin_chill_max.setValue(max_t)
            self._is_updating = False
        set_limb_chilled(self.data, row, chilled, time_left=t_left, max_time=max_t)
        self.spin_chill_time.setEnabled(chilled)
        self.spin_chill_max.setEnabled(chilled)
        self._update_table_row(row)

    def _on_prosthetic_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        limbs = self.data.get("limbs") or []
        if row <= 2 or not (0 <= row < len(limbs)):
            return

        self._is_updating = True
        idx = self.combo_prosthetic.currentIndex()
        preset_map = {0: "", 1: "steelprosthesis", 2: "peglimb", 3: "peo"}
        pros_fn = apply_prosthetic_to_stump if self.chk_pros_stump_only.isChecked() else apply_prosthetic_to_limb
        affected = []
        if idx in preset_map:
            pid = preset_map[idx]
            affected = pros_fn(limbs, row, pid)
            self.txt_pros_id.setText(pid)
        elif idx == 4:
            custom_id = self.txt_pros_id.text().strip()
            if custom_id:
                affected = pros_fn(limbs, row, custom_id)
        self._is_updating = False

        for i in affected:
            self._update_table_row(i)
        self._sync_limb_health_widgets(limbs[row], row)

    def _on_custom_pros_id_changed(self):
        if self._is_updating or not self.data:
            return
        row = self.table.currentRow()
        limbs = self.data.get("limbs") or []
        if row <= 2 or not (0 <= row < len(limbs)):
            return

        pros_id = self.txt_pros_id.text().strip()
        pros_fn = apply_prosthetic_to_stump if self.chk_pros_stump_only.isChecked() else apply_prosthetic_to_limb
        affected = pros_fn(limbs, row, pros_id)

        self._is_updating = True
        if not pros_id:
            self.combo_prosthetic.setCurrentIndex(0)
        elif pros_id == "steelprosthesis":
            self.combo_prosthetic.setCurrentIndex(1)
        elif pros_id == "peglimb":
            self.combo_prosthetic.setCurrentIndex(2)
        elif pros_id == "peo":
            self.combo_prosthetic.setCurrentIndex(3)
        else:
            self.combo_prosthetic.setCurrentIndex(4)
        self._is_updating = False

        for i in affected:
            self._update_table_row(i)
        self._sync_limb_health_widgets(limbs[row], row)

    def _on_apply_prosthetic_stump(self):
        if not self.data:
            return
        row = self.table.currentRow()
        limbs = self.data.get("limbs") or []
        if row <= 2 or not (0 <= row < len(limbs)):
            return
        pros_id = self.txt_pros_id.text().strip()
        for idx in apply_prosthetic_to_stump(limbs, row, pros_id):
            self._update_table_row(idx)
        self._on_selection_changed()

    def _on_apply_prosthetic_chain(self):
        if not self.data:
            return
        row = self.table.currentRow()
        limbs = self.data.get("limbs") or []
        if row <= 2 or not (0 <= row < len(limbs)):
            return
        pros_id = self.txt_pros_id.text().strip()
        for idx in apply_prosthetic_to_limb(limbs, row, pros_id):
            self._update_table_row(idx)
        self._on_selection_changed()

    def _update_table_row(self, row: int):
        self._is_updating = True
        limb = self.data.get("limbs", [])[row]
        skin_hp = safe_float(limb.get("skinHealth"), 100.0, 0.0, 100.0)
        muscle_hp = safe_float(limb.get("muscleHealth"), 100.0, 0.0, 100.0)
        self.table.setItem(row, 1, QTableWidgetItem(f"{skin_hp:.0f}%"))
        self.table.setItem(row, 2, QTableWidgetItem(f"{muscle_hp:.0f}%"))

        status_str = self._limb_status_summary(limb)
        st_item = QTableWidgetItem(status_str)
        if safe_bool(limb.get("dismembered")):
            st_item.setForeground(QBrush(QColor("#f87171")))
        elif safe_bool((limb.get("prostheticInfo") or {}).get("hasProsthetic")):
            st_item.setForeground(QBrush(QColor("#38bdf8")))
        elif status_str != "OK":
            st_item.setForeground(QBrush(QColor("#fb923c")))
        else:
            st_item.setForeground(QBrush(QColor("#34d399")))
        self.table.setItem(row, 3, st_item)
        self._is_updating = False
        self.paperdoll.limb_components = self.data.get("limbComponents") or []
        self.paperdoll.repaint()

    def _on_custom_cell_changed(self, row, col):
        if self._is_updating or not self.data or col != 1:
            return
        limb_idx = self.table.currentRow()
        limbs = self.data.get("limbs") or []
        if not (0 <= limb_idx < len(limbs)):
            return

        key_item = self.table_custom.item(row, 0)
        val_item = self.table_custom.item(row, 1)
        if not key_item or not val_item:
            return

        key = key_item.text().strip()
        limb = limbs[limb_idx]
        new_val = parse_dynamic_value(val_item.text(), limb.get(key))
        limb[key] = new_val
        if str(new_val) != val_item.text().strip():
            self._is_updating = True
            val_item.setText(str(new_val))
            self._is_updating = False
        if self._show_all_fields and key in INSPECTOR_LIMB_KEYS:
            self._update_table_row(limb_idx)
            self._on_selection_changed()

    def _on_add_custom_field(self):
        row = self.table.currentRow()
        limbs = self.data.get("limbs") or []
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
        limb[key] = parse_dynamic_value(val, limb.get(key))
        self._on_selection_changed()

    def _on_del_custom_field(self):
        limb_idx = self.table.currentRow()
        limbs = self.data.get("limbs") or []
        if not (0 <= limb_idx < len(limbs)):
            return

        comp_row = self.table_custom.currentRow()
        if comp_row < 0:
            return

        key_item = self.table_custom.item(comp_row, 0)
        if key_item:
            key = key_item.text().strip()
            limbs[limb_idx].pop(key, None)
            self._on_selection_changed()

    def _on_heal_selected_limb(self):
        if not self.data:
            return
        row = self.table.currentRow()
        limbs = self.data.get("limbs") or []
        if not (0 <= row < len(limbs)):
            return

        limb = limbs[row]
        limb.update({
            "skinHealth": 100.0,
            "muscleHealth": 100.0,
            "dislocated": False,
            "broken": False,
            "infected": False,
            "infectionAmount": 0.0,
            "pain": 0.0,
            "bleedAmount": 0.0,
            "blockedBleeding": False,
            "bandageSlowAmount": 0.0,
            "disinfectionTime": 0.0,
            "shrapnel": 0,
            "dismembered": False,
        })
        for t_key in ("boneHealTimer", "dislocationTimer"):
            if t_key in limb:
                limb[t_key] = 0.0
        clear_limb_tourniquets(self.data.get("limbComponents"), [row])
        clear_limb_splints(self.data.get("limbComponents"), [row])
        set_limb_chilled(self.data, row, False)
        self._update_table_row(row)
        self._on_selection_changed()

    def _on_cell_changed(self, row, col):
        if self._is_updating or not self.data:
            return

        limbs = self.data.get("limbs") or []
        if row >= len(limbs):
            return

        limb = limbs[row]
        item = self.table.item(row, col)
        if not item:
            return
        text = item.text().strip()

        if col == 1:
            limb["skinHealth"] = safe_float(text, limb.get("skinHealth", 100.0), 0.0, 100.0)
        elif col == 2:
            limb["muscleHealth"] = safe_float(text, limb.get("muscleHealth", 100.0), 0.0, 100.0)
        elif col == 3:
            limb["broken"] = safe_bool(text, False)
        elif col == 4:
            limb["dislocated"] = safe_bool(text, False)
        elif col == 5:
            limb["bleedAmount"] = safe_float(text, limb.get("bleedAmount", 0.0), 0.0, 100.0)
        elif col == 6:
            limb["pain"] = safe_float(text, limb.get("pain", 0.0), 0.0, 100.0)
        elif col == 7:
            limb["dismembered"] = safe_bool(text, False)
        elif col == 8:
            set_limb_prosthetic(limb, text if text.lower() != "none" else "")
        elif col == 9:
            limb["shrapnel"] = safe_int(text, limb.get("shrapnel", 0), 0, 9999)

    def _on_fix_all(self):
        if not self.data:
            return
        if self.isVisible():
            if not confirm_dialog(
                self,
                "Heal All Limbs",
                "Restore full skin/muscle health and clear fractures, dislocations, bleeding, and amputations on all 15 limbs?",
            ):
                return
        heal_limbs(self.data)
        self.populate_table()

    def _on_attach_all_prosthetics(self):
        if not self.data:
            return
        pros_id = self.combo_quick_pros.currentText().strip() or "steelprosthesis"
        limbs = self.data.get("limbs") or []
        # attach directly to dismembered segments only instead of wiping healthy upper limbs
        for idx, limb in enumerate(limbs):
            if idx > 2 and safe_bool(limb.get("dismembered")):
                set_limb_prosthetic(limb, pros_id)
        self.populate_table()

    def _on_remove_all_prosthetics(self):
        if not self.data:
            return
        if self.isVisible():
            if not confirm_dialog(self, "Remove All Prosthetics", "Remove attached prosthetics from every limb?"):
                return
        for limb in self.data.get("limbs") or []:
            set_limb_prosthetic(limb, "")
        self.populate_table()
