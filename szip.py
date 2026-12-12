"""供安装包启动的入口。"""

from __future__ import annotations

import sys


def _health_check() -> int:
    import os
    import traceback
    from pathlib import Path

    report = Path(os.environ.get("TEMP", ".")) / "szip-health.txt"
    try:
        from app.engine import ZSTD_VERSION
        import tkinter
        import tkinterdnd2

        report.write_text(f"ok {ZSTD_VERSION} tk {tkinter.TkVersion} dnd {tkinterdnd2.__file__}", encoding="utf-8")
        return 0
    except Exception:
        report.write_text(traceback.format_exc(), encoding="utf-8")
        return 1


if __name__ == "__main__":
    if "--health" in sys.argv:
        raise SystemExit(_health_check())

    from app.__main__ import main

    paths = [item for item in sys.argv[1:] if item and not item.startswith("-")]
    main(paths)
