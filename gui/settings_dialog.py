import os
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QGroupBox,
    QLabel,
    QCheckBox,
    QPushButton,
    QFileDialog,
)
from core.constants import DEFAULT_PREFS
from core.config import get_save_directory, set_save_directory, get_preferences, save_preferences
from gui.widgets import NoWheelComboBox


class SettingsDialog(QDialog):
    def __init__(self, parent=None, on_applied=None, upload_only: bool = False, persist: bool = True, prefs: dict | None = None):
        super().__init__(parent)
        self._on_applied = on_applied
        self._upload_only = bool(upload_only)
        self._persist = bool(persist)
        self.setWindowTitle("Editor Preferences")
        self.setMinimumWidth(460)
        if prefs is not None:
            self._prefs = dict(prefs)
        elif self._upload_only:
            self._prefs = dict(DEFAULT_PREFS)
        else:
            self._prefs = get_preferences()
        self._init_ui()
        self._load_values()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        ui_box = QGroupBox("Appearance & Controls")
        grid = QGridLayout(ui_box)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)
        grid.setColumnStretch(1, 1)

        grid.addWidget(QLabel("Theme:"), 0, 0)
        self.combo_theme = NoWheelComboBox()
        self.combo_theme.addItem("Dark", "dark")
        self.combo_theme.addItem("Light", "light")
        grid.addWidget(self.combo_theme, 0, 1)

        grid.addWidget(QLabel("Numeric Inputs:"), 1, 0)
        self.combo_input_mode = NoWheelComboBox()
        self.combo_input_mode.addItem("Number Boxes Only", "spinbox")
        self.combo_input_mode.addItem("Sliders + Readout", "slider")
        self.combo_input_mode.addItem("Sliders + Number Boxes", "both")
        grid.addWidget(self.combo_input_mode, 1, 1)

        self.chk_tab_anims = QCheckBox("Enable smooth tab transitions")
        grid.addWidget(self.chk_tab_anims, 2, 0, 1, 2)

        self.chk_confirm_actions = QCheckBox("Confirm bulk heal / destructive actions")
        grid.addWidget(self.chk_confirm_actions, 3, 0, 1, 2)

        self.chk_show_all_limb_fields = QCheckBox("Show all limb fields in Limbs table (not just hidden ones)")
        self.chk_show_all_limb_fields.setToolTip(
            "When enabled, Custom Limb Fields lists every scalar field on the selected limb alongside slider controls."
        )
        grid.addWidget(self.chk_show_all_limb_fields, 4, 0, 1, 2)

        layout.addWidget(ui_box)

        if not self._upload_only:
            paths_box = QGroupBox("Save Directory")
            p_layout = QHBoxLayout(paths_box)
            p_layout.setSpacing(8)
            self.lbl_save_dir = QLabel(get_save_directory())
            self.lbl_save_dir.setWordWrap(True)
            p_layout.addWidget(self.lbl_save_dir, 1)
            self.btn_browse_dir = QPushButton("Browse...")
            self.btn_browse_dir.clicked.connect(self._on_browse_dir)
            p_layout.addWidget(self.btn_browse_dir)
            layout.addWidget(paths_box)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.btn_apply = QPushButton("Apply")
        self.btn_apply.clicked.connect(self._on_apply)
        btn_row.addWidget(self.btn_apply)

        self.btn_ok = QPushButton("OK")
        self.btn_ok.setObjectName("saveBtn")
        self.btn_ok.clicked.connect(self._on_ok)
        btn_row.addWidget(self.btn_ok)

        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_cancel)
        layout.addLayout(btn_row)

    def _load_values(self):
        t_idx = max(0, self.combo_theme.findData(self._prefs.get("theme", DEFAULT_PREFS["theme"])))
        self.combo_theme.setCurrentIndex(t_idx)
        m_idx = max(0, self.combo_input_mode.findData(self._prefs.get("input_mode", DEFAULT_PREFS["input_mode"])))
        self.combo_input_mode.setCurrentIndex(m_idx)
        self.chk_tab_anims.setChecked(bool(self._prefs.get("tab_animations", DEFAULT_PREFS["tab_animations"])))
        self.chk_confirm_actions.setChecked(bool(self._prefs.get("confirm_actions", DEFAULT_PREFS["confirm_actions"])))
        self.chk_show_all_limb_fields.setChecked(
            bool(self._prefs.get("show_all_limb_fields", DEFAULT_PREFS["show_all_limb_fields"]))
        )

    def _on_browse_dir(self):
        curr = self.lbl_save_dir.text()
        start_dir = curr if os.path.isdir(curr) else os.path.expanduser("~")
        chosen = QFileDialog.getExistingDirectory(self, "Choose Save Folder", start_dir)
        if chosen and os.path.isdir(chosen):
            set_save_directory(chosen)
            self.lbl_save_dir.setText(chosen)
            # TODO: switch to a signal instead of reaching up into MainWindow internals
            if self.parent() and hasattr(self.parent(), "_refresh_save_slot_list"):
                self.parent()._refresh_save_slot_list()

    def collect_preferences(self) -> dict:
        return {
            "theme": self.combo_theme.currentData() or DEFAULT_PREFS["theme"],
            "input_mode": self.combo_input_mode.currentData() or DEFAULT_PREFS["input_mode"],
            "tab_animations": self.chk_tab_anims.isChecked(),
            "confirm_actions": self.chk_confirm_actions.isChecked(),
            "show_all_limb_fields": self.chk_show_all_limb_fields.isChecked(),
        }

    def _on_apply(self):
        new_prefs = self.collect_preferences()
        if new_prefs == self._prefs:
            return
        self._prefs = save_preferences(new_prefs) if self._persist else dict(new_prefs)
        if self._on_applied:
            self._on_applied(self._prefs)

    def _on_ok(self):
        self._on_apply()
        self.accept()
