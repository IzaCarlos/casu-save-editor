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
from core.modifier import unmark_cheated, full_heal_everything, clear_toxins_and_rads
from core.item_meta import PAINKILLERS_COMP_KEY
from gui.widgets import int_spin, float_spin, make_slider_spin_control, NoWheelComboBox, enable_smooth_scrolling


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

        self.btn_full_heal = QPushButton("Full Heal (Vitals + Limbs)")
        self.btn_full_heal.setStyleSheet(
            "QPushButton { background-color: #0d9488; border-color: #14b8a6; color: #ffffff; font-weight: 600; }"
            "QPushButton:hover { background-color: #14b8a6; }"
        )
        self.btn_full_heal.clicked.connect(self._on_full_heal)
        actions_layout.addWidget(self.btn_full_heal)

        self.btn_clear_toxins = QPushButton("Clear Toxins, Rads and Opiates")
        self.btn_clear_toxins.setStyleSheet(
            "QPushButton { background-color: #4f46e5; border-color: #6366f1; color: #ffffff; font-weight: 600; }"
            "QPushButton:hover { background-color: #6366f1; }"
        )
        self.btn_clear_toxins.clicked.connect(self._on_clear_toxins)
        actions_layout.addWidget(self.btn_clear_toxins)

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
        char_grid.addWidget(self.combo_char_type, 0, 3)

        char_grid.addWidget(QLabel("Age:"), 1, 0)
        self.spin_cage = int_spin(0, 999)
        char_grid.addWidget(self.spin_cage, 1, 1)

        char_grid.addWidget(QLabel("Height (cm):"), 1, 2)
        self.spin_cheight = int_spin(1, 999)
        char_grid.addWidget(self.spin_cheight, 1, 3)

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
        self.spin_hunger = self._add_stat(vitals_grid, "Hunger:", 4, 0, 0.0, 200.0)
        self.spin_thirst = self._add_stat(vitals_grid, "Thirst:", 4, 2, 0.0, 200.0)
        self.spin_stamina = self._add_stat(vitals_grid, "Stamina:", 5, 0, 0.0, 200.0)
        self.spin_energy = self._add_stat(vitals_grid, "Energy:", 5, 2, 0.0, 200.0)
        self.spin_temp = self._add_stat(vitals_grid, "Body Temp (C):", 6, 0, 0.0, 50.0)
        self.spin_happiness = self._add_stat(vitals_grid, "Happiness:", 6, 2, -100.0, 100.0)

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
        for chk in (
            self.chk_disfigured,
            self.chk_eye_gone,
            self.chk_both_eyes_gone,
            self.chk_embolism,
            self.chk_fib_forced,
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
        self.spin_blood_visc = self._add_stat(cond_grid, "Blood Viscosity:", 4, 0, 0.0, 100.0)
        self.spin_fib_prog = self._add_stat(cond_grid, "Fibrillation Progress:", 4, 2, 0.0, 100.0)
        self.spin_stroke = self._add_stat(cond_grid, "Stroke Amount:", 5, 0, 0.0, 100.0)
        self.spin_braingrow = self._add_stat(cond_grid, "Brain Grow Sickness:", 5, 2, 0.0, 100.0)
        self.spin_wetness = self._add_stat(cond_grid, "Wetness:", 6, 0, 0.0, 100.0)
        self.spin_snow = self._add_stat(cond_grid, "Snow Amount:", 6, 2, 0.0, 100.0)
        self.spin_dirtyness = self._add_stat(cond_grid, "Dirtiness:", 7, 0, 0.0, 100.0)

        layout.addWidget(cond_box)

        toxins_box = QGroupBox("Toxins and Radiation")
        toxins_grid = QGridLayout(toxins_box)
        _setup_two_col_grid(toxins_grid)

        self.spin_radiation = self._add_stat(toxins_grid, "Radiation Sickness:", 0, 0, 0.0, 100.0)
        self.spin_venom_total = self._add_stat(toxins_grid, "Venom Total:", 0, 2, 0.0, 100.0)
        self.spin_venom_curr = self._add_stat(toxins_grid, "Venom Current:", 1, 0, 0.0, 100.0)
        self.spin_sickness = self._add_stat(toxins_grid, "Sickness Amount:", 1, 2, 0.0, 100.0)
        self.spin_opiate = self._add_stat(toxins_grid, "Opiate Amount:", 2, 0, 0.0, 100.0)
        self.spin_opiate_tol = self._add_stat(toxins_grid, "Opiate Tolerance:", 2, 2, 0.0, 100.0)
        self.spin_internal_bleed = self._add_stat(toxins_grid, "Internal Bleeding:", 3, 0, 0.0, 100.0)
        self.spin_hemothorax = self._add_stat(toxins_grid, "Hemothorax:", 3, 2, 0.0, 100.0)
        self.spin_septic = self._add_stat(toxins_grid, "Septic Shock:", 4, 0, 0.0, 100.0)

        layout.addWidget(toxins_box)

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

    def _add_stat(self, grid: QGridLayout, label: str, row: int, col: int, min_v: float, max_v: float):
        grid.addWidget(QLabel(label), row, col)
        spin = float_spin(min_v, max_v, decimals=1)
        grid.addWidget(make_slider_spin_control(spin), row, col + 1)
        return spin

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

        self.spin_blood_vol.setValue(safe_float(body.get("bloodVolume"), 100.0, 0.0, 200.0))
        self.spin_blood_oxy.setValue(safe_float(body.get("bloodOxygen"), 100.0, 0.0, 100.0))
        self.spin_heart_rate.setValue(safe_float(body.get("heartRate"), 80.0, 0.0, 300.0))
        self.spin_resp_rate.setValue(safe_float(body.get("respiratoryRate"), 100.0, 0.0, 200.0))
        self.spin_blood_press.setValue(safe_float(body.get("bloodPressure"), 120.0, 0.0, 300.0))
        self.spin_vessel_size.setValue(safe_float(body.get("bloodVesselSize"), 1.0, 0.0, 5.0))
        self.spin_consciousness.setValue(safe_float(body.get("consciousness"), 100.0, 0.0, 100.0))
        self.spin_brain_health.setValue(safe_float(body.get("brainHealth"), 100.0, 0.0, 100.0))
        self.spin_hunger.setValue(safe_float(body.get("hunger"), 100.0, 0.0, 200.0))
        self.spin_thirst.setValue(safe_float(body.get("thirst"), 100.0, 0.0, 200.0))
        self.spin_stamina.setValue(safe_float(body.get("stamina"), 100.0, 0.0, 200.0))
        self.spin_energy.setValue(safe_float(body.get("energy"), 100.0, 0.0, 200.0))
        self.spin_temp.setValue(safe_float(body.get("temperature"), 36.6, 0.0, 50.0))
        self.spin_happiness.setValue(safe_float(body.get("happiness"), 100.0, -100.0, 100.0))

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
        self.spin_blood_visc.setValue(safe_float(body.get("bloodViscosity"), 0.0, 0.0, 100.0))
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

        body_comps = data.get("bodyComponents") or {}
        painkillers = body_comps.get(PAINKILLERS_COMP_KEY) or {}
        self.spin_opiate.setValue(safe_float(painkillers.get("opiateAmount"), 0.0, 0.0, 100.0))
        self.spin_opiate_tol.setValue(safe_float(painkillers.get("opiateTolerance"), 0.0, 0.0, 100.0))

        skills = body.get("skills") or {}
        self.spin_str.setValue(safe_int(skills.get("STR"), 10, 1, 999))
        self.spin_res.setValue(safe_int(skills.get("RES"), 10, 1, 999))
        self.spin_int.setValue(safe_int(skills.get("INT"), 10, 1, 999))

    def apply_data(self, force: bool = False):
        if not self.data or (not force and not self._dirty):
            return
        data = self.data
        data["cheatedSave"] = self.chk_cheated.isChecked()
        data["isMercRun"] = self.chk_merc.isChecked()
        data["biome"] = self.spin_biome.value()
        data["endlessLoops"] = self.spin_loops.value()
        data["totalTraveled"] = self.spin_traveled.value()
        data["runTime"] = self.spin_runtime.value()
        data["caloriesConsumed"] = self.spin_calories.value()

        data["cId"] = self.spin_cid.value()
        data["character"] = self.combo_char_type.currentIndex()
        data["cAge"] = self.spin_cage.value()
        data["cHeight"] = self.spin_cheight.value()

        body = data.setdefault("body", {})
        body["bloodVolume"] = self.spin_blood_vol.value()
        body["bloodOxygen"] = self.spin_blood_oxy.value()
        body["heartRate"] = self.spin_heart_rate.value()
        body["respiratoryRate"] = self.spin_resp_rate.value()
        body["bloodPressure"] = self.spin_blood_press.value()
        body["bloodVesselSize"] = self.spin_vessel_size.value()
        body["consciousness"] = self.spin_consciousness.value()
        body["brainHealth"] = self.spin_brain_health.value()
        body["hunger"] = self.spin_hunger.value()
        body["thirst"] = self.spin_thirst.value()
        body["stamina"] = self.spin_stamina.value()
        body["energy"] = self.spin_energy.value()
        body["temperature"] = self.spin_temp.value()
        body["happiness"] = self.spin_happiness.value()

        body["disfigured"] = self.chk_disfigured.isChecked()
        body["eyeGone"] = self.chk_eye_gone.isChecked()
        body["bothEyesGone"] = self.chk_both_eyes_gone.isChecked()
        body["hasPulmonaryEmbolism"] = self.chk_embolism.isChecked()
        body["fibrillationForced"] = self.chk_fib_forced.isChecked()

        body["shock"] = self.spin_shock.value()
        body["painShock"] = self.spin_pain_shock.value()
        body["traumaAmount"] = self.spin_trauma.value()
        body["hearingLoss"] = self.spin_hearing_loss.value()
        body["adrenaline"] = self.spin_adrenaline.value()
        body["curAdrenaline"] = self.spin_cur_adrenaline.value()
        body["bloodViscosity"] = self.spin_blood_visc.value()
        body["fibrillationProgress"] = self.spin_fib_prog.value()
        body["strokeAmount"] = self.spin_stroke.value()
        body["brainGrowSickness"] = self.spin_braingrow.value()
        body["wetness"] = self.spin_wetness.value()
        body["snowAmount"] = self.spin_snow.value()
        body["dirtyness"] = self.spin_dirtyness.value()

        body["radiationSickness"] = self.spin_radiation.value()
        body["venomTotal"] = self.spin_venom_total.value()
        body["venomCurrent"] = self.spin_venom_curr.value()
        body["sicknessAmount"] = self.spin_sickness.value()
        body["internalBleeding"] = self.spin_internal_bleed.value()
        body["hemothorax"] = self.spin_hemothorax.value()
        body["septicShock"] = self.spin_septic.value()

        op_amt = self.spin_opiate.value()
        op_tol = self.spin_opiate_tol.value()
        if op_amt > 0.0 or op_tol > 0.0:
            body_comps = data.setdefault("bodyComponents", {})
            pk = body_comps.setdefault(PAINKILLERS_COMP_KEY, {})
            pk["opiateAmount"] = op_amt
            pk["opiateTolerance"] = op_tol
            pk["opiateReception"] = op_amt - op_tol
            pk["actualOpiateReception"] = op_amt - op_tol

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

    def _on_uncheat(self):
        if not self.data:
            return
        unmark_cheated(self.data)
        self.chk_cheated.setChecked(False)
