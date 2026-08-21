# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置（onedir 单目录模式）。

产物结构（便于增量更新）：
    dist/SDCorrectWorkbench/
        SDCorrectWorkbench.exe    # 引导器 + 业务代码（PYZ）→ 仅替换此文件即可更新代码
        _internal/               # Python 运行时 + PySide6/Qt + 数据文件
            web_analyse_util/js/ # JS 注入脚本

构建方式（Windows，需 Python 3.14 + PyInstaller）：
    python -m pip install pyinstaller
    python -m PyInstaller --clean --noconfirm SDCorrectWorkbench.spec
"""

# 显式声明 Qt 模块，避免 try/except 内动态导入被遗漏。
# QtWebEngine / QtMultimedia 的插件与资源由 PyInstaller 的 PySide6 hook 自动收集。
hiddenimports = [
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtNetwork",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineCore",
]

a = Analysis(
    ["launcher.py"],
    pathex=["."],
    binaries=[],
    datas=[
        ("web_analyse_util/js", "web_analyse_util/js"),
    ],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SDCorrectWorkbench",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="SDCorrectWorkbench",
)
