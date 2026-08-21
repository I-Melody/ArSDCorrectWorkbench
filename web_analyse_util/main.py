"""Entry point for the page-scraping tool."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from web_analyse_util.browser import BrowserWindow


def main() -> int:
    app = QApplication(sys.argv)
    window = BrowserWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
