import sys
import os
from PyQt6.QtWidgets import QApplication
from gui import MainWindow
from gui.widgets import get_app_icon


def main(upload_only: bool | None = None):
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    flags = {a.lower() for a in sys.argv[1:] if a.startswith("-")}
    if upload_only is None:
        upload_only = ("--upload-only" in flags) or ("--hosted" in flags) or (os.environ.get("CASU_UPLOAD_ONLY") == "1")

    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("casu.save.editor")
        except Exception:
            pass

    app = QApplication(sys.argv)
    if os.name != "nt" and hasattr(app, "setDesktopFileName"):
        app.setDesktopFileName("casu-save-editor")
    app.setStyle("Fusion")
    app_icon = get_app_icon()
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)
    window = MainWindow(upload_only=upload_only)

    if args and os.path.isfile(args[0]):
        window.load_file(args[0])

    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
