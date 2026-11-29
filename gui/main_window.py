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
    QSizePolicy,
)
from PyQt6.QtCore import Qt, QEvent, QTimer, QVariantAnimation, QEasingCurve, QElapsedTimer
from PyQt6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent, QKeySequence, QShortcut, QColor, QPainter, QCursor

from core.constants import VERSION, DEFAULT_PREFS, get_biome_layer_info, safe_int, safe_bool
from core.item_meta import get_orphaned_indices
from core.save_io import load_sv, save_sv, load_sv_bytes, dump_sv_bytes, get_default_save_path, restore_backup, has_backup
from core.modifier import full_heal_everything
from core.config import list_saves, get_save_directory, set_save_directory, get_preferences
from gui.tab_overview import OverviewTab
from gui.tab_items import ItemsTab
from gui.items_orphans import format_orphan_summary
from gui.tab_limbs import LimbsTab
from gui.tab_run import RunTab
from gui.tab_raw_json import RawJsonTab
from gui.themes import get_theme_style, get_theme_colors
from gui.settings_dialog import SettingsDialog
from gui.widgets import NoWheelComboBox, apply_input_mode_to_widget, confirm_dialog, get_layer_icon, get_app_icon


class _TabVeilOverlay(QWidget):
    # theme-matched veil fade over tabs (QGraphicsOpacityEffect jittered on nested tables)

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self._alpha = 0
        self._color = QColor("#141620")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(12)
        self._timer.timeout.connect(self._tick)
        self.hide()

    def start(self, hex_color: str):
        parent = self.parentWidget()
        if parent is None:
            return
        self._color = QColor(hex_color)
        self.setGeometry(parent.rect())
        self.raise_()
        self._alpha = 145
        self._clock.start()
        self.show()
        self.update()
        self._timer.start()

    def _tick(self):
        t = min(1.0, self._clock.elapsed() / 135.0)
        eased = 1.0 - (1.0 - t) ** 3
        self._alpha = max(0, round(145 * (1.0 - eased)))
        self.update()
        if t >= 1.0:
            self._timer.stop()
            self.hide()

    def paintEvent(self, event):
        if self._alpha <= 0:
            return
        p = QPainter(self)
        c = QColor(self._color)
        c.setAlpha(self._alpha)
        p.fillRect(self.rect(), c)
        p.end()


class MainWindow(QMainWindow):
    def __init__(self, upload_only: bool = False):
        super().__init__()
        self.upload_only = bool(upload_only)
        app = QApplication.instance()
        if app is not None and (app.style() is None or app.style().objectName().lower() != "fusion"):
            app.setStyle("Fusion")
        app_icon = get_app_icon()
        if not app_icon.isNull():
            self.setWindowIcon(app_icon)
            if app is not None and app.windowIcon().isNull():
                app.setWindowIcon(app_icon)
        self.setWindowTitle(f"Casualties Unknown - Save Editor v{VERSION}")
        self.resize(1200, 800)
        self._prefs = dict(DEFAULT_PREFS) if self.upload_only else get_preferences()
        self._applied_theme: str | None = None
        self._applied_input_mode: str = self._prefs.get("input_mode", DEFAULT_PREFS["input_mode"])
        self.setAcceptDrops(True)

        self.current_path = None
        self.data = None
        self._saved_snapshot = ""
        self.last_tab_idx = 0
        self._saves_cache = []
        self._drag_highlighted = False
        self._drop_inline: bool | None = None

        self._init_ui()
        self._disable_child_drops()
        self._tab_veil = _TabVeilOverlay(self.tabs.findChild(QStackedWidget) or self.tabs)
        self._init_shortcuts()
        self.apply_preferences(self._prefs)
        self._update_drop_banner_placement()
        if not self.upload_only:
            self._refresh_save_slot_list()

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(14, 12, 14, 12)
        main_layout.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(8)

        self.lbl_save_slot = QLabel("Save Slot:")
        header.addWidget(self.lbl_save_slot)
        self.combo_save_slot = NoWheelComboBox()
        self.combo_save_slot.setMinimumWidth(180)
        self.combo_save_slot.currentIndexChanged.connect(self._on_save_slot_selected)
        header.addWidget(self.combo_save_slot)

        self.btn_save_dir = QPushButton("Saves Folder...")
        self.btn_save_dir.setToolTip("Configure game save folder path (QoL mod or custom directory)")
        self.btn_save_dir.clicked.connect(self._on_choose_save_dir)
        header.addWidget(self.btn_save_dir)

        self.btn_open = QPushButton("Upload .sv..." if self.upload_only else "Open File...")
        self.btn_open.setToolTip("Select a .sv save file (Ctrl+O)")
        self.btn_open.clicked.connect(self._on_open_file)
        header.addWidget(self.btn_open)

        self.btn_load_active = QPushButton("Load Active")
        self.btn_load_active.setVisible(False)
        self.btn_load_active.clicked.connect(self._on_load_active)
        header.addWidget(self.btn_load_active)

        self._header_spacer = QWidget()
        self._header_spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        header.addWidget(self._header_spacer, 1)
        self._header_layout = header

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

        self.btn_save_as = QPushButton("Export .sv..." if self.upload_only else "Save As...")
        self.btn_save_as.setEnabled(False)
        self.btn_save_as.setToolTip("Export to a new .sv file (Ctrl+Shift+S)")
        self.btn_save_as.clicked.connect(self._on_save_as)
        header.addWidget(self.btn_save_as)

        self.btn_restore = QPushButton("Restore .bak")
        self.btn_restore.setEnabled(False)
        self.btn_restore.setToolTip("Revert current file to its .bak copy")
        self.btn_restore.clicked.connect(self._on_restore_bak)
        header.addWidget(self.btn_restore)

        self.btn_settings = QPushButton("Settings...")
        self.btn_settings.setToolTip("Configure theme, slider/spinbox inputs, and editor preferences (Ctrl+,)")
        self.btn_settings.clicked.connect(self._on_open_settings)
        header.addWidget(self.btn_settings)

        if self.upload_only:
            for w in (self.lbl_save_slot, self.combo_save_slot, self.btn_save_dir, self.btn_save, self.btn_restore):
                w.setVisible(False)

        main_layout.addLayout(header)

        self.drop_frame = QFrame()
        self.drop_frame.setObjectName("dropBanner")
        self.drop_frame.setMinimumWidth(0)
        self.drop_frame.setMinimumHeight(30)
        self.drop_frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.drop_frame.setToolTip("Drag and drop any .sv save file anywhere in this window.")
        self._restore_drop_banner()
        drop_layout = QHBoxLayout(self.drop_frame)
        drop_layout.setContentsMargins(6, 2, 6, 2)
        drop_layout.setSpacing(8)

        self.lbl_drop = QLabel(
            "Drop a .sv file here, or click Upload .sv..." if self.upload_only else "Drop any .sv file here, or select a save slot."
        )
        self.lbl_drop.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.lbl_drop.setStyleSheet("color: #94a3b8; font-weight: 500;")
        drop_layout.addWidget(self.lbl_drop, 1)

        self.lbl_file_meta = QLabel("No file loaded")
        self.lbl_file_meta.setStyleSheet("color: #64748b; font-weight: 600;")
        drop_layout.addWidget(self.lbl_file_meta)

        self.lbl_layer_icon = QLabel()
        self.lbl_layer_icon.setFixedSize(18, 18)
        self.lbl_layer_icon.setVisible(False)
        drop_layout.addWidget(self.lbl_layer_icon)

        self.lbl_chipped_meta = QLabel()
        self.lbl_chipped_meta.setStyleSheet("color: #64748b; font-weight: 600;")
        self.lbl_chipped_meta.setVisible(False)
        drop_layout.addWidget(self.lbl_chipped_meta)

        self._drop_row_host = QWidget()
        drop_host_lay = QVBoxLayout(self._drop_row_host)
        drop_host_lay.setContentsMargins(0, 0, 0, 0)
        drop_host_lay.addWidget(self.drop_frame)
        main_layout.addWidget(self._drop_row_host)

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
        self.status.showMessage(
            "No save loaded. Upload or drop a .sv file."
            if self.upload_only
            else "No save loaded. Select a save slot or open a .sv file."
        )

    def _build_empty_state(self) -> QWidget:
        wrapper = QFrame()
        wrapper.setObjectName("emptyCard")
        outer = QVBoxLayout(wrapper)
        outer.setContentsMargins(40, 40, 40, 40)
        outer.setSpacing(18)
        outer.addStretch(1)

        self.lbl_empty_title = QLabel("No Save File Loaded")
        self.lbl_empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_empty_title.setStyleSheet("font-size: 18px; font-weight: 600;")
        outer.addWidget(self.lbl_empty_title)

        self.lbl_empty_sub = QLabel(
            "Upload or drop a .sv save file anywhere in this window to start editing."
            if self.upload_only
            else "Select a detected save slot from the top bar, browse for a .sv file, or drop a save file anywhere in this window."
        )
        self.lbl_empty_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_empty_sub.setWordWrap(True)
        self.lbl_empty_sub.setStyleSheet("color: #94a3b8; font-size: 13px;")
        outer.addWidget(self.lbl_empty_sub)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        if self.upload_only:
            self.btn_big_upload = QPushButton("Upload .sv Save File...")
            self.btn_big_upload.setMinimumHeight(54)
            self.btn_big_upload.setMinimumWidth(280)
            self.btn_big_upload.setStyleSheet(
                "QPushButton { background-color: #0d9488; border: 1px solid #14b8a6; color: #ffffff; "
                "font-size: 15px; font-weight: 600; border-radius: 8px; padding: 10px 24px; }"
                "QPushButton:hover { background-color: #14b8a6; }"
            )
            self.btn_big_upload.clicked.connect(self._on_open_file)
            btn_row.addWidget(self.btn_big_upload)
        else:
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
        QShortcut(QKeySequence("Ctrl+,"), self, self._on_open_settings)

    def apply_preferences(self, prefs: dict | None = None):
        self._prefs = prefs or get_preferences()
        theme = self._prefs.get("theme", "dark")
        if theme != self._applied_theme:
            self._applied_theme = theme
            self.setStyleSheet(get_theme_style(theme))
            self._restore_drop_banner()
        colors = get_theme_colors(theme)
        if hasattr(self, "lbl_empty_title"):
            self.lbl_empty_title.setStyleSheet(f"font-size: 18px; font-weight: 600; color: {colors['heading']};")
        if hasattr(self, "lbl_empty_sub"):
            self.lbl_empty_sub.setStyleSheet(f"color: {colors['muted']}; font-size: 13px;")
        if hasattr(self, "lbl_drop"):
            self.lbl_drop.setStyleSheet(f"color: {colors['muted']}; font-weight: 500;")
        if hasattr(self, "lbl_file_meta") and self.data:
            self.lbl_file_meta.setStyleSheet(f"color: {colors['accent']}; font-weight: 600;")
        if hasattr(self, "lbl_chipped_meta") and self.data:
            self.lbl_chipped_meta.setStyleSheet(f"color: {colors['accent']}; font-weight: 600;")
        mode = self._prefs.get("input_mode", "spinbox")
        if mode != self._applied_input_mode:
            self._applied_input_mode = mode
            apply_input_mode_to_widget(self, mode)
        if hasattr(self, "tab_limbs"):
            self.tab_limbs.set_show_all_fields(bool(self._prefs.get("show_all_limb_fields", False)))

    def _on_open_settings(self):
        dlg = SettingsDialog(
            self,
            on_applied=self.apply_preferences,
            upload_only=self.upload_only,
            persist=not self.upload_only,
            prefs=self._prefs,
        )
        dlg.exec()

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
        start_dir = curr_dir if os.path.isdir(curr_dir) else os.path.expanduser("~")
        chosen = QFileDialog.getExistingDirectory(self, "Choose Casualties Unknown Save Folder", start_dir)
        if chosen and os.path.isdir(chosen):
            set_save_directory(chosen)
            self._refresh_save_slot_list()
            self.status.showMessage(f"Saves folder set to: {chosen}")

    def _disable_child_drops(self):
        from PyQt6.QtWidgets import QLineEdit, QPlainTextEdit
        for w in self.findChildren((QLineEdit, QPlainTextEdit)):
            w.setAcceptDrops(False)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            if not self._drag_highlighted:
                self._drag_highlighted = True
                colors = get_theme_colors(self._prefs.get("theme", "dark"))
                self.drop_frame.setStyleSheet(f"""
                    QFrame#dropBanner {{
                        background-color: {colors['drop_bg']};
                        border: 1px dashed #10b981;
                        border-radius: 6px;
                        padding: 4px 10px;
                    }}
                """)
        else:
            event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        if self.rect().contains(self.mapFromGlobal(QCursor.pos())):
            return
        self._drag_highlighted = False
        self._restore_drop_banner()

    def dropEvent(self, event: QDropEvent):
        self._drag_highlighted = False
        self._restore_drop_banner()
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if os.path.isfile(path):
                self.load_file(path)
                event.acceptProposedAction()

    def showEvent(self, event):
        super().showEvent(event)
        self._update_drop_banner_placement()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_drop_banner_placement()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            QTimer.singleShot(0, self._update_drop_banner_placement)

    def _update_drop_banner_placement(self):
        want_inline = self.width() >= 1360
        if want_inline == self._drop_inline:
            return
        self._drop_inline = want_inline
        if want_inline:
            self._drop_row_host.layout().removeWidget(self.drop_frame)
            self._drop_row_host.setVisible(False)
            self._header_spacer.setVisible(False)
            # Ignored horizontally while inline so banner text can't lock header minimum width >= 1360
            self.drop_frame.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            insert_idx = max(0, self._header_layout.indexOf(self.btn_quick_heal))
            self._header_layout.insertWidget(insert_idx, self.drop_frame, 1)
            self.drop_frame.setMaximumWidth(16777215)
        else:
            self._header_layout.removeWidget(self.drop_frame)
            self.drop_frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            self._drop_row_host.layout().addWidget(self.drop_frame)
            self._header_spacer.setVisible(True)
            self._drop_row_host.setVisible(True)

    def _restore_drop_banner(self):
        colors = get_theme_colors(self._prefs.get("theme", "dark"))
        self.drop_frame.setStyleSheet(f"""
            QFrame#dropBanner {{
                background-color: {colors['banner_bg']};
                border: 1px solid {colors['banner_bd']};
                border-radius: 6px;
                padding: 4px 10px;
            }}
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

    def _apply_loaded_data(self, data: dict, display_name: str, byte_size: int | None = None, file_path: str | None = None):
        self.data = data
        self.current_path = file_path
        self._saved_snapshot = json.dumps(self.data, sort_keys=True)

        self.tab_overview.load_data(self.data)
        self.tab_items.load_data(self.data)
        self.tab_limbs.load_data(self.data)
        self.tab_run.load_data(self.data, force=True)
        self.tab_raw_json.load_data(self.data)

        self.content_stack.setCurrentIndex(1)
        self._animate_fade(self.content_stack)

        self.btn_save.setEnabled(bool(file_path) and not self.upload_only)
        self.btn_save_as.setEnabled(True)
        self.btn_quick_heal.setEnabled(True)
        self.btn_restore.setEnabled(bool(file_path) and not self.upload_only and has_backup(file_path))

        items_cnt = len(self.data.get("items") or [])
        limbs_cnt = len(self.data.get("limbs") or [])
        biome_idx = safe_int(self.data.get("biome"), 0)
        layer_name, layer_icon_file = get_biome_layer_info(biome_idx)

        unchipped = (biome_idx == 11)
        for entry in self.data.get("runSettings") or []:
            if isinstance(entry, dict) and entry.get("Item1") == "unchipped":
                unchipped = safe_bool(entry.get("Item2"), False)
                break
        is_chipped = not unchipped

        if byte_size is not None:
            self.lbl_drop.setText(f"{display_name} ({byte_size / 1024.0:.1f} KB)")
        else:
            self.lbl_drop.setText(display_name)
        self.lbl_file_meta.setText(f"{items_cnt} items | {limbs_cnt} limbs | Layer {layer_name}")
        self.lbl_file_meta.setStyleSheet("color: #818cf8; font-weight: 600;")
        pm_layer = get_layer_icon(layer_icon_file).pixmap(18, 18) if layer_icon_file else None
        if pm_layer is not None and not pm_layer.isNull():
            self.lbl_layer_icon.setPixmap(pm_layer)
            self.lbl_layer_icon.setVisible(True)
        else:
            self.lbl_layer_icon.clear()
            self.lbl_layer_icon.setVisible(False)
        self.lbl_chipped_meta.setText(f"| Chipped: {is_chipped}")
        self.lbl_chipped_meta.setStyleSheet("color: #818cf8; font-weight: 600;")
        self.lbl_chipped_meta.setVisible(True)
        self.status.showMessage(f"Loaded '{file_path or display_name}' successfully.")

        if not self.upload_only:
            self._refresh_save_slot_list()

    def load_file(self, path: str, skip_confirm: bool = False):
        if not skip_confirm and not self._confirm_discard_or_save("loading another save"):
            return
        try:
            data = load_sv(path)
            size = os.path.getsize(path)
            self._apply_loaded_data(
                data,
                os.path.basename(path),
                byte_size=size,
                file_path=None if self.upload_only else path,
            )
        except Exception as e:
            QMessageBox.critical(self, "Failed to Load Save", f"Could not decompress or parse save file:\n\n{e}")

    def load_bytes(self, raw_bytes: bytes, label: str = "uploaded.sv", skip_confirm: bool = False):
        if not skip_confirm and not self._confirm_discard_or_save("loading another save"):
            return
        try:
            data = load_sv_bytes(raw_bytes)
            self._apply_loaded_data(data, label, byte_size=len(raw_bytes), file_path=None)
        except Exception as e:
            QMessageBox.critical(self, "Failed to Load Save", f"Could not decompress or parse save file:\n\n{e}")

    def export_bytes(self) -> bytes | None:
        if not self.data:
            return None
        if not self._sync_current_tab_data():
            return None
        if not self._check_save_orphan_blocker():
            return None
        return dump_sv_bytes(self.data)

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

    def _animate_fade(self, widget: QWidget | None, direction: int = 0):
        if widget is None or not widget.isVisible():
            return
        if not self._prefs.get("tab_animations", True):
            return
        colors = get_theme_colors(self._prefs.get("theme", "dark"))
        if widget is self.content_stack:
            return
        if hasattr(self, "_tab_veil") and self._tab_veil is not None:
            self._tab_veil.start(colors["canvas"])

    def _animate_save_banner(self):
        colors = get_theme_colors(self._prefs.get("theme", "dark"))
        anim = QVariantAnimation(self.drop_frame)
        anim.setDuration(900)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        c_start_bg = QColor("#064e3b")
        c_end_bg = QColor(colors["banner_bg"])
        c_start_bd = QColor("#10b981")
        c_end_bd = QColor(colors["banner_bd"])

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
            self, "Open Casualties Unknown Save File", "", "Save Files (*.sv);;All Files (*)"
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

    def _check_save_orphan_blocker(self) -> bool:
        # block writing broken inventories until orphans are re-homed or deleted
        orphans = get_orphaned_indices((self.data or {}).get("items") or [])
        if not orphans:
            return True

        summary = format_orphan_summary(self.data, orphans)
        self.status.showMessage(f"Save blocked: {len(orphans)} orphaned item(s) must be fixed first.", 5000)
        if self.isVisible():
            msg = QMessageBox(self)
            msg.setIcon(QMessageBox.Icon.Warning)
            msg.setWindowTitle("Save Blocked: Orphaned Items")
            msg.setText(
                f"Cannot save while {len(orphans)} item(s) have invalid slots or missing containers:\n\n"
                f"{summary}\n\nFix or delete these orphaned items first."
            )
            btn_fix = msg.addButton("Open Fix Orphans...", QMessageBox.ButtonRole.AcceptRole)
            msg.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
            msg.exec()
            if msg.clickedButton() == btn_fix:
                self.tabs.setCurrentIndex(1)
                self.tab_items.load_data(self.data)
                self.tab_items._on_fix_orphans()
        return False

    def _on_save(self):
        if self.upload_only or not self.current_path:
            self._on_save_as()
            return
        if not self.data:
            return

        if not self._sync_current_tab_data():
            return
        if not self._check_save_orphan_blocker():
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
        if not self._check_save_orphan_blocker():
            return

        path, _ = QFileDialog.getSaveFileName(
            self, "Save .sv As", self.current_path or "save.sv", "Save Files (*.sv);;All Files (*)"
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
            if not confirm_dialog(
                self,
                "Quick Heal",
                "Restore full health, blood, vitals, and heal all 15 limbs?",
            ):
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
