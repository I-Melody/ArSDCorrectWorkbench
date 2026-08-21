"""Shared persistent QWebEngineProfile so login state survives restarts."""

from __future__ import annotations

from PySide6.QtWebEngineCore import QWebEngineProfile

from app_paths import data_dir

_PROFILE_NAME = "workbench"

_profile: QWebEngineProfile | None = None


def get_profile() -> QWebEngineProfile:
    """Return the process-wide persistent profile (cookies kept on disk).

    The storage/cache paths are pinned to a stable per-user directory so the
    login cookie survives restarts regardless of the application name or the
    PyInstaller frozen environment (which can otherwise resolve the default
    path to a non-persistent location).
    """
    global _profile
    if _profile is None:
        profile = QWebEngineProfile(_PROFILE_NAME)

        storage = data_dir() / "webengine"
        storage.mkdir(parents=True, exist_ok=True)
        profile.setPersistentStoragePath(str(storage))

        cache = data_dir() / "webengine_cache"
        cache.mkdir(parents=True, exist_ok=True)
        profile.setCachePath(str(cache))

        profile.setPersistentCookiesPolicy(
            QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies
        )
        _profile = profile
    return _profile
