import os
from PyQt6.QtWidgets import (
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
    QComboBox,
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QDragEnterEvent, QDropEvent, QKeySequence, QShortcut

from core.constants import VERSION
from core.save_io import load_sv, save_sv, get_default_save_path, restore_backup, has_backup
from core.modifier import full_heal_everything
from core.config import list_saves, get_save_directory, set_save_directory
from gui.tab_overview import OverviewTab
from gui.tab_items import ItemsTab
from gui.tab_limbs import LimbsTab
from gui.tab_raw_json import RawJsonTab


DARK_STYLE = """
QMainWindow {
    background-color: #12131a;
    color: #e2e8f0;
}
QWidget {
    background-color: #12131a;
    color: #e2e8f0;
    font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
    font-size: 13px;
}
QGroupBox {
    border: 1px solid #282a36;
    border-radius: 8px;
    margin-top: 10px;
    padding: 12px;
    font-weight: 600;
    color: #93c5fd;
    background-color: #181924;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    background-color: #181924;
}
QPushButton {
    background-color: #242636;
    color: #f8fafc;
    border: 1px solid #373a50;
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #313448;
    border-color: #6366f1;
}
QPushButton:pressed {
    background-color: #1c1d2a;
}
QPushButton:disabled {
    background-color: #1a1b24;
    color: #64748b;
    border-color: #262835;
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
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: #1e202e;
    color: #f8fafc;
    border: 1px solid #33364a;
    border-radius: 6px;
    padding: 4px 8px;
    min-height: 22px;
}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border-color: #6366f1;
}
QComboBox QAbstractItemView {
    background-color: #1e202e;
    selection-background-color: #313448;
    selection-color: #f8fafc;
    color: #f8fafc;
    border: 1px solid #33364a;
    outline: none;
}
QTableWidget {
    background-color: #161722;
    alternate-background-color: #1a1b26;
    gridline-color: #282a3a;
    border: 1px solid #2c2f42;
    border-radius: 6px;
    selection-background-color: #3b4261;
    selection-color: #ffffff;
}
QHeaderView::section {
    background-color: #1e202e;
    color: #94a3b8;
    padding: 6px 8px;
    border: none;
    border-bottom: 1px solid #2c2f42;
    font-weight: 600;
}
QPlainTextEdit {
    background-color: #0f1017;
    color: #f8fafc;
    border: 1px solid #282a36;
    border-radius: 6px;
    font-family: 'Consolas', 'Cascadia Code', monospace;
}
QTabWidget::pane {
    border: 1px solid #282a3a;
    border-radius: 8px;
    background-color: #151620;
    top: -1px;
}
QTabBar::tab {
    background-color: #1b1c28;
    color: #94a3b8;
    padding: 8px 18px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 3px;
    font-weight: 500;
}
QTabBar::tab:hover {
    color: #f8fafc;
    background-color: #242636;
}
QTabBar::tab:selected {
    background-color: #2b2e42;
    color: #ffffff;
    font-weight: 600;
    border-bottom: 2px solid #818cf8;
}
QStatusBar {
    background-color: #0e0f15;
    color: #64748b;
    border-top: 1px solid #1e202e;
}
QScrollBar:vertical {
    background: #14151e;
    width: 10px;
    border-radius: 5px;
}
QScrollBar::handle:vertical {
    background: #2e3146;
    border-radius: 5px;
    min-height: 20px;
}
QScrollBar::handle:vertical:hover {
    background: #474b68;
}
"""


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"Casualties Unknown - Save Editor v{VERSION}")
        self.resize(1020, 780)
        self.setStyleSheet(DARK_STYLE)
        self.setAcceptDrops(True)

        self.current_path = None
        self.data = None
        self.last_tab_idx = 0
        self._saves_cache = []

        self._init_ui()
        self._init_shortcuts()
        self._refresh_save_slot_list()

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(10)

        # Top Navigation & Control Bar
        header = QHBoxLayout()
        header.setSpacing(8)

        # Save Slot Selector
        header.addWidget(QLabel("Save Slot:"))
        self.combo_save_slot = QComboBox()
        self.combo_save_slot.setMinimumWidth(220)
        self.combo_save_slot.currentIndexChanged.connect(self._on_save_slot_selected)
        header.addWidget(self.combo_save_slot)

        self.btn_save_dir = QPushButton("📂 Saves Folder")
        self.btn_save_dir.setToolTip("Configure game save folder path (QoL mod / custom installs)")
        self.btn_save_dir.clicked.connect(self._on_choose_save_dir)
        header.addWidget(self.btn_save_dir)

        self.btn_open = QPushButton("Open File...")
        self.btn_open.setToolTip("Open any .sv file from disk (Ctrl+O)")
        self.btn_open.clicked.connect(self._on_open_file)
        header.addWidget(self.btn_open)

        # Hidden backwards-compatibility button for test fixtures
        self.btn_load_active = QPushButton("Load Active")
        self.btn_load_active.setVisible(False)
        self.btn_load_active.clicked.connect(self._on_load_active)
        header.addWidget(self.btn_load_active)

        header.addStretch()

        # Action Buttons
        self.btn_quick_heal = QPushButton("✚ Quick Heal")
        self.btn_quick_heal.setObjectName("healBtn")
        self.btn_quick_heal.setEnabled(False)
        self.btn_quick_heal.setToolTip("Full heal for vitals, blood, and all 15 limbs (Ctrl+H)")
        self.btn_quick_heal.clicked.connect(self._on_quick_heal)
        header.addWidget(self.btn_quick_heal)

        self.btn_save = QPushButton("💾 Save")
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

        # File Status Chip & Drop Indicator
        self.drop_frame = QFrame()
        self.drop_frame.setFrameShape(QFrame.Shape.StyledPanel)
        self.drop_frame.setStyleSheet("""
            QFrame {
                background-color: #1a1c28;
                border: 1px solid #2e3146;
                border-radius: 6px;
                padding: 6px 12px;
            }
        """)
        drop_layout = QHBoxLayout(self.drop_frame)
        drop_layout.setContentsMargins(4, 4, 4, 4)

        self.lbl_drop = QLabel("Drag & drop any .sv save file here, or select a slot above.")
        self.lbl_drop.setStyleSheet("color: #94a3b8; font-weight: 500;")
        drop_layout.addWidget(self.lbl_drop)

        drop_layout.addStretch()
        self.lbl_file_meta = QLabel("")
        self.lbl_file_meta.setStyleSheet("color: #818cf8; font-weight: 600;")
        drop_layout.addWidget(self.lbl_file_meta)

        main_layout.addWidget(self.drop_frame)

        # Tabs
        self.tabs = QTabWidget()
        self.tab_overview = OverviewTab()
        self.tab_items = ItemsTab()
        self.tab_limbs = LimbsTab()
        self.tab_raw_json = RawJsonTab()

        self.tabs.addTab(self.tab_overview, "Overview & Vitals")
        self.tabs.addTab(self.tab_items, "Inventory & Items")
        self.tabs.addTab(self.tab_limbs, "Limbs & Body Parts")
        self.tabs.addTab(self.tab_raw_json, "Raw JSON Editor")

        self.tabs.currentChanged.connect(self._on_tab_changed)
        main_layout.addWidget(self.tabs)

        # Status Bar
        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status.showMessage("Ready. Select a save slot or open a .sv file.")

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

        # Select currently loaded file if present
        if self.current_path:
            idx = self.combo_save_slot.findData(self.current_path)
            if idx >= 0:
                self.combo_save_slot.setCurrentIndex(idx)
        else:
            self.combo_save_slot.setCurrentIndex(-1)

        self.combo_save_slot.blockSignals(False)

    def _on_save_slot_selected(self, index: int):
        if index < 0 or index >= len(self._saves_cache):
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

    # Drag & Drop Handlers
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.drop_frame.setStyleSheet("""
                QFrame {
                    background-color: #1e293b;
                    border: 2px dashed #10b981;
                    border-radius: 6px;
                    padding: 6px 12px;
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
            QFrame {
                background-color: #1a1c28;
                border: 1px solid #2e3146;
                border-radius: 6px;
                padding: 6px 12px;
            }
        """)

    def load_file(self, path: str):
        try:
            self.data = load_sv(path)
            self.current_path = path

            self.tab_overview.load_data(self.data)
            self.tab_items.load_data(self.data)
            self.tab_limbs.load_data(self.data)
            self.tab_raw_json.load_data(self.data)

            self.btn_save.setEnabled(True)
            self.btn_save_as.setEnabled(True)
            self.btn_quick_heal.setEnabled(True)
            self.btn_restore.setEnabled(has_backup(path))

            items_cnt = len(self.data.get("items", []))
            limbs_cnt = len(self.data.get("limbs", []))
            biome = self.data.get("biome", 1)

            file_size_kb = os.path.getsize(path) / 1024.0
            self.lbl_drop.setText(f"📁 {os.path.basename(path)}  ({file_size_kb:.1f} KB)")
            self.lbl_file_meta.setText(f"{items_cnt} items • {limbs_cnt} limbs • Biome {biome}")
            self.status.showMessage(f"Loaded '{path}' successfully.")

            # Update dropdown without re-triggering signal
            self._refresh_save_slot_list()
        except Exception as e:
            QMessageBox.critical(self, "Failed to Load Save", f"Could not decompress or parse save file:\n\n{e}")

    def _sync_current_tab_data(self):
        if not self.data:
            return True
        curr_idx = self.tabs.currentIndex()
        if curr_idx == 0:  # Overview
            self.tab_overview.apply_data()
        elif curr_idx == 3:  # Raw JSON
            if not self.tab_raw_json.apply_text_to_data():
                return False
        return True

    def _on_tab_changed(self, new_idx: int):
        if not self.data:
            return

        # Leaving previous tab
        if self.last_tab_idx == 0:
            self.tab_overview.apply_data()
        elif self.last_tab_idx == 3:
            if not self.tab_raw_json.apply_text_to_data():
                self.tabs.blockSignals(True)
                self.tabs.setCurrentIndex(3)
                self.tabs.blockSignals(False)
                return

        # Entering new tab
        if new_idx == 0:
            self.tab_overview.load_data(self.data)
        elif new_idx == 1:
            self.tab_items.load_data(self.data)
        elif new_idx == 2:
            self.tab_limbs.load_data(self.data)
        elif new_idx == 3:
            self.tab_raw_json.load_data(self.data)

        self.last_tab_idx = new_idx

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
                self, "Save Not Found", f"No active game save found at:\n{path}\n\nStart a run in Casualties Unknown first!"
            )

    def _on_save(self):
        if not self.current_path or not self.data:
            return

        if not self._sync_current_tab_data():
            return

        try:
            save_sv(self.data, self.current_path, backup=True)
            self.btn_restore.setEnabled(True)

            # Visual animation feedback
            self.drop_frame.setStyleSheet("""
                QFrame {
                    background-color: #064e3b;
                    border: 1px solid #10b981;
                    border-radius: 6px;
                    padding: 6px 12px;
                }
            """)
            self.status.showMessage(f"✓ Saved '{self.current_path}' (backup updated).", 3000)
            QTimer.singleShot(1800, self._restore_drop_banner)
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
                self.btn_save.setEnabled(True)
                self.btn_restore.setEnabled(has_backup(path))
                self.status.showMessage(f"✓ Saved as '{path}'.", 3000)
                self._refresh_save_slot_list()
            except Exception as e:
                QMessageBox.critical(self, "Save Error", f"Could not save file:\n\n{e}")

    def _on_quick_heal(self):
        if not self.data:
            return
        full_heal_everything(self.data)
        self.tab_overview.load_data(self.data)
        self.tab_limbs.load_data(self.data)
        if self.tabs.currentIndex() == 3:
            self.tab_raw_json.load_data(self.data)
        self.status.showMessage("✚ Quick Full Heal applied to all vitals and limbs!", 3000)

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
                self.load_file(self.current_path)
                self.status.showMessage("Backup restored successfully.")
            else:
                QMessageBox.critical(self, "Error", "Failed to restore backup.")
