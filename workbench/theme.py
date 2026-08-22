"""Dark theme: color tokens, palette, and global stylesheet."""

from __future__ import annotations

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

WINDOW_BG = "#1e2128"
SURFACE = "#262a33"
SURFACE_HOVER = "#2f3440"
BORDER = "#1e2128"
BORDER_SUBTLE = "#3a404b"
TEXT = "#e4e7ec"
TEXT_MUTED = "#9aa1ad"
ACCENT = "#4d9de0"
ACCENT_HOVER = "#6db3e8"
DANGER = "#e05c5c"

STYLESHEET = f"""
QWidget {{
    background-color: {WINDOW_BG};
    color: {TEXT};
    font-family: "Segoe UI", "Microsoft YaHei UI", "Noto Sans CJK SC", sans-serif;
    font-size: 13px;
}}

#centralRoot {{
    background-color: {WINDOW_BG};
    border: 1px solid {BORDER};
}}

/* Title bar */
#titleBar {{
    background-color: {WINDOW_BG};
}}
#titleLabel {{
    background: transparent;
    color: {TEXT_MUTED};
    font-size: 13px;
}}
#windowButton {{
    background: transparent;
    border: none;
    color: {TEXT_MUTED};
    font-size: 13px;
}}
#windowButton:hover {{
    background: {SURFACE_HOVER};
    color: {TEXT};
}}
#closeButton {{
    background: transparent;
    border: none;
    color: {TEXT_MUTED};
    font-size: 13px;
}}
#closeButton:hover {{
    background: {DANGER};
    color: #ffffff;
}}

/* Tabs */
QTabWidget::pane {{
    border: none;
    background-color: {SURFACE};
}}
QTabBar::tab {{
    background: transparent;
    color: {TEXT_MUTED};
    padding: 9px 22px;
    margin-right: 2px;
    border: none;
    border-bottom: 2px solid transparent;
}}
QTabBar::tab:hover {{
    color: {TEXT};
    background: {SURFACE_HOVER};
}}
QTabBar::tab:selected {{
    color: {ACCENT};
    border-bottom: 2px solid {ACCENT};
}}

/* Scrollbars */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {BORDER_SUBTLE};
    min-height: 24px;
    border-radius: 5px;
}}
QScrollBar::handle:vertical:hover {{
    background: {SURFACE_HOVER};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
}}
QScrollBar::handle:horizontal {{
    background: {BORDER_SUBTLE};
    min-width: 24px;
    border-radius: 5px;
}}
QScrollBar::handle:horizontal:hover {{
    background: {SURFACE_HOVER};
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: transparent;
}}

#placeholder {{
    color: {TEXT_MUTED};
    font-size: 16px;
}}

/* Workbench */
#contentTitle {{
    color: {TEXT};
    font-weight: 600;
}}
#contentText {{
    background: {SURFACE};
    color: {TEXT};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 4px;
    padding: 8px;
}}
#videoSurface {{
    background: #000000;
    color: {TEXT_MUTED};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 4px;
}}
#videoReservedCell {{
    background: {SURFACE};
    color: {TEXT_MUTED};
    border: 1px dashed {BORDER_SUBTLE};
    border-radius: 4px;
    padding: 10px;
}}
#answerFieldTitle {{
    color: {TEXT};
    font-weight: 600;
}}
#answerFieldHint {{
    color: {TEXT_MUTED};
}}
#workbenchEmpty {{
    color: {TEXT_MUTED};
    font-size: 15px;
}}
#workbenchStatus {{
    color: {TEXT_MUTED};
    padding: 4px 10px;
    border-top: 1px solid {BORDER};
    background: {WINDOW_BG};
}}
#workbenchTabs QTabBar::tab {{
    background: {SURFACE};
    color: {TEXT_MUTED};
    padding: 8px 16px;
    border: none;
    border-top: 2px solid transparent;
}}
#workbenchTabs QTabBar::tab:hover {{
    color: {TEXT};
    background: {SURFACE_HOVER};
}}
#workbenchTabs QTabBar::tab:selected {{
    color: {ACCENT};
    border-top: 2px solid {ACCENT};
}}
QTextEdit, QLineEdit {{
    background: {SURFACE};
    color: {TEXT};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 4px;
    padding: 6px;
}}

/* Radio / checkbox indicators */
QRadioButton, QCheckBox {{
    color: {TEXT};
    spacing: 6px;
}}
QRadioButton::indicator {{
    width: 14px;
    height: 14px;
    border-radius: 8px;
    border: 1px solid {BORDER_SUBTLE};
    background: {SURFACE};
}}
QRadioButton::indicator:checked {{
    background: {ACCENT};
    border: 1px solid {ACCENT};
}}
QCheckBox::indicator {{
    width: 14px;
    height: 14px;
    border-radius: 3px;
    border: 1px solid {BORDER_SUBTLE};
    background: {SURFACE};
}}
QCheckBox::indicator:checked {{
    background: {ACCENT};
    border: 1px solid {ACCENT};
}}

/* Save / submit action buttons */
#saveButton, #submitButton {{
    background: {ACCENT};
    color: #ffffff;
    border: none;
    border-radius: 4px;
    padding: 6px 18px;
    min-width: 76px;
}}
#saveButton:hover, #submitButton:hover {{
    background: {ACCENT_HOVER};
}}
#saveButton:disabled, #submitButton:disabled {{
    background: {SURFACE_HOVER};
    color: {TEXT_MUTED};
}}
#saveButton[error="true"], #submitButton[error="true"] {{
    background: {DANGER};
    color: #ffffff;
}}
#actionMessage {{
    color: {TEXT_MUTED};
}}
#actionMessage[error="true"] {{
    color: {DANGER};
}}

#browserStatus {{
    color: {TEXT_MUTED};
    padding: 4px 10px;
    background: {WINDOW_BG};
    border-top: 1px solid {BORDER};
}}
#videoHint {{
    background: transparent;
    color: {TEXT_MUTED};
    font-size: 14px;
}}
"""


def _build_palette() -> QPalette:
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(WINDOW_BG))
    palette.setColor(QPalette.ColorRole.Base, QColor(WINDOW_BG))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Text, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Button, QColor(SURFACE))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(TEXT))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(ACCENT))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(TEXT_MUTED))
    return palette


def apply_theme(app: QApplication) -> None:
    app.setPalette(_build_palette())
    app.setStyleSheet(STYLESHEET)
