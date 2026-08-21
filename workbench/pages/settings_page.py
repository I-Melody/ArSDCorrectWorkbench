"""设置 tab: application settings form.

UI only — reads/writes toggles via :class:`SettingsStore` and notifies
subscribers through ``settings_changed``; action buttons (page snapshot / error
log save / cache clear) delegate to the composition root via signals.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from workbench.core.settings import AppSettings, SettingsStore


class SettingsPage(QWidget):
    settings_changed = Signal(object)  # AppSettings
    snapshot_requested = Signal()
    save_error_log_requested = Signal()
    clear_cache_requested = Signal()

    def __init__(self, store: SettingsStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._store = store
        self._settings = store.load()

        self._offline_check = QCheckBox("显示「离线加载」按钮", self)
        self._offline_check.setToolTip("控制浏览器页是否显示「从快照加载」按钮")
        self._offline_check.setChecked(self._settings.show_offline_button)
        self._offline_check.toggled.connect(self._on_any_changed)

        self._snapshot_button = QPushButton("保存页面快照", self)
        self._snapshot_button.setToolTip("整合 web_analyse_util 快照功能，保存当前页面快照")
        self._snapshot_button.clicked.connect(self.snapshot_requested)

        self._save_log_button = QPushButton("保存错误日志", self)
        self._save_log_button.setToolTip("将错误日志写入文件")
        self._save_log_button.clicked.connect(self.save_error_log_requested)

        self._log_mode_check = QCheckBox("开启错误日志模式", self)
        self._log_mode_check.setToolTip("详细的错误日志模式")
        self._log_mode_check.setChecked(self._settings.error_log_mode)
        self._log_mode_check.toggled.connect(self._on_any_changed)

        self._cache_size_spin = QSpinBox(self)
        self._cache_size_spin.setRange(1, 64)
        self._cache_size_spin.setSuffix(" GB")
        self._cache_size_spin.setToolTip("视频本地缓存的大小上限，超出后自动清理最久未用的视频")
        self._cache_size_spin.setValue(self._settings.cache_max_gb)
        self._cache_size_spin.valueChanged.connect(self._on_any_changed)

        cache_size_row = QWidget(self)
        cache_size_layout = QHBoxLayout(cache_size_row)
        cache_size_layout.setContentsMargins(0, 0, 0, 0)
        cache_size_layout.setSpacing(8)
        cache_size_layout.addWidget(QLabel("缓存大小上限", cache_size_row))
        cache_size_layout.addWidget(self._cache_size_spin)
        cache_size_layout.addStretch(1)

        self._clear_cache_button = QPushButton("清空缓存", self)
        self._clear_cache_button.setToolTip("删除所有已缓存的视频与波形文件")
        self._clear_cache_button.clicked.connect(self.clear_cache_requested)

        self._status = QLabel("", self)
        self._status.setObjectName("settingsStatus")
        self._status.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(6)

        layout.addWidget(self._section_label("通用"))
        layout.addWidget(self._offline_check)
        layout.addWidget(self._snapshot_button)
        layout.addWidget(self._section_label("错误日志"))
        layout.addWidget(self._save_log_button)
        layout.addWidget(self._log_mode_check)
        layout.addWidget(self._section_label("缓存"))
        layout.addWidget(cache_size_row)
        layout.addWidget(self._clear_cache_button)
        layout.addWidget(self._status)
        layout.addStretch(1)

    def _section_label(self, text: str) -> QLabel:
        label = QLabel(text, self)
        label.setObjectName("settingsSection")
        return label

    def _collect(self) -> AppSettings:
        return AppSettings(
            show_offline_button=self._offline_check.isChecked(),
            error_log_mode=self._log_mode_check.isChecked(),
            cache_max_gb=self._cache_size_spin.value(),
        )

    def _on_any_changed(self, *_args) -> None:
        self._settings = self._collect()
        self._store.save(self._settings)
        self.settings_changed.emit(self._settings)

    def show_status(self, message: str) -> None:
        self._status.setText(message)
