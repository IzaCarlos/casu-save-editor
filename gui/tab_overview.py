from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QDoubleSpinBox,
    QSpinBox,
    QCheckBox,
    QPushButton,
    QScrollArea,
)
from core.modifier import heal_player, unmark_cheated, full_heal_everything


class OverviewTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = None
        self._init_ui()

    def _init_ui(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(12)

        # Quick actions bar
        actions_box = QGroupBox("Quick Actions")
        actions_layout = QHBoxLayout(actions_box)
        
        self.btn_full_heal = QPushButton("Full Heal (Vitals + Limbs)")
        self.btn_full_heal.setStyleSheet("font-weight: bold; padding: 6px 12px;")
        self.btn_full_heal.clicked.connect(self._on_full_heal)
        actions_layout.addWidget(self.btn_full_heal)

        self.btn_uncheat = QPushButton("Unmark Cheated (Enable Achievements)")
        self.btn_uncheat.setStyleSheet("font-weight: bold; padding: 6px 12px;")
        self.btn_uncheat.clicked.connect(self._on_uncheat)
        actions_layout.addWidget(self.btn_uncheat)

        actions_layout.addStretch()
        layout.addWidget(actions_box)

        # Save metadata & status
        meta_box = QGroupBox("Save & World Status")
        meta_grid = QGridLayout(meta_box)

        self.chk_cheated = QCheckBox("Cheated Save (disables achievements)")
        meta_grid.addWidget(self.chk_cheated, 0, 0, 1, 2)

        self.chk_merc = QCheckBox("Mercenary Run (isMercRun)")
        meta_grid.addWidget(self.chk_merc, 0, 2, 1, 2)

        meta_grid.addWidget(QLabel("Biome Layer:"), 1, 0)
        self.spin_biome = QSpinBox()
        self.spin_biome.setRange(1, 100)
        meta_grid.addWidget(self.spin_biome, 1, 1)

        meta_grid.addWidget(QLabel("Endless Loops:"), 1, 2)
        self.spin_loops = QSpinBox()
        self.spin_loops.setRange(0, 9999)
        meta_grid.addWidget(self.spin_loops, 1, 3)

        meta_grid.addWidget(QLabel("Total Traveled:"), 2, 0)
        self.spin_traveled = QSpinBox()
        self.spin_traveled.setRange(0, 10000000)
        meta_grid.addWidget(self.spin_traveled, 2, 1)

        meta_grid.addWidget(QLabel("Run Time (seconds):"), 2, 2)
        self.spin_runtime = QDoubleSpinBox()
        self.spin_runtime.setRange(0.0, 10000000.0)
        self.spin_runtime.setDecimals(1)
        meta_grid.addWidget(self.spin_runtime, 2, 3)

        meta_grid.addWidget(QLabel("Loot Rarity Multiplier:"), 3, 0)
        self.spin_loot_rarity = QDoubleSpinBox()
        self.spin_loot_rarity.setRange(0.0, 100.0)
        self.spin_loot_rarity.setSingleStep(0.1)
        meta_grid.addWidget(self.spin_loot_rarity, 3, 1)

        meta_grid.addWidget(QLabel("Trap Rarity Multiplier:"), 3, 2)
        self.spin_trap_rarity = QDoubleSpinBox()
        self.spin_trap_rarity.setRange(0.0, 100.0)
        self.spin_trap_rarity.setSingleStep(0.1)
        meta_grid.addWidget(self.spin_trap_rarity, 3, 3)

        meta_grid.addWidget(QLabel("Calories Consumed:"), 4, 0)
        self.spin_calories = QSpinBox()
        self.spin_calories.setRange(0, 10000000)
        meta_grid.addWidget(self.spin_calories, 4, 1)

        meta_grid.addWidget(QLabel("Character ID:"), 4, 2)
        self.spin_character = QSpinBox()
        self.spin_character.setRange(0, 10)
        meta_grid.addWidget(self.spin_character, 4, 3)

        layout.addWidget(meta_box)

        # Body Vitals
        vitals_box = QGroupBox("Player Vitals")
        vitals_grid = QGridLayout(vitals_box)

        self.spin_blood_vol = self._add_stat(vitals_grid, "Blood Volume:", 0, 0, 0.0, 200.0)
        self.spin_blood_oxy = self._add_stat(vitals_grid, "Blood Oxygen:", 0, 2, 0.0, 100.0)
        self.spin_heart_rate = self._add_stat(vitals_grid, "Heart Rate:", 1, 0, 0.0, 300.0)
        self.spin_resp_rate = self._add_stat(vitals_grid, "Respiratory Rate:", 1, 2, 0.0, 200.0)
        self.spin_consciousness = self._add_stat(vitals_grid, "Consciousness:", 2, 0, 0.0, 100.0)
        self.spin_brain_health = self._add_stat(vitals_grid, "Brain Health:", 2, 2, 0.0, 100.0)
        self.spin_hunger = self._add_stat(vitals_grid, "Hunger:", 3, 0, 0.0, 200.0)
        self.spin_thirst = self._add_stat(vitals_grid, "Thirst:", 3, 2, 0.0, 200.0)
        self.spin_stamina = self._add_stat(vitals_grid, "Stamina:", 4, 0, 0.0, 200.0)
        self.spin_energy = self._add_stat(vitals_grid, "Energy:", 4, 2, 0.0, 200.0)
        self.spin_temp = self._add_stat(vitals_grid, "Body Temp (°C):", 5, 0, 0.0, 50.0)
        self.spin_shock = self._add_stat(vitals_grid, "Shock:", 5, 2, 0.0, 100.0)

        layout.addWidget(vitals_box)

        # Skills
        skills_box = QGroupBox("Attributes & Skills")
        skills_grid = QGridLayout(skills_box)

        skills_grid.addWidget(QLabel("STR:"), 0, 0)
        self.spin_str = QSpinBox()
        self.spin_str.setRange(1, 999)
        skills_grid.addWidget(self.spin_str, 0, 1)

        skills_grid.addWidget(QLabel("RES:"), 0, 2)
        self.spin_res = QSpinBox()
        self.spin_res.setRange(1, 999)
        skills_grid.addWidget(self.spin_res, 0, 3)

        skills_grid.addWidget(QLabel("INT:"), 0, 4)
        self.spin_int = QSpinBox()
        self.spin_int.setRange(1, 999)
        skills_grid.addWidget(self.spin_int, 0, 5)

        layout.addWidget(skills_box)

        layout.addStretch()
        scroll.setWidget(container)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll)

    def _add_stat(self, grid, label, row, col, min_v, max_v):
        grid.addWidget(QLabel(label), row, col)
        spin = QDoubleSpinBox()
        spin.setRange(min_v, max_v)
        spin.setDecimals(1)
        grid.addWidget(spin, row, col + 1)
        return spin

    def load_data(self, data: dict):
        self.data = data
        body = data.get("body", {})

        self.chk_cheated.setChecked(bool(data.get("cheatedSave", False)))
        self.chk_merc.setChecked(bool(data.get("isMercRun", False)))
        self.spin_biome.setValue(int(data.get("biome", 1)))
        self.spin_loops.setValue(int(data.get("endlessLoops", 0)))
        self.spin_traveled.setValue(int(data.get("totalTraveled", 0)))
        self.spin_runtime.setValue(float(data.get("runTime", 0.0)))
        self.spin_loot_rarity.setValue(float(data.get("lootRarity", 1.0)))
        self.spin_trap_rarity.setValue(float(data.get("trapRarity", 1.0)))
        self.spin_calories.setValue(int(data.get("caloriesConsumed", 0)))
        self.spin_character.setValue(int(data.get("character", 0)))

        self.spin_blood_vol.setValue(float(body.get("bloodVolume", 100.0)))
        self.spin_blood_oxy.setValue(float(body.get("bloodOxygen", 100.0)))
        self.spin_heart_rate.setValue(float(body.get("heartRate", 80.0)))
        self.spin_resp_rate.setValue(float(body.get("respiratoryRate", 100.0)))
        self.spin_consciousness.setValue(float(body.get("consciousness", 100.0)))
        self.spin_brain_health.setValue(float(body.get("brainHealth", 100.0)))
        self.spin_hunger.setValue(float(body.get("hunger", 100.0)))
        self.spin_thirst.setValue(float(body.get("thirst", 100.0)))
        self.spin_stamina.setValue(float(body.get("stamina", 100.0)))
        self.spin_energy.setValue(float(body.get("energy", 100.0)))
        self.spin_temp.setValue(float(body.get("temperature", 36.6)))
        self.spin_shock.setValue(float(body.get("shock", 0.0)))

        skills = body.get("skills", {})
        self.spin_str.setValue(int(skills.get("STR", 10)))
        self.spin_res.setValue(int(skills.get("RES", 10)))
        self.spin_int.setValue(int(skills.get("INT", 10)))

    def apply_data(self):
        if not self.data:
            return
        data = self.data
        data["cheatedSave"] = self.chk_cheated.isChecked()
        data["isMercRun"] = self.chk_merc.isChecked()
        data["biome"] = self.spin_biome.value()
        data["endlessLoops"] = self.spin_loops.value()
        data["totalTraveled"] = self.spin_traveled.value()
        data["runTime"] = self.spin_runtime.value()
        data["lootRarity"] = self.spin_loot_rarity.value()
        data["trapRarity"] = self.spin_trap_rarity.value()
        data["caloriesConsumed"] = self.spin_calories.value()
        data["character"] = self.spin_character.value()

        body = data.setdefault("body", {})
        body["bloodVolume"] = self.spin_blood_vol.value()
        body["bloodOxygen"] = self.spin_blood_oxy.value()
        body["heartRate"] = self.spin_heart_rate.value()
        body["respiratoryRate"] = self.spin_resp_rate.value()
        body["consciousness"] = self.spin_consciousness.value()
        body["brainHealth"] = self.spin_brain_health.value()
        body["hunger"] = self.spin_hunger.value()
        body["thirst"] = self.spin_thirst.value()
        body["stamina"] = self.spin_stamina.value()
        body["energy"] = self.spin_energy.value()
        body["temperature"] = self.spin_temp.value()
        body["shock"] = self.spin_shock.value()

        skills = body.setdefault("skills", {})
        skills["STR"] = self.spin_str.value()
        skills["RES"] = self.spin_res.value()
        skills["INT"] = self.spin_int.value()

    def _on_full_heal(self):
        if not self.data:
            return
        full_heal_everything(self.data)
        self.load_data(self.data)

    def _on_uncheat(self):
        if not self.data:
            return
        unmark_cheated(self.data)
        self.chk_cheated.setChecked(False)
