"""Synchronous JS bridge for the embedded browser (QWebEngineView)."""

from __future__ import annotations

import json
import time
from typing import Any
from urllib.parse import quote

from PySide6.QtCore import QEventLoop, QThread
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView

from workbench.core.logger import get_logger

_POLL_INTERVAL_MS = 50

_busy = False


def is_busy() -> bool:
    """True while a bridge request is in flight (used to avoid re-entrant calls)."""
    return _busy


class LoggingWebPage(QWebEnginePage):
    """QWebEnginePage that routes JS console errors into the app logger."""

    def javaScriptConsoleMessage(self, level, message: str, line: int, source_id: str) -> None:  # noqa: N802 (Qt override)
        numeric = getattr(level, "value", level)
        error_level = QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel.value
        if numeric >= error_level:
            get_logger().error(f"[页面JS错误] {message} ({source_id}:{line})")


def run_javascript(view: QWebEngineView, code: str) -> Any:
    loop = QEventLoop()
    result: dict[str, Any] = {}

    def on_done(value: Any) -> None:
        result["value"] = value
        loop.quit()

    view.page().runJavaScript(code, on_done)
    loop.exec()
    return result.get("value")


def fetch_json(view: QWebEngineView, url: str, timeout_ms: int = 30000) -> dict:
    """Fetch a URL in the page context (same-origin cookies) and return parsed JSON.

    Uses a result variable polled from the renderer instead of relying on
    ``runJavaScript``'s promise return value, which is unreliable in QtWebEngine.
    """
    starter = _fetch_starter(url, method="GET", timeout_ms=timeout_ms)
    return _run_and_wait(view, starter, timeout_ms)


def post_json(
    view: QWebEngineView,
    url: str,
    payload: dict,
    headers: dict[str, str] | None = None,
    timeout_ms: int = 30000,
) -> dict:
    """POST a JSON body in the page context and return the parsed JSON response."""
    merged_headers = {"Content-Type": "application/json"}
    if headers:
        merged_headers.update(headers)
    starter = _fetch_starter(
        url,
        method="POST",
        body=json.dumps(payload, ensure_ascii=False),
        headers=merged_headers,
        timeout_ms=timeout_ms,
    )
    return _run_and_wait(view, starter, timeout_ms)


def post_form(
    view: QWebEngineView,
    url: str,
    payload: dict,
    timeout_ms: int = 30000,
) -> dict:
    """POST a form-encoded body in the page context and return the parsed JSON response."""
    body = "&".join(f"{quote(str(k))}={quote(str(v))}" for k, v in payload.items())
    starter = _fetch_starter(
        url,
        method="POST",
        body=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout_ms=timeout_ms,
    )
    return _run_and_wait(view, starter, timeout_ms)


def _fetch_starter(
    url: str,
    method: str,
    body: str | None = None,
    headers: dict[str, str] | None = None,
    timeout_ms: int = 30000,
) -> str:
    body_js = json.dumps(body)
    headers_js = json.dumps(headers or {})
    options = (
        "{method:" + json.dumps(method)
        + ",credentials:'include',headers:" + headers_js
    )
    if body is not None:
        options += ",body:" + body_js
    options += "}"
    return (
        "(function(){"
        "  window.__workbenchResult = null;"
        "  try {"
        f"    fetch({json.dumps(url)}, {options})"
        "      .then(function(r){ if (!r.ok) { throw new Error('HTTP ' + r.status); } return r.json(); })"
        "      .then(function(d){"
        "        if (d && d.code !== undefined && d.code !== 0) { throw new Error('code ' + d.code + (d.message ? (': ' + d.message) : '')); }"
        "        window.__workbenchResult = JSON.stringify(d);"
        "      })"
        "      .catch(function(e){ window.__workbenchResult = JSON.stringify({__error: String(e)}); });"
        "  } catch (e) { window.__workbenchResult = JSON.stringify({__error: String(e)}); }"
        "})()"
    )


def _run_and_wait(view: QWebEngineView, starter: str, timeout_ms: int) -> dict:
    global _busy
    _busy = True
    try:
        run_javascript(view, starter)

        deadline = time.monotonic() + timeout_ms / 1000.0
        while True:
            raw = run_javascript(view, "window.__workbenchResult")
            if raw:
                break
            if time.monotonic() >= deadline:
                raise RuntimeError("请求超时")
            QThread.msleep(_POLL_INTERVAL_MS)

        data = json.loads(raw)
        if isinstance(data, dict) and "__error" in data:
            raise RuntimeError(data["__error"])
        return data
    finally:
        _busy = False
