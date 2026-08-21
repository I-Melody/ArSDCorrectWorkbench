"""Application bootstrap: build QApplication, apply theme, show the main window."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from workbench import theme
from workbench.core.logger import get_logger
from workbench.core.settings import SettingsStore
from workbench.window import MainWindow


def _excepthook(exc_type: type, exc_value: BaseException, exc_tb) -> None:
    get_logger().exception("未捕获的异常", exc_info=(exc_type, exc_value, exc_tb))
    sys.__excepthook__(exc_type, exc_value, exc_tb)


def run() -> int:
    sys.excepthook = _excepthook

    app = QApplication(sys.argv)
    app.setApplicationName("SD纠错工作台")
    theme.apply_theme(app)

    store = SettingsStore()
    settings = store.load()
    logger = get_logger()
    logger.set_error_log_mode(settings.error_log_mode)

    logger.info("应用启动")

    window = MainWindow(store)
    window.show()
    exit_code = app.exec()
    logger.info(f"应用退出 (code={exit_code})")
    return exit_code
