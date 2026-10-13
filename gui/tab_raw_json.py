import json
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPlainTextEdit,
    QPushButton,
    QLineEdit,
    QLabel,
    QMessageBox,
)
from PyQt6.QtGui import QFont, QTextCursor, QTextCharFormat, QColor


class RawJsonTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = None
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        # Toolbar
        bar = QHBoxLayout()

        bar.addWidget(QLabel("Find:"))
        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("Search JSON...")
        self.txt_search.returnPressed.connect(self._find_next)
        bar.addWidget(self.txt_search)

        self.btn_find = QPushButton("Find Next")
        self.btn_find.clicked.connect(self._find_next)
        bar.addWidget(self.btn_find)

        self.btn_format = QPushButton("Prettify (Indent 2)")
        self.btn_format.clicked.connect(self._format_json)
        bar.addWidget(self.btn_format)

        self.btn_compact = QPushButton("Minify")
        self.btn_compact.clicked.connect(self._compact_json)
        bar.addWidget(self.btn_compact)

        self.btn_apply = QPushButton("Apply JSON Changes")
        self.btn_apply.setStyleSheet("font-weight: bold; padding: 4px 10px;")
        self.btn_apply.clicked.connect(self.apply_text_to_data)
        bar.addWidget(self.btn_apply)

        layout.addLayout(bar)

        # Editor
        self.editor = QPlainTextEdit()
        font = QFont("Consolas", 10)
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.editor.setFont(font)
        self.editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        layout.addWidget(self.editor)

        # Status
        self.lbl_status = QLabel("JSON ready.")
        layout.addWidget(self.lbl_status)

    def load_data(self, data: dict):
        self.data = data
        formatted = json.dumps(data, indent=2, ensure_ascii=False)
        self.editor.setPlainText(formatted)
        self.lbl_status.setText("Loaded JSON from data model.")
        self.lbl_status.setStyleSheet("color: #4CAF50;")

    def apply_text_to_data(self) -> bool:
        text = self.editor.toPlainText().strip()
        try:
            parsed = json.loads(text)
            if not isinstance(parsed, dict):
                raise ValueError("Root JSON must be an object (dictionary).")
            if self.data is not None:
                self.data.clear()
                self.data.update(parsed)
            self.lbl_status.setText("JSON syntax valid. Data model updated!")
            self.lbl_status.setStyleSheet("color: #4CAF50; font-weight: bold;")
            return True
        except Exception as e:
            self.lbl_status.setText(f"Invalid JSON: {e}")
            self.lbl_status.setStyleSheet("color: #f44336; font-weight: bold;")
            QMessageBox.critical(self, "JSON Syntax Error", f"Failed to parse JSON:\n\n{e}")
            return False

    def _format_json(self):
        text = self.editor.toPlainText().strip()
        try:
            parsed = json.loads(text)
            self.editor.setPlainText(json.dumps(parsed, indent=2, ensure_ascii=False))
            self.lbl_status.setText("Formatted JSON.")
            self.lbl_status.setStyleSheet("color: #4CAF50;")
        except Exception as e:
            self.lbl_status.setText(f"Format error: {e}")
            self.lbl_status.setStyleSheet("color: #f44336;")

    def _compact_json(self):
        text = self.editor.toPlainText().strip()
        try:
            parsed = json.loads(text)
            self.editor.setPlainText(json.dumps(parsed, separators=(",", ":"), ensure_ascii=False))
            self.lbl_status.setText("Minified JSON.")
            self.lbl_status.setStyleSheet("color: #4CAF50;")
        except Exception as e:
            self.lbl_status.setText(f"Minify error: {e}")
            self.lbl_status.setStyleSheet("color: #f44336;")

    def _find_next(self):
        pattern = self.txt_search.text()
        if not pattern:
            return

        cursor = self.editor.textCursor()
        document = self.editor.document()

        found = document.find(pattern, cursor)
        if found.isNull():
            # wrap around to start
            cursor.setPosition(0)
            found = document.find(pattern, cursor)

        if not found.isNull():
            self.editor.setTextCursor(found)
        else:
            self.lbl_status.setText(f"'{pattern}' not found.")
            self.lbl_status.setStyleSheet("color: #ff9800;")
