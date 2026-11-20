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
QFrame#dropBanner {
    background-color: #181b26;
    border: 1px solid #262938;
    border-radius: 6px;
    padding: 4px 10px;
}
QFrame#emptyCard {
    background-color: #141620;
    border: 1px solid #262938;
    border-radius: 8px;
}
QFrame#skeletonBar {
    background-color: #1c1f2e;
    border-radius: 4px;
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
QSlider {
    min-height: 24px;
    background: transparent;
}
QSlider::groove:horizontal {
    height: 4px;
    background: #2b3044;
    border-radius: 2px;
}
QSlider::sub-page:horizontal {
    background: #6366f1;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #818cf8;
    border: 2px solid #1c1f2e;
    width: 14px;
    height: 14px;
    margin: -6px 0;
    border-radius: 8px;
}
QSlider::handle:horizontal:hover {
    background: #a5b4fc;
    border-color: #312e81;
}
QLabel#sliderReadout {
    background-color: #1c1f2e;
    color: #f8fafc;
    border: 1px solid #32364d;
    border-radius: 5px;
    padding: 3px 6px;
    font-weight: 600;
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
QComboBox {
    combobox-popup: 0;
}
QComboBox:editable QLineEdit {
    background: transparent;
    border: none;
    padding: 0px 2px;
    min-height: 0px;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    border: none;
    border-left: 1px solid #2b2f44;
    width: 22px;
}
QComboBox QAbstractItemView, QListView#completerPopup {
    background-color: #1c1f2e;
    selection-background-color: #31354d;
    selection-color: #f8fafc;
    color: #f8fafc;
    border: 1px solid #32364d;
    border-radius: 6px;
    padding: 3px;
    outline: none;
}
QListView#completerPopup::item, QComboBox QAbstractItemView::item {
    padding: 4px 8px;
    border-radius: 4px;
}
QListView#completerPopup::item:selected, QComboBox QAbstractItemView::item:selected {
    background-color: #31354d;
    color: #ffffff;
}
QTableWidget, QTreeWidget, QListWidget {
    background-color: #151722;
    alternate-background-color: #191c28;
    gridline-color: #262938;
    border: 1px solid #282c3e;
    border-radius: 6px;
    selection-background-color: #373d5c;
    selection-color: #ffffff;
    outline: none;
}
QTreeWidget::item {
    padding: 3px 4px;
    border-bottom: 1px solid #1e2130;
}
QTreeWidget::item:selected {
    background-color: #373d5c;
    color: #ffffff;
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

LIGHT_STYLE = """
QMainWindow, QDialog {
    background-color: #e9eef5;
    color: #0f172a;
}
QWidget {
    color: #0f172a;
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
    background-color: #f4f7fb;
}
QFrame#dropBanner {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 4px 10px;
}
QFrame#emptyCard {
    background-color: #f8fafc;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
}
QFrame#skeletonBar {
    background-color: #e2e8f0;
    border-radius: 4px;
}
QGroupBox {
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    margin-top: 12px;
    padding: 14px 12px 10px 12px;
    font-weight: 600;
    color: #1d4ed8;
    background-color: #ffffff;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    top: 2px;
    padding: 0 6px;
    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #f4f7fb, stop:0.52 #f4f7fb, stop:0.53 #ffffff, stop:1 #ffffff);
    color: #1d4ed8;
}
QGroupBox QGroupBox::title {
    background-color: #ffffff;
}
QPushButton {
    background-color: #f8fafc;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #e2e8f0;
    border-color: #4f46e5;
}
QPushButton:pressed {
    background-color: #cbd5e1;
}
QPushButton:disabled {
    background-color: #f1f5f9;
    color: #94a3b8;
    border-color: #e2e8f0;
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
    background-color: #e2e8f0;
    color: #94a3b8;
    border-color: #cbd5e1;
}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #94a3b8;
    border-radius: 6px;
    padding: 4px 8px;
    min-height: 22px;
    selection-background-color: #4f46e5;
    selection-color: #ffffff;
}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border-color: #4f46e5;
    background-color: #ffffff;
}
QSpinBox[invalidInput="true"], QDoubleSpinBox[invalidInput="true"],
QSpinBox[invalidInput="true"]:focus, QDoubleSpinBox[invalidInput="true"]:focus {
    border: 1px solid #dc2626;
    background-color: #fee2e2;
}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {
    width: 0px;
    height: 0px;
    border: none;
    background: transparent;
}
QSlider {
    min-height: 24px;
    background: transparent;
}
QSlider::groove:horizontal {
    height: 4px;
    background: #cbd5e1;
    border-radius: 2px;
}
QSlider::sub-page:horizontal {
    background: #4f46e5;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #4f46e5;
    border: 2px solid #ffffff;
    width: 14px;
    height: 14px;
    margin: -6px 0;
    border-radius: 8px;
}
QSlider::handle:horizontal:hover {
    background: #6366f1;
}
QLabel#sliderReadout {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #94a3b8;
    border-radius: 5px;
    padding: 3px 6px;
    font-weight: 600;
}
QCheckBox {
    spacing: 8px;
    color: #0f172a;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #94a3b8;
    border-radius: 4px;
    background-color: #ffffff;
}
QCheckBox::indicator:hover {
    border-color: #4f46e5;
}
QCheckBox::indicator:checked {
    background-color: #4f46e5;
    border-color: #4338ca;
}
QComboBox {
    combobox-popup: 0;
}
QComboBox:editable QLineEdit {
    background: transparent;
    border: none;
    padding: 0px 2px;
    min-height: 0px;
    color: #0f172a;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    border: none;
    border-left: 1px solid #cbd5e1;
    width: 22px;
}
QComboBox QAbstractItemView, QListView#completerPopup {
    background-color: #ffffff;
    selection-background-color: #e0e7ff;
    selection-color: #1e1b4b;
    color: #0f172a;
    border: 1px solid #94a3b8;
    border-radius: 6px;
    padding: 3px;
    outline: none;
}
QListView#completerPopup::item, QComboBox QAbstractItemView::item {
    padding: 4px 8px;
    border-radius: 4px;
}
QListView#completerPopup::item:selected, QComboBox QAbstractItemView::item:selected {
    background-color: #e0e7ff;
    color: #1e1b4b;
}
QTableWidget, QTreeWidget, QListWidget {
    background-color: #ffffff;
    alternate-background-color: #f8fafc;
    gridline-color: #e2e8f0;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    selection-background-color: #e0e7ff;
    selection-color: #1e1b4b;
    outline: none;
}
QTreeWidget::item {
    padding: 3px 4px;
    border-bottom: 1px solid #e2e8f0;
}
QTreeWidget::item:selected {
    background-color: #e0e7ff;
    color: #1e1b4b;
}
QHeaderView::section {
    background-color: #e2e8f0;
    color: #334155;
    padding: 6px 8px;
    border: none;
    border-bottom: 1px solid #cbd5e1;
    font-weight: 600;
}
QPlainTextEdit {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    font-family: 'Consolas', 'Cascadia Code', monospace;
}
QTabWidget::pane {
    border: 1px solid #cbd5e1;
    border-top-left-radius: 0px;
    border-top-right-radius: 8px;
    border-bottom-left-radius: 8px;
    border-bottom-right-radius: 8px;
    background-color: #f4f7fb;
    top: -1px;
}
QToolTip {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #94a3b8;
    border-radius: 5px;
    padding: 5px 8px;
}
QTabBar::tab {
    background-color: #dde5f0;
    color: #475569;
    padding: 8px 18px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 4px;
    font-weight: 500;
}
QTabBar::tab:hover {
    color: #0f172a;
    background-color: #e8eef6;
}
QTabBar::tab:selected {
    background-color: #ffffff;
    color: #0f172a;
    font-weight: 600;
    border-bottom: 2px solid #4f46e5;
}
QStatusBar {
    background-color: #dde5f0;
    color: #475569;
    border-top: 1px solid #cbd5e1;
}
QScrollBar:vertical {
    background: #f1f5f9;
    width: 10px;
    border-radius: 5px;
}
QScrollBar::handle:vertical {
    background: #cbd5e1;
    border-radius: 5px;
    min-height: 20px;
}
QScrollBar::handle:vertical:hover {
    background: #94a3b8;
}
"""


def get_theme_style(theme: str) -> str:
    return LIGHT_STYLE if theme == "light" else DARK_STYLE


def get_theme_colors(theme: str) -> dict[str, str]:
    if theme == "light":
        return {
            "canvas": "#f4f7fb",
            "banner_bg": "#ffffff",
            "banner_bd": "#cbd5e1",
            "muted": "#475569",
            "heading": "#0f172a",
            "accent": "#4f46e5",
            "drop_bg": "#e0f2fe",
        }
    return {
        "canvas": "#141620",
        "banner_bg": "#181b26",
        "banner_bd": "#262938",
        "muted": "#94a3b8",
        "heading": "#f8fafc",
        "accent": "#818cf8",
        "drop_bg": "#1e293b",
    }
