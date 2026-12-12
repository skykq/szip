"""双击启动脚本，或执行 python -m app。"""

from __future__ import annotations

import traceback

from app.paths import error_log_path


def _report_startup_failure() -> None:
    text = traceback.format_exc()
    try:
        log = error_log_path()
        log.write_text(text, encoding="utf-8")
        detail = f"Szip 启动失败。\n详情已写入：\n{log}"
    except OSError:
        detail = "Szip 启动失败。\n" + text
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(0, detail, "Szip", 0x10)
    except Exception:
        print(text)


def main(extra_paths=None) -> None:
    try:
        from app.gui import run

        run(extra_paths)
    except Exception:
        _report_startup_failure()
        raise SystemExit(1)


if __name__ == "__main__":
    main()
