"""Shared persistent QWebEngineProfile so login state survives restarts."""

from __future__ import annotations

from PySide6.QtWebEngineCore import QWebEngineProfile

_PROFILE_NAME = "workbench"

_profile: QWebEngineProfile | None = None


def get_profile() -> QWebEngineProfile:
    """Return the process-wide persistent profile (cookies kept on disk)."""
    global _profile
    if _profile is None:
        profile = QWebEngineProfile(_PROFILE_NAME)
        profile.setPersistentCookiesPolicy(
            QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies
        )
        _profile = profile
    return _profile
