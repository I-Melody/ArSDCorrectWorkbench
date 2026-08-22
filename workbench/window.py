"""Main window: frameless dark window with dynamically addable tabs."""

from __future__ import annotations

import sys
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import (
    QMainWindow,
    QMessageBox,
    QSizeGrip,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from web_analyse_util import scraper
from workbench import bridge, writer
from workbench.core import loader, snapshot_loader
from workbench.core.logger import get_logger
from workbench.core.settings import AppSettings, SettingsStore
from workbench.media_cache import get_video_cache
from workbench.pages.browser_page import BrowserPage
from workbench.pages.settings_page import SettingsPage
from workbench.pages.workbench_page import WorkbenchPage
from workbench.session import get_session_manager
from workbench.titlebar import TitleBar


class MainWindow(QMainWindow):
    def __init__(self, store: SettingsStore) -> None:
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setWindowTitle("SD纠错工作台")
        self.resize(1280, 800)
        self.setMinimumSize(960, 640)

        self._title_bar = TitleBar("SD纠错工作台", self)
        self._title_bar.minimized.connect(self.showMinimized)
        self._title_bar.maximized.connect(self._toggle_maximized)
        self._title_bar.closed.connect(self.close)

        self._tabs = QTabWidget(self)
        self._tabs.setObjectName("mainTabs")
        self._tabs.setDocumentMode(True)
        self._tabs.setMovable(True)
        self._tabs.setTabsClosable(False)

        central = QWidget(self)
        central.setObjectName("centralRoot")
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._title_bar)
        layout.addWidget(self._tabs, 1)
        self.setCentralWidget(central)

        self._size_grip = QSizeGrip(self)
        self._size_grip.raise_()

        self._logger = get_logger()
        self._settings_store = store
        self._settings = store.load()
        self._base_url = ""

        self._browser_page = BrowserPage()
        scraper.install_network_hook(self._browser_page.view.page().profile())
        self._browser_page.load_snapshot_requested.connect(self._load_snapshot)
        self._browser_page.parse_requested.connect(self._parse)
        self._browser_page.parse_by_id_requested.connect(self._parse_by_id)
        self._settings_page = SettingsPage(self._settings_store)
        self._settings_page.settings_changed.connect(self._on_settings_changed)
        self._settings_page.snapshot_requested.connect(self._save_snapshot)
        self._settings_page.save_error_log_requested.connect(self._save_error_log)
        self._settings_page.clear_cache_requested.connect(self._clear_cache)

        self._workbench_page = WorkbenchPage()
        self._workbench_page.save_all_requested.connect(self._save_all)
        self._workbench_page.submit_all_requested.connect(self._submit_all)

        self.add_tab("浏览器", self._browser_page)
        self.add_tab("工作台", self._workbench_page)
        self.add_tab("设置", self._settings_page)
        self._tabs.setCurrentIndex(0)  # 默认停留在「浏览器」页

        self._apply_settings()

    def _on_settings_changed(self, settings: AppSettings) -> None:
        self._settings = settings
        self._logger.info(
            f"设置变更: 错误日志模式={'开启' if settings.error_log_mode else '关闭'}"
        )
        self._apply_settings()

    def _apply_settings(self) -> None:
        self._browser_page.set_offline_button_visible(
            self._settings.show_offline_button
        )
        self._logger.set_error_log_mode(self._settings.error_log_mode)
        get_video_cache().set_max_bytes(self._settings.cache_max_gb * 1024**3)

    def _clear_cache(self) -> None:
        try:
            removed = get_video_cache().clear()
            self._logger.info(f"清空视频缓存: {removed} 个文件")
            self._settings_page.show_status(f"已清空缓存（{removed} 个文件）")
        except Exception as exc:
            self._logger.exception("清空缓存失败", exc_info=sys.exc_info())
            self._settings_page.show_status(f"清空缓存失败: {exc}")

    def _save_snapshot(self) -> None:
        try:
            destination = scraper.scrape(self._browser_page.view)
            self._logger.info(f"保存页面快照: {destination}")
            self._settings_page.show_status(f"已保存快照: {destination}")
        except Exception as exc:
            self._logger.exception("保存页面快照失败", exc_info=sys.exc_info())
            self._settings_page.show_status(f"保存快照失败: {exc}")

    def _load_snapshot(self) -> None:
        try:
            scheme, packs = snapshot_loader.load_latest()
            self._base_url = snapshot_loader.latest_origin()
            get_session_manager().configure(self._browser_page.view, self._base_url)
            self._workbench_page.set_items(scheme, packs)
            self._tabs.setCurrentWidget(self._workbench_page)
            self._logger.info(f"从快照加载: {len(packs)} 个题包")
        except Exception as exc:
            self._logger.exception("从快照加载失败", exc_info=sys.exc_info())
            self._browser_page.show_status(f"加载快照失败: {exc}")

    def _parse(self, url: str) -> None:
        try:
            subtask_id = loader.extract_subtask_id(url)
            if not subtask_id:
                self._browser_page.show_status("无法识别任务（URL 缺少 subTaskId）")
                return
            self._parse_subtask(subtask_id, loader.extract_origin(url))
        except Exception as exc:
            self._logger.exception("解析失败", exc_info=sys.exc_info())
            self._browser_page.show_status(f"解析失败: {exc}")

    def _parse_by_id(self, _task_id: str, subtask_id: str) -> None:
        try:
            subtask_id = subtask_id.strip()
            if not subtask_id:
                self._browser_page.show_status("请输入子任务 ID")
                return
            origin = loader.extract_origin(self._browser_page.current_url())
            if not origin:
                self._browser_page.show_status("请先在浏览器登录平台，再使用 ID 解析")
                return
            self._parse_subtask(subtask_id, origin)
        except Exception as exc:
            self._logger.exception("ID 解析失败", exc_info=sys.exc_info())
            self._browser_page.show_status(f"ID 解析失败: {exc}")

    def _parse_subtask(self, subtask_id: str, origin: str) -> None:
        data = bridge.fetch_json(
            self._browser_page.view, origin + loader.build_data_url(subtask_id)
        )
        scheme, packs = loader.parse_subtask_data(data.get("data") or {})
        if not packs:
            self._browser_page.show_status("未解析到题包数据")
            return
        self._base_url = origin
        get_session_manager().configure(self._browser_page.view, origin)
        self._workbench_page.set_items(scheme, packs)
        self._tabs.setCurrentWidget(self._workbench_page)
        self._browser_page.navigate(loader.TASKS_URL)
        self._logger.info(f"解析任务 {subtask_id}: {len(packs)} 个题包")

    def _save_all(self) -> None:
        page = self._workbench_page
        page.set_saving(True)
        try:
            count = self._persist_all()
            page.set_saving(False)
            if count:
                stamp = datetime.now().strftime("%H:%M:%S")
                message = f"已保存 {count} 个题目（{stamp}）"
            else:
                message = "没有可保存的题目"
            page.show_action_message(message)
            page.show_status(message)
        except Exception as exc:
            self._logger.exception("保存答案失败", exc_info=sys.exc_info())
            page.set_saving(False, error=True)
            message = f"保存失败: {exc}"
            page.show_action_message(message, error=True)
            page.show_status(message)
            self._show_error("保存失败", str(exc))

    def _submit_all(self) -> None:
        page = self._workbench_page
        page.set_submitting(True)
        try:
            count = self._persist_all()
            packs = self._workbench_page.packs()
            if not packs:
                page.set_submitting(False)
                page.show_status("没有可提交的题目")
                return
            writer.commit_task(self._browser_page.view, self._base_url, packs[0])
            self._logger.info(f"提交任务 {packs[0].subtask_id or packs[0].data_id}")
            page.set_submitting(False)
            stamp = datetime.now().strftime("%H:%M:%S")
            message = f"已保存 {count} 个题目并提交（{stamp}）"
            page.show_action_message(message)
            page.show_status(message)
        except Exception as exc:
            self._logger.exception("提交任务失败", exc_info=sys.exc_info())
            page.set_submitting(False, error=True)
            message = f"提交失败: {exc}"
            page.show_action_message(message, error=True)
            page.show_status(message)
            self._show_error("提交失败", str(exc))

    def _persist_all(self) -> int:
        """Save every 题目's current edits; returns the number of saved items."""
        scheme = self._workbench_page.scheme
        items = self._workbench_page.all_items()
        if scheme is None or not items:
            return 0
        saved = 0
        for pack, answers in items:
            try:
                mark_result = writer.save_answer(
                    self._browser_page.view, self._base_url, scheme, pack, answers
                )
            except Exception as exc:
                raise RuntimeError(
                    f"第 {saved + 1}/{len(items)} 个题目保存失败"
                    f"（已保存 {saved} 个）: {exc}"
                ) from exc
            pack.answers = {entry["title"]: entry["value"] for entry in mark_result}
            saved += 1
        self._logger.info(f"保存全部题目: {len(items)} 个")
        return saved

    def _show_error(self, title: str, message: str) -> None:
        QMessageBox.critical(self, title, message)

    def _save_error_log(self) -> None:
        try:
            destination = self._logger.save_error_log()
            self._logger.info(f"保存错误日志: {destination}")
            if self._logger.error_count == 0:
                self._settings_page.show_status(
                    f"已保存错误日志（本次运行无错误/异常）: {destination}"
                )
            else:
                self._settings_page.show_status(f"已保存错误日志: {destination}")
        except Exception as exc:
            self._logger.exception("保存错误日志失败", exc_info=sys.exc_info())
            self._settings_page.show_status(f"保存错误日志失败: {exc}")

    def _toggle_maximized(self) -> None:
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()
        self._title_bar.set_maximized_state(self.isMaximized())

    def add_tab(self, title: str, widget: QWidget) -> int:
        index = self._tabs.addTab(widget, title)
        self._tabs.setCurrentIndex(index)
        return index

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        grip = self._size_grip
        grip.move(self.width() - grip.width(), self.height() - grip.height())
        grip.raise_()
