import json
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPlainTextEdit,
    QTextEdit,
    QPushButton,
    QLineEdit,
    QLabel,
    QMessageBox,
    QListWidget,
    QListWidgetItem,
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont, QTextCursor, QTextCharFormat, QColor, QBrush

from core.json_lint import lint_save_json
from gui.widgets import enable_smooth_scrolling


class RawJsonTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = None
        self._lint_issues: list[dict] = []
        self._lint_timer = QTimer(self)
        self._lint_timer.setSingleShot(True)
        self._lint_timer.setInterval(250)
        self._lint_timer.timeout.connect(self.run_lint)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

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

        self.editor = QPlainTextEdit()
        font = QFont("Consolas", 10)
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.editor.setFont(font)
        self.editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.editor.textChanged.connect(lambda: self._lint_timer.start())
        enable_smooth_scrolling(self.editor)
        layout.addWidget(self.editor, 1)

        self.list_lint = QListWidget()
        self.list_lint.setMaximumHeight(110)
        self.list_lint.setVisible(False)
        self.list_lint.itemClicked.connect(self._on_lint_item_clicked)
        layout.addWidget(self.list_lint)

        self.lbl_status = QLabel("JSON ready.")
        layout.addWidget(self.lbl_status)

    def load_data(self, data: dict):
        self.data = data
        formatted = json.dumps(data, indent=2, ensure_ascii=False)
        self.editor.blockSignals(True)
        self.editor.setPlainText(formatted)
        self.editor.blockSignals(False)
        self.run_lint()

    def run_lint(self) -> list[dict]:
        text = self.editor.toPlainText()
        issues = lint_save_json(text)
        self._lint_issues = issues

        self.list_lint.clear()
        selections = []
        doc = self.editor.document()

        errors = [i for i in issues if i["level"] == "error"]
        warnings = [i for i in issues if i["level"] == "warning"]

        for iss in issues:
            line = max(1, iss.get("line", 1))
            col = max(1, iss.get("col", 1))
            lvl = iss["level"]
            prefix = "ERROR" if lvl == "error" else "WARN"
            li = QListWidgetItem(f"[{prefix}] Line {line}:{col} - {iss['message']}")
            li.setData(Qt.ItemDataRole.UserRole, (line, col))
            li.setForeground(QBrush(QColor("#f87171" if lvl == "error" else "#facc15")))
            self.list_lint.addItem(li)

            block = doc.findBlockByNumber(line - 1)
            if block.isValid():
                sel = QTextEdit.ExtraSelection()
                fmt = QTextCharFormat()
                fmt.setBackground(QColor(239, 68, 68, 45) if lvl == "error" else QColor(250, 204, 21, 30))
                fmt.setProperty(QTextCharFormat.Property.FullWidthSelection, True)
                sel.format = fmt
                cur = QTextCursor(block)
                cur.clearSelection()
                sel.cursor = cur
                selections.append(sel)

        self.editor.setExtraSelections(selections)
        self.list_lint.setVisible(bool(issues))
        self.btn_apply.setEnabled(len(errors) == 0)

        if errors:
            self.lbl_status.setText(f"Lint: {len(errors)} error(s), {len(warnings)} warning(s) - {errors[0]['message']}")
            self.lbl_status.setStyleSheet("color: #f87171; font-weight: 600;")
        elif warnings:
            self.lbl_status.setText(f"JSON syntax valid ({len(warnings)} warning(s)).")
            self.lbl_status.setStyleSheet("color: #facc15; font-weight: 600;")
        else:
            self.lbl_status.setText("Lint passed: valid save JSON (0 errors, 0 warnings).")
            self.lbl_status.setStyleSheet("color: #34d399; font-weight: 600;")
        return issues

    def _on_lint_item_clicked(self, item: QListWidgetItem):
        pos = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(pos, tuple):
            return
        line, col = pos
        block = self.editor.document().findBlockByNumber(max(0, line - 1))
        if block.isValid():
            cur = QTextCursor(block)
            cur.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.MoveAnchor, max(0, col - 1))
            self.editor.setTextCursor(cur)
            self.editor.setFocus()

    def apply_text_to_data(self) -> bool:
        issues = self.run_lint()
        errors = [i for i in issues if i["level"] == "error"]
        if errors:
            if self.isVisible():
                QMessageBox.critical(self, "JSON Lint Error", f"Cannot apply JSON with syntax/schema errors:\n\n{errors[0]['message']}")
            return False
        text = self.editor.toPlainText().strip()
        try:
            parsed = json.loads(text)
            if not isinstance(parsed, dict):
                raise ValueError("Root JSON must be an object (dictionary).")
            if self.data is not None:
                self.data.clear()
                self.data.update(parsed)
            self.lbl_status.setText("JSON valid. Data model updated.")
            self.lbl_status.setStyleSheet("color: #34d399; font-weight: 600;")
            return True
        except Exception as e:
            self.lbl_status.setText(f"Invalid JSON: {e}")
            self.lbl_status.setStyleSheet("color: #f87171; font-weight: 600;")
            if self.isVisible():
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
        doc = self.editor.document()

        found = doc.find(pattern, cursor)
        if found.isNull():
            # missed from cursor, wrap around from the top
            cursor.setPosition(0)
            found = doc.find(pattern, cursor)

        if not found.isNull():
            self.editor.setTextCursor(found)
        else:
            # TODO: use theme-aware semantic colors instead of hardcoded amber here
            self.lbl_status.setText(f"'{pattern}' not found.")
            self.lbl_status.setStyleSheet("color: #ff9800;")
