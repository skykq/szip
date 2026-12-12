import zipfile
from pathlib import Path

root = Path(__file__).resolve().parent.parent
source = root / "dist" / "szip"
target = root / "build" / "payload.zip"
notices = (
    "LICENSE",
    "LICENSE-zstd.txt",
    "NOTICE.txt",
    "THIRD-PARTY-NOTICES.txt",
    "USAGE.txt",
)
with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
    for path in source.rglob("*"):
        if path.is_file():
            archive.write(path, path.relative_to(source).as_posix())
    for name in notices:
        path = root / name
        if path.is_file():
            archive.write(path, name)
print(target.stat().st_size)
