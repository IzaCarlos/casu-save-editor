from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QGroupBox,
    QLabel,
    QCheckBox,
    QPushButton,
    QScrollArea,
    QMessageBox,
)
from core.constants import safe_int, safe_float, safe_bool
from core.modifier import unmark_cheated, full_heal_everything, clear_toxins_and_rads, reset_last_stand
from core.item_meta import (
    PAINKILLERS_COMP_KEY,
    ANTIDEPRESSANTS_COMP_KEY,
    SLEEPING_PILLS_COMP_KEY,
    MINDWIPE_COMP_KEY,
)
from gui.widgets import (
    int_spin,
    float_spin,
    make_slider_spin_control,
    make_sublabel_pair,
    sync_slider_groups,
    NoWheelComboBox,
    enable_smooth_scrolling,
)


def _setup_two_col_grid(grid: QGridLayout) -> None:
    grid.setHorizontalSpacing(14)
    grid.setVerticalSpacing(8)
    grid.setColumnStretch(1, 1)
    grid.setColumnStretch(3, 1)


class OverviewTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = None
        self._dirty = False
        self._init_ui()
        self._connect_dirty_signals()

    def _mark_dirty(self):
        self._dirty = True

    def _connect_dirty_signals(self):
        from PyQt6.QtWidgets import QAbstractSpinBox, QComboBox
        for w in self.findChildren(QAbstractSpinBox):
            w.valueChanged.connect(self._mark_dirty)
        for w in self.findChildren(QCheckBox):
            w.stateChanged.connect(self._mark_dirty)
        for w in self.findChildren(QComboBox):
            w.currentIndexChanged.connect(self._mark_dirty)

    def _init_ui(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        enable_smooth_scrolling(scroll)
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        actions_box = QGroupBox("Quick Actions")
        actions_layout = QHBoxLayout(actions_box)
        actions_layout.setSpacing(8)

        self.btn_full_heal = QPushButton("Full Heal (Vitals, Claws && Limbs)")
        self.btn_full_heal.setToolTip("Restores vitals, claws, Last Stand state, opiates/meds, mindwipe, and all 15 limbs (preserves weightOffset).")
        self.btn_full_heal.setStyleSheet(
            "QPushButton { background-color: #0d9488; border-color: #14b8a6; color: #ffffff; font-weight: 600; }"
            "QPushButton:hover { background-color: #14b8a6; }"
        )
        self.btn_full_heal.clicked.connect(self._on_full_heal)
        actions_layout.addWidget(self.btn_full_heal)

        self.btn_clear_toxins = QPushButton("Clear Toxins, Rads && Meds")
        self.btn_clear_toxins.setToolTip("Clears venom, radiation, sickness, sepsis, internal bleeding, caffeine, brain grow, opiates, antidepressants, and sleeping pills.")
        self.btn_clear_toxins.setStyleSheet(
            "QPushButton { background-color: #4f46e5; border-color: #6366f1; color: #ffffff; font-weight: 600; }"
            "QPushButton:hover { background-color: #6366f1; }"
        )
        self.btn_clear_toxins.clicked.connect(self._on_clear_toxins)
        actions_layout.addWidget(self.btn_clear_toxins)

        self.btn_reset_last_stand = QPushButton("Reset Last Stand && Slowdown")
        self.btn_reset_last_stand.setToolTip("Resets Last Stand roll flags/timer, bad sleep, and temporary slowdown.")
        self.btn_reset_last_stand.clicked.connect(self._on_reset_last_stand)
        actions_layout.addWidget(self.btn_reset_last_stand)

        self.btn_uncheat = QPushButton("Unmark Cheated (Enable Achievements)")
        self.btn_uncheat.setStyleSheet(
            "QPushButton { background-color: #059669; border-color: #10b981; color: #ffffff; font-weight: 600; }"
            "QPushButton:hover { background-color: #10b981; }"
        )
        self.btn_uncheat.clicked.connect(self._on_uncheat)
        actions_layout.addWidget(self.btn_uncheat)

        actions_layout.addStretch()
        layout.addWidget(actions_box)

        meta_box = QGroupBox("World / Run")
        meta_grid = QGridLayout(meta_box)
        _setup_two_col_grid(meta_grid)

        self.chk_cheated = QCheckBox("Cheated Save (disables achievements)")
        meta_grid.addWidget(self.chk_cheated, 0, 0, 1, 2)

        self.chk_merc = QCheckBox("Mercenary Run (isMercRun)")
        meta_grid.addWidget(self.chk_merc, 0, 2, 1, 2)

        meta_grid.addWidget(QLabel("Biome Layer:"), 1, 0)
        self.spin_biome = int_spin(1, 999)
        meta_grid.addWidget(self.spin_biome, 1, 1)

        meta_grid.addWidget(QLabel("Endless Loops:"), 1, 2)
        self.spin_loops = int_spin(0, 9999)
        meta_grid.addWidget(self.spin_loops, 1, 3)

        meta_grid.addWidget(QLabel("Total Traveled:"), 2, 0)
        self.spin_traveled = int_spin(0, 100000000)
        meta_grid.addWidget(self.spin_traveled, 2, 1)

        meta_grid.addWidget(QLabel("Run Time (seconds):"), 2, 2)
        self.spin_runtime = float_spin(0.0, 100000000.0, decimals=1)
        meta_grid.addWidget(self.spin_runtime, 2, 3)

        meta_grid.addWidget(QLabel("Calories Consumed:"), 3, 0)
        self.spin_calories = int_spin(0, 100000000)
        meta_grid.addWidget(self.spin_calories, 3, 1)

        layout.addWidget(meta_box)

        char_box = QGroupBox("Sawian Info")
        char_grid = QGridLayout(char_box)
        _setup_two_col_grid(char_grid)

        char_grid.addWidget(QLabel("Character ID (cId):"), 0, 0)
        self.spin_cid = int_spin(0, 999999999)
        char_grid.addWidget(self.spin_cid, 0, 1)

        char_grid.addWidget(QLabel("Species (character):"), 0, 2)
        self.combo_char_type = NoWheelComboBox()
        self.combo_char_type.addItems(["0: Experiment", "1: Milky", "2: Dune"])
        self.combo_char_type.currentIndexChanged.connect(lambda _i: self._update_weight_readout())
        char_grid.addWidget(self.combo_char_type, 0, 3)

        char_grid.addWidget(QLabel("Age:"), 1, 0)
        self.spin_cage = int_spin(0, 999)
        char_grid.addWidget(self.spin_cage, 1, 1)

        char_grid.addWidget(QLabel("Height (cm):"), 1, 2)
        self.spin_cheight = int_spin(1, 999)
        char_grid.addWidget(self.spin_cheight, 1, 3)

        char_grid.addWidget(QLabel("Firmware Ver (cVer):"), 2, 0)
        self.spin_cver = int_spin(0, 999)
        self.spin_cver.setToolTip("Displayed in-game as UNI-HEALTH v2.0{cVer}")
        char_grid.addWidget(self.spin_cver, 2, 1)

        layout.addWidget(char_box)

        vitals_box = QGroupBox("Vitals")
        vitals_grid = QGridLayout(vitals_box)
        _setup_two_col_grid(vitals_grid)

        self.spin_blood_vol = self._add_stat(vitals_grid, "Blood Volume:", 0, 0, 0.0, 200.0)
        self.spin_blood_oxy = self._add_stat(vitals_grid, "Blood Oxygen:", 0, 2, 0.0, 100.0)
        self.spin_heart_rate = self._add_stat(vitals_grid, "Heart Rate:", 1, 0, 0.0, 300.0)
        self.spin_resp_rate = self._add_stat(vitals_grid, "Respiratory Rate:", 1, 2, 0.0, 200.0)
        self.spin_blood_press = self._add_stat(vitals_grid, "Blood Pressure:", 2, 0, 0.0, 300.0)
        self.spin_vessel_size = self._add_stat(vitals_grid, "Blood Vessel Size:", 2, 2, 0.0, 5.0)
        self.spin_consciousness = self._add_stat(vitals_grid, "Consciousness:", 3, 0, 0.0, 100.0)
        self.spin_brain_health = self._add_stat(vitals_grid, "Brain Health:", 3, 2, 0.0, 100.0)
        self.spin_hunger = self._add_stat(vitals_grid, "Hunger:", 4, 0, -50.0, 200.0)
        self.spin_thirst = self._add_stat(vitals_grid, "Thirst:", 4, 2, -50.0, 250.0)
        self.spin_stamina = self._add_stat(vitals_grid, "Stamina:", 5, 0, 0.0, 200.0)
        self.spin_energy = self._add_stat(vitals_grid, "Energy:", 5, 2, 0.0, 200.0)
        self.spin_temp = self._add_stat(vitals_grid, "Body Temp (C):", 6, 0, 0.0, 50.0)
        self.spin_happiness = self._add_stat(vitals_grid, "Happiness:", 6, 2, -160.0, 160.0)

        # WoundView.cs: weight = weightOffset * 0.34 + 50 + weightVisualOffset (0 Expie, -10 Milky, +10 Dune)
        self.spin_weight_offset = float_spin(-100.0, 100.0, decimals=1)
        weight_lbl, weight_wrap, self.lbl_weight_readout = make_sublabel_pair(
            "Weight Offset:", make_slider_spin_control(self.spin_weight_offset), self._format_weight_readout(0.0, 0)
        )
        self.spin_weight_offset.valueChanged.connect(lambda _val: self._update_weight_readout())
        vitals_grid.addWidget(weight_lbl, 7, 0)
        vitals_grid.addWidget(weight_wrap, 7, 1)

        self.spin_claw_health = float_spin(0.0, 100.0, decimals=1)
        claw_lbl, claw_wrap, _ = make_sublabel_pair("Claw Health:", make_slider_spin_control(self.spin_claw_health), "")
        vitals_grid.addWidget(claw_lbl, 7, 2)
        vitals_grid.addWidget(claw_wrap, 7, 3)
        vitals_grid.addWidget(QLabel("Claw Regrow Time:"), 8, 0)
        self.spin_claw_regrow = float_spin(0.0, 9999.0, decimals=1)
        vitals_grid.addWidget(make_slider_spin_control(self.spin_claw_regrow, slider_min=0.0, slider_max=1000.0), 8, 1)

        layout.addWidget(vitals_box)

        cond_box = QGroupBox("Body Conditions and Trauma")
        cond_grid = QGridLayout(cond_box)
        _setup_two_col_grid(cond_grid)

        flags_row = QHBoxLayout()
        flags_row.setSpacing(14)
        self.chk_disfigured = QCheckBox("Disfigured")
        self.chk_eye_gone = QCheckBox("One Eye Gone")
        self.chk_both_eyes_gone = QCheckBox("Both Eyes Gone")
        self.chk_embolism = QCheckBox("Pulmonary Embolism")
        self.chk_fib_forced = QCheckBox("Fibrillation Forced")
        self.chk_mindwipe = QCheckBox("Mindwiped (MindwipeScript)")
        for chk in (
            self.chk_disfigured,
            self.chk_eye_gone,
            self.chk_both_eyes_gone,
            self.chk_embolism,
            self.chk_fib_forced,
            self.chk_mindwipe,
        ):
            flags_row.addWidget(chk)
        flags_row.addStretch()
        cond_grid.addLayout(flags_row, 0, 0, 1, 4)

        self.spin_shock = self._add_stat(cond_grid, "Shock:", 1, 0, 0.0, 100.0)
        self.spin_pain_shock = self._add_stat(cond_grid, "Pain Shock:", 1, 2, 0.0, 100.0)
        self.spin_trauma = self._add_stat(cond_grid, "Trauma Amount:", 2, 0, 0.0, 100.0)
        self.spin_hearing_loss = self._add_stat(cond_grid, "Hearing Loss:", 2, 2, 0.0, 100.0)
        self.spin_adrenaline = self._add_stat(cond_grid, "Adrenaline:", 3, 0, 0.0, 100.0)
        self.spin_cur_adrenaline = self._add_stat(cond_grid, "Current Adrenaline:", 3, 2, 0.0, 100.0)
        self.spin_blood_visc = self._add_stat(cond_grid, "Blood Viscosity:", 4, 0, -100.0, 100.0)
        self.spin_fib_prog = self._add_stat(cond_grid, "Fibrillation Progress:", 4, 2, 0.0, 100.0)
        self.spin_stroke = self._add_stat(cond_grid, "Stroke Amount:", 5, 0, 0.0, 100.0)
        self.spin_braingrow = self._add_stat(cond_grid, "Brain Grow Sickness:", 5, 2, 0.0, 100.0)
        self.spin_wetness = self._add_stat(cond_grid, "Wetness:", 6, 0, 0.0, 100.0)
        self.spin_snow = self._add_stat(cond_grid, "Snow Amount:", 6, 2, 0.0, 100.0)
        self.spin_dirtyness = self._add_stat(cond_grid, "Dirtiness:", 7, 0, 0.0, 100.0)

        layout.addWidget(cond_box)

        toxins_box = QGroupBox("Toxins, Radiation && Active Meds")
        toxins_grid = QGridLayout(toxins_box)
        _setup_two_col_grid(toxins_grid)

        self.spin_radiation = self._add_stat(toxins_grid, "Radiation Sickness:", 0, 0, 0.0, 100.0)
        self.spin_venom_total = self._add_stat(toxins_grid, "Venom Total:", 0, 2, 0.0, 100.0)
        self.spin_venom_curr = self._add_stat(toxins_grid, "Venom Current:", 1, 0, 0.0, 100.0)
        self.spin_sickness = self._add_stat(toxins_grid, "Sickness Amount:", 1, 2, 0.0, 100.0)
        self.spin_opiate = self._add_stat(toxins_grid, "Opiate Amount:", 2, 0, 0.0, 100.0)
        self.spin_opiate_tol = self._add_stat(toxins_grid, "Opiate Tolerance:", 2, 2, 0.0, 100.0)
        self.spin_antidep_amt = self._add_stat(toxins_grid, "Antidepressants Amount:", 3, 0, 0.0, 200.0)
        self.spin_antidep_cur = self._add_stat(toxins_grid, "Antidepressants Current:", 3, 2, 0.0, 200.0)
        self.spin_sleep_pills = self._add_stat(toxins_grid, "Sleeping Pills:", 4, 0, 0.0, 200.0)
        self.spin_caffeinated = self._add_stat(toxins_grid, "Caffeinated:", 4, 2, 0.0, 200.0)
        self.spin_internal_bleed = self._add_stat(toxins_grid, "Internal Bleeding:", 5, 0, 0.0, 100.0)
        self.spin_hemothorax = self._add_stat(toxins_grid, "Hemothorax:", 5, 2, 0.0, 100.0)
        self.spin_septic = self._add_stat(toxins_grid, "Septic Shock:", 6, 0, 0.0, 100.0)

        layout.addWidget(toxins_box)

        last_stand_box = QGroupBox("Last Stand && Movement Overrides")
        ls_grid = QGridLayout(last_stand_box)
        _setup_two_col_grid(ls_grid)

        ls_flags = QHBoxLayout()
        ls_flags.setSpacing(14)
        self.chk_tried_last_stand = QCheckBox("Tried Rolling Last Stand")
        self.chk_succ_last_stand = QCheckBox("Successfully Rolled Last Stand")
        ls_flags.addWidget(self.chk_tried_last_stand)
        ls_flags.addWidget(self.chk_succ_last_stand)
        ls_flags.addStretch()
        ls_grid.addLayout(ls_flags, 0, 0, 1, 4)

        ls_grid.addWidget(QLabel("Max Speed Override:"), 1, 0)
        self.spin_max_speed = float_spin(0.0, 500.0, decimals=2)
        ls_grid.addWidget(self.spin_max_speed, 1, 1)

        ls_grid.addWidget(QLabel("Jump Speed Override:"), 1, 2)
        self.spin_jump_speed = float_spin(0.0, 500.0, decimals=2)
        ls_grid.addWidget(self.spin_jump_speed, 1, 3)

        ls_grid.addWidget(QLabel("Move Force Override:"), 2, 0)
        self.spin_move_force = float_spin(0.0, 5000.0, decimals=2)
        ls_grid.addWidget(self.spin_move_force, 2, 1)

        ls_grid.addWidget(QLabel("Last Stand Time:"), 2, 2)
        self.spin_last_stand_time = float_spin(-10000.0, 9999.0, decimals=1)
        ls_grid.addWidget(self.spin_last_stand_time, 2, 3)

        self.spin_temp_slowdown = self._add_stat(ls_grid, "Temporary Slowdown:", 3, 0, 0.0, 100.0)
        self.spin_slowdown_amt = self._add_stat(ls_grid, "Slowdown Amount:", 3, 2, 0.0, 100.0)

        layout.addWidget(last_stand_box)

        skills_box = QGroupBox("Skills")
        skills_grid = QGridLayout(skills_box)
        skills_grid.setHorizontalSpacing(14)
        skills_grid.setVerticalSpacing(8)
        skills_grid.setColumnStretch(1, 1)
        skills_grid.setColumnStretch(3, 1)
        skills_grid.setColumnStretch(5, 1)

        skills_grid.addWidget(QLabel("STR:"), 0, 0)
        self.spin_str = int_spin(1, 999)
        skills_grid.addWidget(self.spin_str, 0, 1)

        skills_grid.addWidget(QLabel("RES:"), 0, 2)
        self.spin_res = int_spin(1, 999)
        skills_grid.addWidget(self.spin_res, 0, 3)

        skills_grid.addWidget(QLabel("INT:"), 0, 4)
        self.spin_int = int_spin(1, 999)
        skills_grid.addWidget(self.spin_int, 0, 5)

        layout.addWidget(skills_box)

        layout.addStretch()
        scroll.setWidget(container)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll)

    _SPECIES_WEIGHT_OFFSET = {0: 0.0, 1: -10.0, 2: 10.0}

    @classmethod
    def _format_weight_readout(cls, offset: float, species: int = 0) -> str:
        kg = 50.0 + cls._SPECIES_WEIGHT_OFFSET.get(species, 0.0) + offset * 0.34
        lb = kg * 2.2046
        return f"{kg:.1f} kg ({lb:.1f} lb)"

    def _update_weight_readout(self):
        self.lbl_weight_readout.setText(
            self._format_weight_readout(self.spin_weight_offset.value(), self.combo_char_type.currentIndex())
        )

    def _add_stat(self, grid: QGridLayout, label: str, row: int, col: int, min_v: float, max_v: float):
        grid.addWidget(QLabel(label), row, col)
        spin = float_spin(min_v, max_v, decimals=1)
        grid.addWidget(make_slider_spin_control(spin), row, col + 1)
        return spin

    def _snapshot_ui_values(self) -> dict:
        from PyQt6.QtWidgets import QAbstractSpinBox, QComboBox
        snap = {}
        for w in self.findChildren(QAbstractSpinBox):
            snap[id(w)] = w.value()
        for w in self.findChildren(QCheckBox):
            snap[id(w)] = w.isChecked()
        for w in self.findChildren(QComboBox):
            snap[id(w)] = w.currentIndex()
        return snap

    def load_data(self, data: dict):
        from PyQt6.QtWidgets import QAbstractSpinBox, QComboBox
        self.data = data
        body = data.get("body") or {}
        inputs = self.findChildren(QAbstractSpinBox) + self.findChildren(QCheckBox) + self.findChildren(QComboBox)
        for w in inputs:
            w.blockSignals(True)
        try:
            self._populate_fields(data, body)
        finally:
            for w in inputs:
                w.blockSignals(False)
        sync_slider_groups(self)
        self._loaded_ui_snapshot = self._snapshot_ui_values()
        self._dirty = False

    def _populate_fields(self, data: dict, body: dict):

        self.chk_cheated.setChecked(safe_bool(data.get("cheatedSave"), False))
        self.chk_merc.setChecked(safe_bool(data.get("isMercRun"), False))
        self.spin_biome.setValue(safe_int(data.get("biome"), 1, 1, 999))
        self.spin_loops.setValue(safe_int(data.get("endlessLoops"), 0, 0, 9999))
        self.spin_traveled.setValue(safe_int(data.get("totalTraveled"), 0, 0, 100000000))
        self.spin_runtime.setValue(safe_float(data.get("runTime"), 0.0, 0.0, 100000000.0))
        self.spin_calories.setValue(safe_int(data.get("caloriesConsumed"), 0, 0, 100000000))

        self.spin_cid.setValue(safe_int(data.get("cId"), 0, 0, 999999999))
        char_idx = safe_int(data.get("character"), 0, 0, 2)
        if 0 <= char_idx < self.combo_char_type.count():
            self.combo_char_type.setCurrentIndex(char_idx)
        self.spin_cage.setValue(safe_int(data.get("cAge"), 20, 0, 999))
        self.spin_cheight.setValue(safe_int(data.get("cHeight"), 130, 1, 999))
        self.spin_cver.setValue(safe_int(data.get("cVer"), 0, 0, 999))

        self.spin_blood_vol.setValue(safe_float(body.get("bloodVolume"), 100.0, 0.0, 200.0))
        self.spin_blood_oxy.setValue(safe_float(body.get("bloodOxygen"), 100.0, 0.0, 100.0))
        self.spin_heart_rate.setValue(safe_float(body.get("heartRate"), 80.0, 0.0, 300.0))
        self.spin_resp_rate.setValue(safe_float(body.get("respiratoryRate"), 100.0, 0.0, 200.0))
        self.spin_blood_press.setValue(safe_float(body.get("bloodPressure"), 120.0, 0.0, 300.0))
        self.spin_vessel_size.setValue(safe_float(body.get("bloodVesselSize"), 1.0, 0.0, 5.0))
        self.spin_consciousness.setValue(safe_float(body.get("consciousness"), 100.0, 0.0, 100.0))
        self.spin_brain_health.setValue(safe_float(body.get("brainHealth"), 100.0, 0.0, 100.0))
        self.spin_hunger.setValue(safe_float(body.get("hunger"), 100.0, -50.0, 200.0))
        self.spin_thirst.setValue(safe_float(body.get("thirst"), 100.0, -50.0, 250.0))
        self.spin_stamina.setValue(safe_float(body.get("stamina"), 100.0, 0.0, 200.0))
        self.spin_energy.setValue(safe_float(body.get("energy"), 100.0, 0.0, 200.0))
        self.spin_temp.setValue(safe_float(body.get("temperature"), 36.6, 0.0, 50.0))
        self.spin_happiness.setValue(safe_float(body.get("happiness"), 100.0, -160.0, 160.0))
        w_off = safe_float(body.get("weightOffset"), 0.0, -100.0, 100.0)
        self.spin_weight_offset.setValue(w_off)
        self._update_weight_readout()
        self.spin_claw_health.setValue(safe_float(body.get("clawHealth"), 100.0, 0.0, 100.0))
        self.spin_claw_regrow.setValue(safe_float(body.get("clawRegrowTime"), 0.0, 0.0, 9999.0))

        self.chk_disfigured.setChecked(safe_bool(body.get("disfigured"), False))
        self.chk_eye_gone.setChecked(safe_bool(body.get("eyeGone"), False))
        self.chk_both_eyes_gone.setChecked(safe_bool(body.get("bothEyesGone"), False))
        self.chk_embolism.setChecked(safe_bool(body.get("hasPulmonaryEmbolism"), False))
        self.chk_fib_forced.setChecked(safe_bool(body.get("fibrillationForced"), False))

        self.spin_shock.setValue(safe_float(body.get("shock"), 0.0, 0.0, 100.0))
        self.spin_pain_shock.setValue(safe_float(body.get("painShock"), 0.0, 0.0, 100.0))
        self.spin_trauma.setValue(safe_float(body.get("traumaAmount"), 0.0, 0.0, 100.0))
        self.spin_hearing_loss.setValue(safe_float(body.get("hearingLoss"), 0.0, 0.0, 100.0))
        self.spin_adrenaline.setValue(safe_float(body.get("adrenaline"), 0.0, 0.0, 100.0))
        self.spin_cur_adrenaline.setValue(safe_float(body.get("curAdrenaline"), 0.0, 0.0, 100.0))
        self.spin_blood_visc.setValue(safe_float(body.get("bloodViscosity"), 0.0, -100.0, 100.0))
        self.spin_fib_prog.setValue(safe_float(body.get("fibrillationProgress"), 0.0, 0.0, 100.0))
        self.spin_stroke.setValue(safe_float(body.get("strokeAmount"), 0.0, 0.0, 100.0))
        self.spin_braingrow.setValue(safe_float(body.get("brainGrowSickness"), 0.0, 0.0, 100.0))
        self.spin_wetness.setValue(safe_float(body.get("wetness"), 0.0, 0.0, 100.0))
        self.spin_snow.setValue(safe_float(body.get("snowAmount"), 0.0, 0.0, 100.0))
        self.spin_dirtyness.setValue(safe_float(body.get("dirtyness"), 0.0, 0.0, 100.0))

        self.spin_radiation.setValue(safe_float(body.get("radiationSickness"), 0.0, 0.0, 100.0))
        self.spin_venom_total.setValue(safe_float(body.get("venomTotal"), 0.0, 0.0, 100.0))
        self.spin_venom_curr.setValue(safe_float(body.get("venomCurrent"), 0.0, 0.0, 100.0))
        self.spin_sickness.setValue(safe_float(body.get("sicknessAmount"), 0.0, 0.0, 100.0))
        self.spin_internal_bleed.setValue(safe_float(body.get("internalBleeding"), 0.0, 0.0, 100.0))
        self.spin_hemothorax.setValue(safe_float(body.get("hemothorax"), 0.0, 0.0, 100.0))
        self.spin_septic.setValue(safe_float(body.get("septicShock"), 0.0, 0.0, 100.0))
        self.spin_caffeinated.setValue(safe_float(body.get("caffeinated"), 0.0, 0.0, 200.0))

        self.chk_tried_last_stand.setChecked(safe_bool(body.get("triedRollingLastStand"), False))
        self.chk_succ_last_stand.setChecked(safe_bool(body.get("succesfullyRolledLastStand"), False))
        self.spin_last_stand_time.setValue(safe_float(body.get("lastStandTime"), -1000.0, -10000.0, 9999.0))
        self.spin_max_speed.setValue(safe_float(body.get("maxSpeed"), 0.0, 0.0, 500.0))
        self.spin_jump_speed.setValue(safe_float(body.get("jumpSpeed"), 0.0, 0.0, 500.0))
        self.spin_move_force.setValue(safe_float(body.get("moveForce"), 0.0, 0.0, 5000.0))
        self.spin_temp_slowdown.setValue(safe_float(body.get("temporarySlowdown"), 0.0, 0.0, 100.0))
        self.spin_slowdown_amt.setValue(safe_float(body.get("slowdownAmount"), 0.0, 0.0, 100.0))

        body_comps = data.get("bodyComponents") or {}
        painkillers = body_comps.get(PAINKILLERS_COMP_KEY) or {}
        self.spin_opiate.setValue(safe_float(painkillers.get("opiateAmount"), 0.0, 0.0, 100.0))
        self.spin_opiate_tol.setValue(safe_float(painkillers.get("opiateTolerance"), 0.0, 0.0, 100.0))

        antidep = body_comps.get(ANTIDEPRESSANTS_COMP_KEY) or {}
        self.spin_antidep_amt.setValue(safe_float(antidep.get("amount"), 0.0, 0.0, 200.0))
        self.spin_antidep_cur.setValue(safe_float(antidep.get("currentAmount"), 0.0, 0.0, 200.0))

        sleep_pills = body_comps.get(SLEEPING_PILLS_COMP_KEY) or {}
        self.spin_sleep_pills.setValue(safe_float(sleep_pills.get("amount"), 0.0, 0.0, 200.0))

        mindwipe = body_comps.get(MINDWIPE_COMP_KEY) or {}
        self.chk_mindwipe.setChecked(safe_bool(mindwipe.get("active"), False))

        skills = body.get("skills") or {}
        self.spin_str.setValue(safe_int(skills.get("STR"), 10, 1, 999))
        self.spin_res.setValue(safe_int(skills.get("RES"), 10, 1, 999))
        self.spin_int.setValue(safe_int(skills.get("INT"), 10, 1, 999))

    def apply_data(self, force: bool = False):
        if not self.data or (not force and not self._dirty):
            return
        loaded = getattr(self, "_loaded_ui_snapshot", {})
        if not force and loaded and self._snapshot_ui_values() == loaded:
            self._dirty = False
            return

        def _changed(w) -> bool:
            if force or not loaded or id(w) not in loaded:
                return True
            if hasattr(w, "value"):
                return w.value() != loaded[id(w)]
            if hasattr(w, "isChecked"):
                return w.isChecked() != loaded[id(w)]
            return w.currentIndex() != loaded[id(w)]

        data = self.data
        top_fields = [
            ("cheatedSave", self.chk_cheated, lambda w: w.isChecked()),
            ("isMercRun", self.chk_merc, lambda w: w.isChecked()),
            ("biome", self.spin_biome, lambda w: w.value()),
            ("endlessLoops", self.spin_loops, lambda w: w.value()),
            ("totalTraveled", self.spin_traveled, lambda w: w.value()),
            ("runTime", self.spin_runtime, lambda w: w.value()),
            ("caloriesConsumed", self.spin_calories, lambda w: w.value()),
            ("cId", self.spin_cid, lambda w: w.value()),
            ("character", self.combo_char_type, lambda w: w.currentIndex()),
            ("cAge", self.spin_cage, lambda w: w.value()),
            ("cHeight", self.spin_cheight, lambda w: w.value()),
            ("cVer", self.spin_cver, lambda w: w.value()),
        ]
        for k, w, getter in top_fields:
            if _changed(w):
                data[k] = getter(w)

        body = data.setdefault("body", {})
        body_fields = [
            ("bloodVolume", self.spin_blood_vol, lambda w: w.value()),
            ("bloodOxygen", self.spin_blood_oxy, lambda w: w.value()),
            ("heartRate", self.spin_heart_rate, lambda w: w.value()),
            ("respiratoryRate", self.spin_resp_rate, lambda w: w.value()),
            ("bloodPressure", self.spin_blood_press, lambda w: w.value()),
            ("bloodVesselSize", self.spin_vessel_size, lambda w: w.value()),
            ("consciousness", self.spin_consciousness, lambda w: w.value()),
            ("brainHealth", self.spin_brain_health, lambda w: w.value()),
            ("hunger", self.spin_hunger, lambda w: w.value()),
            ("thirst", self.spin_thirst, lambda w: w.value()),
            ("stamina", self.spin_stamina, lambda w: w.value()),
            ("energy", self.spin_energy, lambda w: w.value()),
            ("temperature", self.spin_temp, lambda w: w.value()),
            ("happiness", self.spin_happiness, lambda w: w.value()),
            ("disfigured", self.chk_disfigured, lambda w: w.isChecked()),
            ("eyeGone", self.chk_eye_gone, lambda w: w.isChecked()),
            ("bothEyesGone", self.chk_both_eyes_gone, lambda w: w.isChecked()),
            ("hasPulmonaryEmbolism", self.chk_embolism, lambda w: w.isChecked()),
            ("fibrillationForced", self.chk_fib_forced, lambda w: w.isChecked()),
            ("shock", self.spin_shock, lambda w: w.value()),
            ("painShock", self.spin_pain_shock, lambda w: w.value()),
            ("traumaAmount", self.spin_trauma, lambda w: w.value()),
            ("hearingLoss", self.spin_hearing_loss, lambda w: w.value()),
            ("adrenaline", self.spin_adrenaline, lambda w: w.value()),
            ("curAdrenaline", self.spin_cur_adrenaline, lambda w: w.value()),
            ("bloodViscosity", self.spin_blood_visc, lambda w: w.value()),
            ("fibrillationProgress", self.spin_fib_prog, lambda w: w.value()),
            ("strokeAmount", self.spin_stroke, lambda w: w.value()),
            ("brainGrowSickness", self.spin_braingrow, lambda w: w.value()),
            ("wetness", self.spin_wetness, lambda w: w.value()),
            ("snowAmount", self.spin_snow, lambda w: w.value()),
            ("dirtyness", self.spin_dirtyness, lambda w: w.value()),
            ("radiationSickness", self.spin_radiation, lambda w: w.value()),
            ("venomTotal", self.spin_venom_total, lambda w: w.value()),
            ("venomCurrent", self.spin_venom_curr, lambda w: w.value()),
            ("sicknessAmount", self.spin_sickness, lambda w: w.value()),
            ("internalBleeding", self.spin_internal_bleed, lambda w: w.value()),
            ("hemothorax", self.spin_hemothorax, lambda w: w.value()),
            ("septicShock", self.spin_septic, lambda w: w.value()),
            ("weightOffset", self.spin_weight_offset, lambda w: w.value()),
            ("clawHealth", self.spin_claw_health, lambda w: w.value()),
            ("clawRegrowTime", self.spin_claw_regrow, lambda w: w.value()),
            ("caffeinated", self.spin_caffeinated, lambda w: w.value()),
            ("triedRollingLastStand", self.chk_tried_last_stand, lambda w: w.isChecked()),
            ("succesfullyRolledLastStand", self.chk_succ_last_stand, lambda w: w.isChecked()),
            ("lastStandTime", self.spin_last_stand_time, lambda w: w.value()),
            ("maxSpeed", self.spin_max_speed, lambda w: w.value()),
            ("jumpSpeed", self.spin_jump_speed, lambda w: w.value()),
            ("moveForce", self.spin_move_force, lambda w: w.value()),
            ("temporarySlowdown", self.spin_temp_slowdown, lambda w: w.value()),
            ("slowdownAmount", self.spin_slowdown_amt, lambda w: w.value()),
        ]
        for k, w, getter in body_fields:
            if _changed(w):
                body[k] = getter(w)

        if _changed(self.spin_opiate) or _changed(self.spin_opiate_tol):
            op_amt = self.spin_opiate.value()
            op_tol = self.spin_opiate_tol.value()
            body_comps = data.setdefault("bodyComponents", {})
            pk = body_comps.setdefault(PAINKILLERS_COMP_KEY, {})
            pk["opiateAmount"] = op_amt
            pk["opiateTolerance"] = op_tol
            pk["opiateReception"] = op_amt - op_tol
            pk["actualOpiateReception"] = op_amt - op_tol

        if _changed(self.spin_antidep_amt) or _changed(self.spin_antidep_cur):
            body_comps = data.setdefault("bodyComponents", {})
            ad = body_comps.setdefault(ANTIDEPRESSANTS_COMP_KEY, {})
            ad["amount"] = self.spin_antidep_amt.value()
            ad["currentAmount"] = self.spin_antidep_cur.value()

        if _changed(self.spin_sleep_pills):
            body_comps = data.setdefault("bodyComponents", {})
            sp = body_comps.setdefault(SLEEPING_PILLS_COMP_KEY, {})
            sp["amount"] = self.spin_sleep_pills.value()

        if _changed(self.chk_mindwipe):
            body_comps = data.setdefault("bodyComponents", {})
            mw = body_comps.setdefault(MINDWIPE_COMP_KEY, {})
            mw["active"] = self.chk_mindwipe.isChecked()

        if _changed(self.spin_str) or _changed(self.spin_res) or _changed(self.spin_int):
            skills = body.setdefault("skills", {})
            skills["STR"] = self.spin_str.value()
            skills["RES"] = self.spin_res.value()
            skills["INT"] = self.spin_int.value()

    def _on_full_heal(self):
        if not self.data:
            return
        full_heal_everything(self.data)
        self.load_data(self.data)

    def _on_clear_toxins(self):
        if not self.data:
            return
        clear_toxins_and_rads(self.data)
        self.load_data(self.data)

    def _on_reset_last_stand(self):
        if not self.data:
            return
        reset_last_stand(self.data)
        self.load_data(self.data)

    def _on_uncheat(self):
        if not self.data:
            return
        unmark_cheated(self.data)
        self.chk_cheated.setChecked(False)
