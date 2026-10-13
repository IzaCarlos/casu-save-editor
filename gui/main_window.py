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
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QDragEnterEvent, QDropEvent

from core.constants import VERSION
from core.save_io import load_sv, save_sv, get_default_save_path, restore_backup, has_backup
from core.modifier import full_heal_everything
from gui.tab_overview import OverviewTab
from gui.tab_items import ItemsTab
from gui.tab_limbs import LimbsTab
from gui.tab_raw_json import RawJsonTab


DARK_STYLE = """
QMainWindow {
    background-color: #1e1e24;
    color: #e0e0e0;
}
QWidget {
    background-color: #1e1e24;
    color: #e0e0e0;
    font-family: 'Segoe UI', sans-serif;
    font-size: 13px;
}
QGroupBox {
    border: 1px solid #3d3d4a;
    border-radius: 6px;
    margin-top: 10px;
    padding-top: 12px;
    font-weight: bold;
    color: #82aaff;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
}
QPushButton {
    background-color: #2b2d3a;
    color: #ffffff;
    border: 1px solid #44475a;
    border-radius: 4px;
    padding: 6px 14px;
}
QPushButton:hover {
    background-color: #3b3e52;
    border-color: #6272a4;
}
QPushButton:pressed {
    background-color: #1d1e27;
}
QPushButton#saveBtn {
    background-color: #2e7d32;
    border-color: #388e3c;
    font-weight: bold;
}
QPushButton#saveBtn:hover {
    background-color: #388e3c;
}
QPushButton#healBtn {
    background-color: #00695c;
    border-color: #00897b;
    font-weight: bold;
}
QPushButton#healBtn:hover {
    background-color: #00897b;
}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: #282a36;
    color: #f8f8f2;
    border: 1px solid #44475a;
    border-radius: 4px;
    padding: 4px 6px;
}
QComboBox QAbstractItemView {
    background-color: #282a36;
    selection-background-color: #44475a;
    color: #f8f8f2;
}
QTableWidget {
    background-color: #21222c;
    gridline-color: #383a59;
    border: 1px solid #44475a;
    border-radius: 4px;
}
QHeaderView::section {
    background-color: #282a36;
    color: #f8f8f2;
    padding: 4px;
    border: 1px solid #44475a;
    font-weight: bold;
}
QPlainTextEdit {
    background-color: #191a21;
    color: #f8f8f2;
    border: 1px solid #44475a;
    border-radius: 4px;
}
QTabWidget::pane {
    border: 1px solid #44475a;
    border-radius: 4px;
    top: -1px;
}
QTabBar::tab {
    background-color: #282a36;
    color: #bd93f9;
    padding: 8px 16px;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
    margin-right: 2px;
}
QTabBar::tab:selected {
    background-color: #44475a;
    color: #ffffff;
    font-weight: bold;
}
QStatusBar {
    background-color: #191a21;
    color: #6272a4;
}
"""


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"Casualties Unknown - Save Editor v{VERSION}")
        self.resize(950, 750)
        self.setStyleSheet(DARK_STYLE)
        self.setAcceptDrops(True)

        self.current_path = None
        self.data = None
        self.last_tab_idx = 0

        self._init_ui()
        self._check_default_save()

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(10)

        # Top Control Header
        header = QHBoxLayout()

        self.btn_open = QPushButton("Open .sv File...")
        self.btn_open.clicked.connect(self._on_open_file)
        header.addWidget(self.btn_open)

        self.btn_load_active = QPushButton("Load Active Game Save")
        self.btn_load_active.clicked.connect(self._on_load_active)
        header.addWidget(self.btn_load_active)

        self.btn_save = QPushButton("Save (Overwrite)")
        self.btn_save.setObjectName("saveBtn")
        self.btn_save.setEnabled(False)
        self.btn_save.clicked.connect(self._on_save)
        header.addWidget(self.btn_save)

        self.btn_save_as = QPushButton("Save As...")
        self.btn_save_as.setEnabled(False)
        self.btn_save_as.clicked.connect(self._on_save_as)
        header.addWidget(self.btn_save_as)

        self.btn_quick_heal = QPushButton("Quick Full Heal")
        self.btn_quick_heal.setObjectName("healBtn")
        self.btn_quick_heal.setEnabled(False)
        self.btn_quick_heal.clicked.connect(self._on_quick_heal)
        header.addWidget(self.btn_quick_heal)

        self.btn_restore = QPushButton("Restore .bak")
        self.btn_restore.setEnabled(False)
        self.btn_restore.clicked.connect(self._on_restore_bak)
        header.addWidget(self.btn_restore)

        header.addStretch()
        main_layout.addLayout(header)

        # Drop Banner / Status Bar
        self.drop_frame = QFrame()
        self.drop_frame.setFrameShape(QFrame.Shape.StyledPanel)
        self.drop_frame.setStyleSheet("""
            QFrame {
                background-color: #252632;
                border: 2px dashed #6272a4;
                border-radius: 8px;
                padding: 10px;
            }
        """)
        drop_layout = QHBoxLayout(self.drop_frame)
        self.lbl_drop = QLabel("Drag & Drop any .sv file anywhere into this window to edit.")
        self.lbl_drop.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_drop.setStyleSheet("color: #8be9fd; font-size: 13px; font-weight: bold;")
        drop_layout.addWidget(self.lbl_drop)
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
        self.status.showMessage("Ready. Drop a .sv file or click 'Open .sv File...'.")

    def _check_default_save(self):
        default_path = get_default_save_path()
        if os.path.isfile(default_path):
            self.lbl_drop.setText(f"Active game save found! Drop any .sv file here, or click 'Load Active Game Save'.")

    # Drag & Drop Handlers
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.drop_frame.setStyleSheet("""
                QFrame {
                    background-color: #2d3748;
                    border: 2px dashed #50fa7b;
                    border-radius: 8px;
                    padding: 10px;
                }
            """)
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        self.drop_frame.setStyleSheet("""
            QFrame {
                background-color: #252632;
                border: 2px dashed #6272a4;
                border-radius: 8px;
                padding: 10px;
            }
        """)

    def dropEvent(self, event: QDropEvent):
        self.dragLeaveEvent(None)
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if os.path.isfile(path):
                self.load_file(path)
                event.acceptProposedAction()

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

            file_size_kb = os.path.getsize(path) / 1024.0
            self.lbl_drop.setText(f"Loaded: {os.path.basename(path)} ({file_size_kb:.1f} KB) - {path}")
            self.status.showMessage(f"Loaded '{path}' successfully.")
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
                # Revert selection if JSON is invalid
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
            self.status.showMessage(f"Saved successfully to '{self.current_path}' (backup .bak updated).")
            QMessageBox.information(
                self, "Save Successful", f"Saved successfully to:\n{self.current_path}\n\nA backup copy (.bak) was created."
            )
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
                self.status.showMessage(f"Saved as '{path}'.")
                QMessageBox.information(self, "Save Successful", f"Saved successfully to:\n{path}")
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
        self.status.showMessage("Quick Full Heal applied to all vitals and limbs!")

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
                QMessageBox.information(self, "Restored", "Backup restored successfully.")
            else:
                QMessageBox.critical(self, "Error", "Failed to restore backup.")
