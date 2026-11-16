import os
import json
from PyQt6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QTabWidget,
    QPushButton,
    QLabel,
    QFileDialog,
    QMessageBox,
    QStatusBar,
    QFrame,
    QStackedWidget,
    QGraphicsOpacityEffect,
)
from PyQt6.QtCore import Qt, QTimer, QPropertyAnimation, QVariantAnimation, QEasingCurve
from PyQt6.QtGui import QDragEnterEvent, QDropEvent, QKeySequence, QShortcut, QColor

from core.constants import VERSION, safe_int
from core.save_io import load_sv, save_sv, get_default_save_path, restore_backup, has_backup
from core.modifier import full_heal_everything
from core.config import list_saves, get_save_directory, set_save_directory
from gui.tab_overview import OverviewTab
from gui.tab_items import ItemsTab
from gui.tab_limbs import LimbsTab
from gui.tab_run import RunTab
from gui.tab_raw_json import RawJsonTab
from gui.widgets import NoWheelComboBox


DARK_STYLE = """
QMainWindow, QDialog {
    background-color: #11131a;
    color: #e2e8f0;
}
QWidget {
    color: #e2e8f0;
    font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
    font-size: 13px;
}
QLabel, QCheckBox, QFrame {
    background: transparent;
}
QScrollArea, QStackedWidget {
    background: transparent;
    border: none;
}
QScrollArea > QWidget > QWidget {
    background-color: #141620;
}
QGroupBox {
    border: 1px solid #262938;
    border-radius: 8px;
    margin-top: 12px;
    padding: 14px 12px 10px 12px;
    font-weight: 600;
    color: #93c5fd;
    background-color: #181b26;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    top: 2px;
    padding: 0 6px;
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #141620, stop:0.52 #141620, stop:0.53 #181b26, stop:1 #181b26);
    color: #93c5fd;
}
QGroupBox QGroupBox::title {
    background-color: #181b26;
}
QPushButton {
    background-color: #232637;
    color: #f8fafc;
    border: 1px solid #353950;
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #2f334a;
    border-color: #6366f1;
}
QPushButton:pressed {
    background-color: #1b1d2b;
}
QPushButton:disabled {
    background-color: #181a24;
    color: #64748b;
    border-color: #242736;
}
QPushButton#saveBtn {
    background-color: #059669;
    border-color: #10b981;
    color: #ffffff;
    font-weight: 600;
}
QPushButton#saveBtn:hover {
    background-color: #10b981;
}
QPushButton#healBtn {
    background-color: #0d9488;
    border-color: #14b8a6;
    color: #ffffff;
    font-weight: 600;
}
QPushButton#healBtn:hover {
    background-color: #14b8a6;
}
QPushButton#saveBtn:disabled, QPushButton#healBtn:disabled {
    background-color: #181a24;
    color: #64748b;
    border-color: #242736;
}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: #1c1f2e;
    color: #f8fafc;
    border: 1px solid #32364d;
    border-radius: 6px;
    padding: 4px 8px;
    min-height: 22px;
    selection-background-color: #4f46e5;
    selection-color: #ffffff;
}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border-color: #6366f1;
    background-color: #202436;
}
QSpinBox[invalidInput="true"], QDoubleSpinBox[invalidInput="true"],
QSpinBox[invalidInput="true"]:focus, QDoubleSpinBox[invalidInput="true"]:focus {
    border: 1px solid #ef4444;
    background-color: #3b1822;
}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {
    width: 0px;
    height: 0px;
    border: none;
    background: transparent;
}
QCheckBox {
    spacing: 8px;
    color: #e2e8f0;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #3b3f58;
    border-radius: 4px;
    background-color: #1c1f2e;
}
QCheckBox::indicator:hover {
    border-color: #6366f1;
}
QCheckBox::indicator:checked {
    background-color: #4f46e5;
    border-color: #818cf8;
}
QComboBox::drop-down {
    border: none;
    width: 22px;
}
QComboBox QAbstractItemView {
    background-color: #1c1f2e;
    selection-background-color: #31354d;
    selection-color: #f8fafc;
    color: #f8fafc;
    border: 1px solid #32364d;
    outline: none;
}
QTableWidget {
    background-color: #151722;
    alternate-background-color: #191c28;
    gridline-color: #262938;
    border: 1px solid #282c3e;
    border-radius: 6px;
    selection-background-color: #373d5c;
    selection-color: #ffffff;
}
QHeaderView::section {
    background-color: #1c1f2e;
    color: #94a3b8;
    padding: 6px 8px;
    border: none;
    border-bottom: 1px solid #282c3e;
    font-weight: 600;
}
QPlainTextEdit {
    background-color: #0e1017;
    color: #f8fafc;
    border: 1px solid #262938;
    border-radius: 6px;
    font-family: 'Consolas', 'Cascadia Code', monospace;
}
QTabWidget::pane {
    border: 1px solid #262938;
    border-top-left-radius: 0px;
    border-top-right-radius: 8px;
    border-bottom-left-radius: 8px;
    border-bottom-right-radius: 8px;
    background-color: #141620;
    top: -1px;
}
QToolTip {
    background-color: #1c1f2e;
    color: #f8fafc;
    border: 1px solid #3b3f58;
    border-radius: 5px;
    padding: 5px 8px;
}
QTabBar::tab {
    background-color: #191c28;
    color: #94a3b8;
    padding: 8px 18px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 4px;
    font-weight: 500;
}
QTabBar::tab:hover {
    color: #f8fafc;
    background-color: #232637;
}
QTabBar::tab:selected {
    background-color: #282c40;
    color: #ffffff;
    font-weight: 600;
    border-bottom: 2px solid #818cf8;
}
QStatusBar {
    background-color: #0d0f14;
    color: #64748b;
    border-top: 1px solid #1c1f2e;
}
QScrollBar:vertical {
    background: #13151f;
    width: 10px;
    border-radius: 5px;
}
QScrollBar::handle:vertical {
    background: #2c3044;
    border-radius: 5px;
    min-height: 20px;
}
QScrollBar::handle:vertical:hover {
    background: #434866;
}
"""


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        app = QApplication.instance()
        if app is not None:
            app.setStyle("Fusion")
        self.setWindowTitle(f"Casualties Unknown - Save Editor v{VERSION}")
        self.resize(1200, 800)
        self.setStyleSheet(DARK_STYLE)
        self.setAcceptDrops(True)

        self.current_path = None
        self.data = None
        self._saved_snapshot = ""
        self.last_tab_idx = 0
        self._saves_cache = []

        self._init_ui()
        self._init_shortcuts()
        self._refresh_save_slot_list()

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(14, 12, 14, 12)
        main_layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)

        header.addWidget(QLabel("Save Slot:"))
        self.combo_save_slot = NoWheelComboBox()
        self.combo_save_slot.setMinimumWidth(230)
        self.combo_save_slot.currentIndexChanged.connect(self._on_save_slot_selected)
        header.addWidget(self.combo_save_slot)

        self.btn_save_dir = QPushButton("Saves Folder...")
        self.btn_save_dir.setToolTip("Configure game save folder path (QoL mod or custom directory)")
        self.btn_save_dir.clicked.connect(self._on_choose_save_dir)
        header.addWidget(self.btn_save_dir)

        self.btn_open = QPushButton("Open File...")
        self.btn_open.setToolTip("Open any .sv file from disk (Ctrl+O)")
        self.btn_open.clicked.connect(self._on_open_file)
        header.addWidget(self.btn_open)

        self.btn_load_active = QPushButton("Load Active")
        self.btn_load_active.setVisible(False)
        self.btn_load_active.clicked.connect(self._on_load_active)
        header.addWidget(self.btn_load_active)

        header.addStretch()

        self.btn_quick_heal = QPushButton("Quick Heal")
        self.btn_quick_heal.setObjectName("healBtn")
        self.btn_quick_heal.setEnabled(False)
        self.btn_quick_heal.setToolTip("Full heal for vitals, blood, and all 15 limbs (Ctrl+H)")
        self.btn_quick_heal.clicked.connect(self._on_quick_heal)
        header.addWidget(self.btn_quick_heal)

        self.btn_save = QPushButton("Save")
        self.btn_save.setObjectName("saveBtn")
        self.btn_save.setEnabled(False)
        self.btn_save.setToolTip("Overwrite active save file with auto-backup (Ctrl+S)")
        self.btn_save.clicked.connect(self._on_save)
        header.addWidget(self.btn_save)

        self.btn_save_as = QPushButton("Save As...")
        self.btn_save_as.setEnabled(False)
        self.btn_save_as.setToolTip("Export to a new .sv file (Ctrl+Shift+S)")
        self.btn_save_as.clicked.connect(self._on_save_as)
        header.addWidget(self.btn_save_as)

        self.btn_restore = QPushButton("Restore .bak")
        self.btn_restore.setEnabled(False)
        self.btn_restore.setToolTip("Revert current file to its .bak copy")
        self.btn_restore.clicked.connect(self._on_restore_bak)
        header.addWidget(self.btn_restore)

        main_layout.addLayout(header)

        self.drop_frame = QFrame()
        self.drop_frame.setObjectName("dropBanner")
        self._restore_drop_banner()
        drop_layout = QHBoxLayout(self.drop_frame)
        drop_layout.setContentsMargins(6, 4, 6, 4)

        self.lbl_drop = QLabel("Drag and drop any .sv save file here, or select a save slot above.")
        self.lbl_drop.setStyleSheet("color: #94a3b8; font-weight: 500;")
        drop_layout.addWidget(self.lbl_drop)

        drop_layout.addStretch()
        self.lbl_file_meta = QLabel("No file loaded")
        self.lbl_file_meta.setStyleSheet("color: #64748b; font-weight: 600;")
        drop_layout.addWidget(self.lbl_file_meta)

        main_layout.addWidget(self.drop_frame)

        self.content_stack = QStackedWidget()

        # Index 0: Unloaded / Empty state with skeleton preview
        self.empty_state_widget = self._build_empty_state()
        self.content_stack.addWidget(self.empty_state_widget)

        # Index 1: Editor tabs
        self.tabs = QTabWidget()
        self.tab_overview = OverviewTab()
        self.tab_items = ItemsTab()
        self.tab_limbs = LimbsTab()
        self.tab_run = RunTab()
        self.tab_raw_json = RawJsonTab()

        self.tabs.addTab(self.tab_overview, "Overview")
        self.tabs.addTab(self.tab_items, "Inventory")
        self.tabs.addTab(self.tab_limbs, "Limbs")
        self.tabs.addTab(self.tab_run, "Run-Specific")
        self.tabs.addTab(self.tab_raw_json, "Raw JSON")

        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.content_stack.addWidget(self.tabs)

        self.content_stack.setCurrentIndex(0)
        main_layout.addWidget(self.content_stack, stretch=1)

        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status.showMessage("No save loaded. Select a save slot or open a .sv file.")

    def _build_empty_state(self) -> QWidget:
        wrapper = QFrame()
        wrapper.setStyleSheet("""
            QFrame#emptyCard {
                background-color: #141620;
                border: 1px solid #262938;
                border-radius: 8px;
            }
            QFrame#skeletonBar {
                background-color: #1c1f2e;
                border-radius: 4px;
            }
        """)
        wrapper.setObjectName("emptyCard")
        outer = QVBoxLayout(wrapper)
        outer.setContentsMargins(40, 40, 40, 40)
        outer.setSpacing(18)
        outer.addStretch(1)

        title = QLabel("No Save File Loaded")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 18px; font-weight: 600; color: #f8fafc;")
        outer.addWidget(title)

        sub = QLabel(
            "Select a detected save slot from the top bar, browse for a .sv file, or drop a save file anywhere in this window."
        )
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setWordWrap(True)
        sub.setStyleSheet("color: #94a3b8; font-size: 13px;")
        outer.addWidget(sub)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_browse = QPushButton("Open .sv File...")
        btn_browse.clicked.connect(self._on_open_file)
        btn_row.addWidget(btn_browse)

        btn_folder = QPushButton("Change Saves Folder...")
        btn_folder.clicked.connect(self._on_choose_save_dir)
        btn_row.addWidget(btn_folder)
        btn_row.addStretch()
        outer.addLayout(btn_row)

        self.quick_slots_layout = QHBoxLayout()
        self.quick_slots_layout.setSpacing(8)
        outer.addLayout(self.quick_slots_layout)

        # Skeleton placeholder bars for unloaded visual state
        skel_container = QWidget()
        skel_container.setMaximumWidth(560)
        skel_v = QVBoxLayout(skel_container)
        skel_v.setSpacing(8)
        for width_pct in (100, 85, 70):
            bar = QFrame()
            bar.setObjectName("skeletonBar")
            bar.setFixedHeight(12)
            if width_pct < 100:
                bar.setMaximumWidth(int(520 * width_pct / 100))
            skel_v.addWidget(bar)

        skel_wrap = QHBoxLayout()
        skel_wrap.addStretch()
        skel_wrap.addWidget(skel_container)
        skel_wrap.addStretch()
        outer.addLayout(skel_wrap)

        outer.addStretch(1)
        return wrapper

    def _init_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+S"), self, self._on_save)
        QShortcut(QKeySequence("Ctrl+O"), self, self._on_open_file)
        QShortcut(QKeySequence("Ctrl+Shift+S"), self, self._on_save_as)
        QShortcut(QKeySequence("Ctrl+H"), self, self._on_quick_heal)

    def _refresh_save_slot_list(self):
        self._saves_cache = list_saves()
        self.combo_save_slot.blockSignals(True)
        self.combo_save_slot.clear()

        if self._saves_cache:
            for s in self._saves_cache:
                self.combo_save_slot.addItem(s["label"], s["path"])
        else:
            self.combo_save_slot.addItem("- No saves found in folder -", "")

        if self.current_path:
            norm_curr = os.path.normcase(os.path.abspath(self.current_path))
            matched_idx = -1
            for i in range(self.combo_save_slot.count()):
                item_path = self.combo_save_slot.itemData(i)
                if item_path and os.path.normcase(os.path.abspath(item_path)) == norm_curr:
                    matched_idx = i
                    break
            if matched_idx >= 0:
                self.combo_save_slot.setCurrentIndex(matched_idx)
            else:
                ext_label = f"{os.path.basename(self.current_path)} (External)"
                self.combo_save_slot.addItem(ext_label, self.current_path)
                self.combo_save_slot.setCurrentIndex(self.combo_save_slot.count() - 1)
        else:
            self.combo_save_slot.setPlaceholderText("Select a save slot...")
            self.combo_save_slot.setCurrentIndex(-1)

        self.combo_save_slot.blockSignals(False)
        self._refresh_empty_state_slots()

    def _refresh_empty_state_slots(self):
        while self.quick_slots_layout.count():
            item = self.quick_slots_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        if not self._saves_cache:
            return

        self.quick_slots_layout.addStretch()
        for s in self._saves_cache[:4]:
            btn = QPushButton(f"Load {s['label']}")
            path = s["path"]
            btn.clicked.connect(lambda checked=False, p=path: self.load_file(p))
            self.quick_slots_layout.addWidget(btn)
        self.quick_slots_layout.addStretch()

    def _on_save_slot_selected(self, index: int):
        if index < 0:
            return
        save_path = self.combo_save_slot.itemData(index)
        if save_path and os.path.isfile(save_path):
            self.load_file(save_path)

    def _on_choose_save_dir(self):
        curr_dir = get_save_directory()
        chosen = QFileDialog.getExistingDirectory(self, "Choose Casualties Unknown Save Folder", curr_dir)
        if chosen and os.path.isdir(chosen):
            set_save_directory(chosen)
            self._refresh_save_slot_list()
            self.status.showMessage(f"Saves folder set to: {chosen}")

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.drop_frame.setStyleSheet("""
                QFrame#dropBanner {
                    background-color: #1e293b;
                    border: 1px dashed #10b981;
                    border-radius: 6px;
                    padding: 4px 10px;
                }
            """)
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        self._restore_drop_banner()

    def dropEvent(self, event: QDropEvent):
        self._restore_drop_banner()
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if os.path.isfile(path):
                self.load_file(path)
                event.acceptProposedAction()

    def _restore_drop_banner(self):
        self.drop_frame.setStyleSheet("""
            QFrame#dropBanner {
                background-color: #181b26;
                border: 1px solid #262938;
                border-radius: 6px;
                padding: 4px 10px;
            }
        """)

    def _has_unsaved_changes(self) -> bool:
        if not self.data or not self._saved_snapshot:
            return False
        self._sync_current_tab_data()
        return json.dumps(self.data, sort_keys=True) != self._saved_snapshot

    def _confirm_discard_or_save(self, action_label: str) -> bool:
        if not self.isVisible() or not self._has_unsaved_changes():
            return True
        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Icon.Warning)
        msg.setWindowTitle("Unsaved Changes")
        msg.setText(f"You have unsaved changes. Save before {action_label}?")
        btn_save = msg.addButton("Save", QMessageBox.ButtonRole.AcceptRole)
        btn_discard = msg.addButton("Discard", QMessageBox.ButtonRole.DestructiveRole)
        btn_cancel = msg.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        msg.exec()
        clicked = msg.clickedButton()
        if clicked == btn_cancel:
            return False
        if clicked == btn_save:
            self._on_save()
        return True

    def closeEvent(self, event):
        if self._confirm_discard_or_save("closing"):
            event.accept()
        else:
            event.ignore()

    def load_file(self, path: str, skip_confirm: bool = False):
        if not skip_confirm and not self._confirm_discard_or_save("loading another save"):
            return
        try:
            self.data = load_sv(path)
            self.current_path = path
            self._saved_snapshot = json.dumps(self.data, sort_keys=True)

            self.tab_overview.load_data(self.data)
            self.tab_items.load_data(self.data)
            self.tab_limbs.load_data(self.data)
            self.tab_run.load_data(self.data, force=True)
            self.tab_raw_json.load_data(self.data)

            self.content_stack.setCurrentIndex(1)
            self._animate_fade(self.content_stack)

            self.btn_save.setEnabled(True)
            self.btn_save_as.setEnabled(True)
            self.btn_quick_heal.setEnabled(True)
            self.btn_restore.setEnabled(has_backup(path))

            items_cnt = len(self.data.get("items") or [])
            limbs_cnt = len(self.data.get("limbs") or [])
            biome = safe_int(self.data.get("biome"), 1)

            file_size_kb = os.path.getsize(path) / 1024.0
            self.lbl_drop.setText(f"{os.path.basename(path)} ({file_size_kb:.1f} KB)")
            self.lbl_file_meta.setText(f"{items_cnt} items | {limbs_cnt} limbs | Biome {biome}")
            self.lbl_file_meta.setStyleSheet("color: #818cf8; font-weight: 600;")
            self.status.showMessage(f"Loaded '{path}' successfully.")

            self._refresh_save_slot_list()
        except Exception as e:
            QMessageBox.critical(self, "Failed to Load Save", f"Could not decompress or parse save file:\n\n{e}")

    def _sync_current_tab_data(self):
        if not self.data:
            return True
        curr_idx = self.tabs.currentIndex()
        if curr_idx == 0:
            self.tab_overview.apply_data()
        elif curr_idx == 4:
            if not self.tab_raw_json.apply_text_to_data():
                return False
        return True

    def _on_tab_changed(self, new_idx: int):
        if not self.data:
            return

        if self.last_tab_idx == 0:
            self.tab_overview.apply_data()
        elif self.last_tab_idx == 4:
            if not self.tab_raw_json.apply_text_to_data():
                self.tabs.blockSignals(True)
                self.tabs.setCurrentIndex(4)
                self.tabs.blockSignals(False)
                return

        if new_idx == 0:
            self.tab_overview.load_data(self.data)
        elif new_idx == 1:
            self.tab_items.load_data(self.data)
        elif new_idx == 2:
            self.tab_limbs.load_data(self.data)
        elif new_idx == 3:
            self.tab_run.load_data(self.data)
        elif new_idx == 4:
            self.tab_raw_json.load_data(self.data)

        self.last_tab_idx = new_idx
        self._animate_fade(self.tabs.currentWidget())

    def _animate_fade(self, widget: QWidget | None):
        if widget is None or not widget.isVisible():
            return
        effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(effect)
        anim = QPropertyAnimation(effect, b"opacity", widget)
        anim.setDuration(130)
        anim.setStartValue(0.65)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(lambda: widget.setGraphicsEffect(None))
        self._active_fade_anim = anim
        anim.start()

    def _animate_save_banner(self):
        anim = QVariantAnimation(self.drop_frame)
        anim.setDuration(900)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        c_start_bg = QColor("#064e3b")
        c_end_bg = QColor("#181b26")
        c_start_bd = QColor("#10b981")
        c_end_bd = QColor("#262938")

        def on_val(t: float):
            r = round(c_start_bg.red() + (c_end_bg.red() - c_start_bg.red()) * t)
            g = round(c_start_bg.green() + (c_end_bg.green() - c_start_bg.green()) * t)
            b = round(c_start_bg.blue() + (c_end_bg.blue() - c_start_bg.blue()) * t)
            br = round(c_start_bd.red() + (c_end_bd.red() - c_start_bd.red()) * t)
            bg = round(c_start_bd.green() + (c_end_bd.green() - c_start_bd.green()) * t)
            bb = round(c_start_bd.blue() + (c_end_bd.blue() - c_start_bd.blue()) * t)
            self.drop_frame.setStyleSheet(
                f"QFrame#dropBanner {{ background-color: rgb({r},{g},{b}); "
                f"border: 1px solid rgb({br},{bg},{bb}); border-radius: 6px; padding: 4px 10px; }}"
            )

        anim.valueChanged.connect(on_val)
        anim.finished.connect(self._restore_drop_banner)
        self._save_banner_anim = anim
        anim.start()

    def _on_open_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Casualties Unknown Save File", "", "Save Files (*.sv);;All Files (*.*)"
        )
        if path:
            self.load_file(path)

    def _on_load_active(self):
        path = get_default_save_path()
        if os.path.isfile(path):
            self.load_file(path)
        else:
            QMessageBox.warning(
                self, "Save Not Found", f"No active game save found at:\n{path}\n\nStart a run in Casualties Unknown first."
            )

    def _on_save(self):
        if not self.current_path or not self.data:
            return

        if not self._sync_current_tab_data():
            return

        try:
            save_sv(self.data, self.current_path, backup=True)
            self._saved_snapshot = json.dumps(self.data, sort_keys=True)
            self.btn_restore.setEnabled(True)

            self.status.showMessage(f"Saved '{self.current_path}' (backup updated).", 3000)
            self._animate_save_banner()
        except Exception as e:
            QMessageBox.critical(self, "Save Error", f"Could not save file:\n\n{e}")

    def _on_save_as(self):
        if not self.data:
            return

        if not self._sync_current_tab_data():
            return

        path, _ = QFileDialog.getSaveFileName(
            self, "Save .sv As", self.current_path or "save.sv", "Save Files (*.sv);;All Files (*.*)"
        )
        if path:
            try:
                save_sv(self.data, path, backup=False)
                self.current_path = path
                self._saved_snapshot = json.dumps(self.data, sort_keys=True)
                self.btn_save.setEnabled(True)
                self.btn_restore.setEnabled(has_backup(path))
                self.status.showMessage(f"Saved as '{path}'.", 3000)
                self._refresh_save_slot_list()
            except Exception as e:
                QMessageBox.critical(self, "Save Error", f"Could not save file:\n\n{e}")

    def _on_quick_heal(self):
        if not self.data:
            return
        if self.isVisible():
            ans = QMessageBox.question(
                self,
                "Quick Heal",
                "Restore full health, blood, vitals, and heal all 15 limbs?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if ans != QMessageBox.StandardButton.Yes:
                return
        full_heal_everything(self.data)
        self.tab_overview.load_data(self.data)
        self.tab_limbs.load_data(self.data)
        if self.tabs.currentIndex() == 4:
            self.tab_raw_json.load_data(self.data)
        self.status.showMessage("Full heal applied to all vitals and limbs.", 3000)
        self._animate_save_banner()

    def _on_restore_bak(self):
        if not self.current_path or not has_backup(self.current_path):
            QMessageBox.warning(self, "No Backup", "No backup (.bak) file found.")
            return

        confirm = QMessageBox.question(
            self,
            "Restore Backup",
            f"Are you sure you want to revert '{self.current_path}' to its backup (.bak)?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if confirm == QMessageBox.StandardButton.Yes:
            if restore_backup(self.current_path):
                self.load_file(self.current_path, skip_confirm=True)
                self.status.showMessage("Backup restored successfully.")
            else:
                QMessageBox.critical(self, "Error", "Failed to restore backup.")
