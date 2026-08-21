"""打包入口脚本：供 PyInstaller 使用（等价于 ``python -m workbench``）。"""

from workbench.app import run

if __name__ == "__main__":
    raise SystemExit(run())
