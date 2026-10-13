import sys
import os
from PyQt6.QtWidgets import QApplication
from gui import MainWindow


def main():
    app = QApplication(sys.argv)
    window = MainWindow()

    # if a file path is passed as command line argument, open it immediately
    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        window.load_file(sys.argv[1])

    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
