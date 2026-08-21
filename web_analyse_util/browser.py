"""Browser window: the scrape tool's UI shell."""

from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from web_analyse_util import scraper


class BrowserWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("页面抓取工具")
        self.resize(1280, 900)

        self.view = QWebEngineView(self)
        scraper.install_network_hook(self.view.page().profile())

        self.url_bar = QLineEdit(self)
        self.url_bar.setPlaceholderText("输入网址后回车…")
        self.url_bar.returnPressed.connect(self._navigate)

        back_button = QPushButton("←", self)
        back_button.setToolTip("后退")
        back_button.clicked.connect(self.view.back)

        forward_button = QPushButton("→", self)
        forward_button.setToolTip("前进")
        forward_button.clicked.connect(self.view.forward)

        reload_button = QPushButton("↻", self)
        reload_button.setToolTip("刷新")
        reload_button.clicked.connect(self.view.reload)

        clear_button = QPushButton("清空记录", self)
        clear_button.setToolTip("清空已捕获的网络请求记录")
        clear_button.clicked.connect(self._clear_network)

        scrape_button = QPushButton("抓取", self)
        scrape_button.clicked.connect(self._scrape)

        toolbar = QWidget(self)
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(6, 6, 6, 6)
        toolbar_layout.setSpacing(4)
        toolbar_layout.addWidget(back_button)
        toolbar_layout.addWidget(forward_button)
        toolbar_layout.addWidget(reload_button)
        toolbar_layout.addWidget(self.url_bar, 1)
        toolbar_layout.addWidget(clear_button)
        toolbar_layout.addWidget(scrape_button)

        central = QWidget(self)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(toolbar)
        layout.addWidget(self.view, 1)
        self.setCentralWidget(central)

        self.setStatusBar(QStatusBar(self))

        self.view.urlChanged.connect(self._on_url_changed)
        self.view.loadProgress.connect(self._on_load_progress)
        self.view.loadFinished.connect(self._on_load_finished)

        self.view.setUrl(QUrl("about:blank"))

    def _navigate(self) -> None:
        text = self.url_bar.text().strip()
        if not text:
            return
        if "://" not in text:
            text = "https://" + text
        self.view.setUrl(QUrl(text))

    def _on_url_changed(self, url: QUrl) -> None:
        self.url_bar.setText(url.toString())

    def _on_load_progress(self, progress: int) -> None:
        self.statusBar().showMessage(f"加载中… {progress}%")

    def _on_load_finished(self, ok: bool) -> None:
        self.statusBar().showMessage("加载完成" if ok else "加载失败", 5000)

    def _scrape(self) -> None:
        try:
            destination = scraper.scrape(self.view)
            self.statusBar().showMessage(f"已保存到: {destination}", 15000)
        except Exception as exc:
            self.statusBar().showMessage(f"抓取失败: {exc}", 15000)
