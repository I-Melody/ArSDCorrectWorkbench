"""Scraping engine: injects JS and persists page snapshots to disk."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QEventLoop
from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEngineScript
from PySide6.QtWebEngineWidgets import QWebEngineView

from app_paths import js_dir, snapshots_dir

_JS_DIR = js_dir()
DEFAULT_SNAPSHOT_DIR = snapshots_dir()


def _read_js(name: str) -> str:
    return (_JS_DIR / name).read_text(encoding="utf-8")


def install_network_hook(profile: QWebEngineProfile) -> None:
    """Inject the XHR/fetch hook into every document the profile loads."""
    script = QWebEngineScript()
    script.setName("network-hook")
    script.setSourceCode(_read_js("network-hook.js"))
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    script.setRunsOnSubFrames(False)
    profile.scripts().insert(script)


def _run_javascript(view: QWebEngineView, code: str) -> Any:
    loop = QEventLoop()
    result: dict[str, Any] = {}

    def on_done(value: Any) -> None:
        result["value"] = value
        loop.quit()

    view.page().runJavaScript(code, on_done)
    loop.exec()
    return result.get("value")


def clear_network(view: QWebEngineView) -> None:
    """Clear persisted network records for the current page session."""
    _run_javascript(
        view,
        'try{sessionStorage.removeItem("__capturedNetwork");}catch(e){}'
        "window.__capturedNetwork = [];",
    )


def scrape(view: QWebEngineView, output_dir: Path | None = None) -> Path:
    """Snapshot the current page and return the directory it was written to."""
    base = output_dir or DEFAULT_SNAPSHOT_DIR
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    destination = base / timestamp
    destination.mkdir(parents=True, exist_ok=True)

    raw = _run_javascript(view, _read_js("snapshot.js"))
    if not isinstance(raw, str):
        raise RuntimeError("页面快照脚本未返回数据（页面可能尚未加载）")

    data: dict[str, Any] = json.loads(raw)

    (destination / "page.html").write_text(data.get("html", ""), encoding="utf-8")
    (destination / "styles.css").write_text(data.get("css", ""), encoding="utf-8")
    (destination / "dom.json").write_text(
        json.dumps(data.get("dom", []), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (destination / "media.json").write_text(
        json.dumps(data.get("media", {}), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (destination / "network.json").write_text(
        json.dumps(data.get("network", []), ensure_ascii=False, indent=2), encoding="utf-8"
    )

    meta = {
        "timestamp": timestamp,
        "url": data.get("url", ""),
        "title": data.get("title", ""),
        "viewport": data.get("viewport"),
        "scroll": data.get("scroll"),
    }
    (destination / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    return destination
