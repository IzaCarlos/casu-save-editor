import sys
import os
from PyQt6.QtWidgets import QApplication
from gui import MainWindow


def main(upload_only: bool | None = None):
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    flags = {a.lower() for a in sys.argv[1:] if a.startswith("-")}
    if upload_only is None:
        upload_only = ("--upload-only" in flags) or ("--hosted" in flags) or (os.environ.get("CASU_UPLOAD_ONLY") == "1")

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = MainWindow(upload_only=upload_only)

    if args and os.path.isfile(args[0]):
        window.load_file(args[0])

    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
