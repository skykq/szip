"""安装之后，设置和错误日志放在用户目录，不写进程序目录。"""

from __future__ import annotations

import os
from pathlib import Path


def user_data_dir() -> Path:
    root = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or str(Path.home())
    path = Path(root) / "Szip"
    path.mkdir(parents=True, exist_ok=True)
    return path


def settings_path() -> Path:
    return user_data_dir() / "settings.json"


def error_log_path() -> Path:
    return user_data_dir() / "error.log"
