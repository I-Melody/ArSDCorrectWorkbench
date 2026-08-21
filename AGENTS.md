# AGENTS.md

## What this is
Windows desktop data-annotation workbench (Python) for "SD纠错" (video speaker-diarization
correction) on skyvendorise.com (login required). A page holds repeated "题包" (task
packages); the app re-displays them in a custom PySide6 UI and maps annotations back via the
platform's REST save/commit API.

Two packages in this repo:
- `web_analyse_util/` — DONE. Scrape tool that snapshots the rendered page (HTML/CSS/DOM/
  XHR-fetch, no screenshots) into `web_analyse_util/snapshots/<timestamp>/`.
- `workbench/` — IN PROGRESS. The main app. Currently only a frameless dark-window/tab
  skeleton; `workbench/pages/*` are placeholders. Business logic is next, driven by
  `FEATURES.md` — read it first (reverse-engineered 题包 schema + read/save/commit API).

## Stack & environment (non-obvious)
- Only `python3` is on PATH — there is no `python` command.
- Python is 3.14.4. PySide6 6.11.2 ships `abi3` wheels, so it installs on the very new
  interpreter — do not downgrade Python to get PySide6.
- Dependencies pinned in `requirements.txt` (currently only PySide6). The project `venv/` is
  already created; if absent, recreate: `python3 -m venv venv && venv/bin/pip install -r
  requirements.txt`.
- `venv/` is the only valid env. A stale `.venv/` also exists (Windows venv, Python 3.10.9,
  `home=D:\Program\Python3.10.9`) — do NOT use it.
- Both packages use absolute imports and must be run as modules from the repo root:
  `venv/bin/python -m web_analyse_util.main` (scrape tool) and `venv/bin/python -m workbench`
  (main app). Running `python <pkg>/<file>.py` fails.
- Dev host is WSL2 with WSLg (`DISPLAY=:0`). Qt GUI needs system libs that may be missing
  on a fresh WSL — install `libnspr4 libnss3 libasound2t64 libxkbfile1 libxcb-cursor0
  libxcb-icccm4 libxcb-util1 libxcb-image0 libxcb-keysyms1 libxcb-render-util0
  libxcb-shape0 libxcb-xkb1 libxkbcommon-x11-0` (use `libasound2t64`, not `libasound2`).
  Video playback additionally needs `libpulse0` (QtMultimedia links libpulse at import;
  QtWebEngine lacks H.264 codecs, so video uses QMediaPlayer).
- No GPU: QWebEngine prints harmless libEGL/ZINK warnings and falls back to software
  rendering — ignore them.
- Browser/automation is QWebEngineView (embedded Chromium). Login state lives in the
  embedded profile, so do not build separate cookie/session handling.

## Development workflow — follow this order (steps 1–2 done)
1. `web_analyse_util/` scrape tool: a QWebEngineView browser with a "抓取" button that
   snapshots the current page (rendered HTML, CSS, DOM layout, and XHR/fetch network
   data — no screenshots) into `web_analyse_util/snapshots/<timestamp>/`.
2. Feature identification: recorded in `FEATURES.md` — 题包 schema, DOM structure, and
   read/save/commit API endpoints, reverse-engineered from the snapshots.
3. Main app = the `workbench/` package, driven by `FEATURES.md` (next; so far only a
   frameless window/tab skeleton with placeholder pages).

## Conventions
- **Mandatory design standard**: all code must follow high cohesion / low coupling and
  current best practices. Keep UI and logic in separate modules; each module owns a
  single responsibility with minimal dependencies on others.
- Main-app boundaries: parser / 题包 model / renderer (custom UI) / writer (map back).
- Scrape-tool boundaries: `browser.py` (UI only) / `scraper.py` (JS injection + file save)
  / separate JS files (`snapshot.js` for DOM walk, `network-hook.js` injected at
  DocumentCreation to wrap XHR/fetch). The network hook is main-frame only
  (`setRunsOnSubFrames(False)`), so iframe-initiated XHR/fetch is not captured.
- All page interaction goes through `page.runJavaScript()`. Read/write both use the platform
  REST API, not DOM form-filling: read `GET .../subTask/{id}/data`, save answers
  `POST .../subTask/{id}/data`, finalize `POST .../subTask/{id}/commit`.
- The 题包 schema is JSON, not hardcoded: `GET /api/v1/label/tasks/getLabelTaskInfo` →
  `scheme.answerList` / `contentList` (fieldId, componentName, options, condition). Parse it
  rather than assuming the 7 fields. `FEATURES.md` has the full mapping and the read-vs-write
  `markResult` difference (read pads `null`; write omits them).

## Quality gates
- `.opencode` ships an `opencode-auto-qcgates` plugin exposing `/test-baseline
  init|eval|update` and `/regression-check [status]`; route quality questions through
  these instead of ad-hoc checks.
- No source control is initialized yet, so test-baselining falls back to the working
  directory for `testing-protocol.md` / `testing-baseline.xml`.
