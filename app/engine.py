"""压缩和解压。

单个文件保存为 .sz。多个文件或文件夹打成一个包后再保存为 .sz。
"""

from __future__ import annotations

import os
import tarfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, Sequence

import zstandard as zstd

from app.i18n import t

ZSTD_VERSION = ".".join(str(part) for part in zstd.ZSTD_VERSION)
_MAGIC = b"\x28\xb5\x2f\xfd"
_CHUNK = 1024 * 1024
Progress = Callable[[int, int], None]


class ArchiveError(Exception):
    """用户能直接看懂的失败原因。"""


class Cancelled(Exception):
    """用户取消了当前任务。"""


@dataclass
class Result:
    action: str
    input_bytes: int
    output_bytes: int
    elapsed: float
    output_path: Path
    file_count: int

    @property
    def speed_bps(self) -> float:
        amount = self.output_bytes if self.action == "decompress" else self.input_bytes
        if self.elapsed <= 0:
            return 0.0
        return amount / self.elapsed


def format_bytes(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(value)} {unit}"
            return f"{value:.2f} {unit}"
        value /= 1024
    return f"{size} B"


def format_speed(bps: float) -> str:
    mb = bps / (1024 * 1024)
    if mb >= 100:
        return f"{mb:.0f} MB/s"
    if mb >= 10:
        return f"{mb:.1f} MB/s"
    return f"{mb:.2f} MB/s"


def level_caption(level: int) -> str:
    if level <= 1:
        return t("level_fast")
    if level <= 3:
        return t("level_balanced")
    if level <= 6:
        return t("level_high")
    return t("level_max")


def is_archive_name(path: Path) -> bool:
    name = path.name.lower()
    return (
        name.endswith(".sz")
        or name.endswith(".tar.zst")
        or name.endswith(".tzst")
        or name.endswith(".zst")
    )


def is_zstd_name(path: Path) -> bool:
    return is_archive_name(path)


def _payload_is_tar(path: Path) -> bool:
    try:
        decompressor = zstd.ZstdDecompressor()
        with path.open("rb") as handle:
            with decompressor.stream_reader(handle) as decoded:
                head = decoded.read(512)
    except (OSError, zstd.ZstdError):
        return False
    return len(head) >= 262 and head[257:262] == b"ustar"


def is_tar_archive_name(path: Path) -> bool:
    name = path.name.lower()
    if name.endswith(".tar.zst") or name.endswith(".tzst"):
        return True
    if name.endswith(".sz"):
        return _payload_is_tar(path)
    return False


def has_zstd_magic(path: Path) -> bool:
    try:
        with path.open("rb") as handle:
            return handle.read(4) == _MAGIC
    except OSError:
        return False


def suggest_filename(paths: Sequence[Path]) -> str:
    if not paths:
        return ""
    if len(paths) == 1 and paths[0].is_file():
        return paths[0].name + ".sz"
    return paths[0].name + ".sz"


def resolve_output_dir(paths: Sequence[Path], output_dir: Optional[Path]) -> Path:
    if output_dir is not None:
        return output_dir
    if not paths:
        raise ArchiveError(t("err_need_items"))
    return paths[0].parent


def compress(
    paths: Sequence[Path],
    dest: Path,
    level: int,
    progress: Progress,
    cancel: threading.Event,
) -> Result:
    sources = _existing_sources(paths)
    if not 1 <= int(level) <= 22:
        raise ArchiveError(t("err_level"))
    if dest.exists() and dest.is_dir():
        raise ArchiveError(t("err_dest_dir"))
    _reject_dest_inside_sources(dest, sources)

    started = time.perf_counter()
    total, file_count = _measure(sources, cancel)
    progress(0, total)
    tmp = dest.parent / (dest.name + ".partial")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if tmp.exists():
        tmp.unlink()

    try:
        if len(sources) == 1 and sources[0].is_file():
            _compress_file(sources[0], tmp, int(level), total, progress, cancel)
        else:
            _compress_tar(sources, tmp, int(level), total, progress, cancel)
        os.replace(tmp, dest)
    except Cancelled:
        _remove_quiet(tmp)
        raise
    except ArchiveError:
        _remove_quiet(tmp)
        raise
    except Exception:
        _remove_quiet(tmp)
        raise

    elapsed = time.perf_counter() - started
    progress(total, total)
    return Result(
        action="compress",
        input_bytes=total,
        output_bytes=dest.stat().st_size,
        elapsed=elapsed,
        output_path=dest,
        file_count=file_count,
    )


def decompress(
    paths: Sequence[Path],
    output_dir: Path,
    progress: Progress,
    cancel: threading.Event,
) -> Result:
    sources = _existing_sources(paths)
    for source in sources:
        if not is_zstd_name(source):
            raise ArchiveError(t("err_not_archive", name=source.name))
        if not has_zstd_magic(source):
            raise ArchiveError(t("err_bad_magic", name=source.name))

    output_dir.mkdir(parents=True, exist_ok=True)
    grand = sum(source.stat().st_size for source in sources)
    started = time.perf_counter()
    progress(0, grand)
    produced = 0
    file_count = 0
    cursor = 0
    last_output = output_dir

    for source in sources:
        _check(cancel)
        size = source.stat().st_size

        def one_progress(done: int, _total: int, base: int = cursor) -> None:
            progress(min(grand, base + done), grand)

        if is_tar_archive_name(source):
            count, produced_one = _decompress_tar(
                source, output_dir, one_progress, cancel
            )
            file_count += count
            produced += produced_one
            last_output = output_dir
        else:
            target = _plain_target(source, output_dir)
            written = _decompress_file(source, target, one_progress, cancel)
            file_count += 1
            produced += written
            last_output = target
        cursor += size
        progress(min(grand, cursor), grand)

    elapsed = time.perf_counter() - started
    return Result(
        action="decompress",
        input_bytes=grand,
        output_bytes=produced,
        elapsed=elapsed,
        output_path=last_output if len(sources) == 1 else output_dir,
        file_count=file_count,
    )


def _existing_sources(paths: Sequence[Path]) -> list[Path]:
    if not paths:
        raise ArchiveError(t("err_need_items"))
    sources: list[Path] = []
    for raw in paths:
        path = Path(raw)
        if not path.exists():
            raise ArchiveError(t("err_missing", name=path))
        sources.append(path)
    return sources


def _reject_dest_inside_sources(dest: Path, sources: Sequence[Path]) -> None:
    try:
        target = dest.resolve()
    except OSError:
        target = dest
    for source in sources:
        try:
            current = source.resolve()
        except OSError:
            current = source
        if source.is_file() and target == current:
            raise ArchiveError(t("err_overwrite_source"))
        if source.is_dir() and _is_inside(target, current):
            raise ArchiveError(t("err_inside"))


def _is_inside(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def _measure(paths: Sequence[Path], cancel: threading.Event) -> tuple[int, int]:
    total = 0
    count = 0
    for path in paths:
        _check(cancel)
        if path.is_symlink():
            continue
        if path.is_file():
            total += path.stat().st_size
            count += 1
            continue
        if not path.is_dir():
            continue
        for directory, dirnames, filenames in os.walk(path):
            _check(cancel)
            dirnames[:] = [name for name in dirnames if not (Path(directory) / name).is_symlink()]
            for filename in filenames:
                file_path = Path(directory) / filename
                if file_path.is_symlink():
                    continue
                try:
                    total += file_path.stat().st_size
                except OSError as exc:
                    raise ArchiveError(t("err_read", name=file_path)) from exc
                count += 1
    return total, count


def _compressor(level: int) -> zstd.ZstdCompressor:
    return zstd.ZstdCompressor(
        level=level,
        threads=0,
        write_checksum=True,
        write_content_size=True,
    )


def _compress_file(
    source: Path,
    dest: Path,
    level: int,
    total: int,
    progress: Progress,
    cancel: threading.Event,
) -> None:
    compressor = _compressor(level)
    done = 0
    try:
        with source.open("rb") as incoming, dest.open("wb") as outgoing:
            with compressor.stream_writer(outgoing, closefd=False, size=total) as writer:
                while True:
                    _check(cancel)
                    chunk = incoming.read(_CHUNK)
                    if not chunk:
                        break
                    writer.write(chunk)
                    done += len(chunk)
                    progress(done, total)
    except Cancelled:
        raise
    except OSError as exc:
        raise ArchiveError(t("err_io", name=exc.filename or source)) from exc
    except zstd.ZstdError as exc:
        raise ArchiveError(t("err_compress")) from exc


def _compress_tar(
    sources: Sequence[Path],
    dest: Path,
    level: int,
    total: int,
    progress: Progress,
    cancel: threading.Event,
) -> None:
    compressor = _compressor(level)
    names = _arc_names(sources)
    try:
        with dest.open("wb") as outgoing:
            with compressor.stream_writer(outgoing, closefd=False) as writer:
                counter = _ByteWriter(writer, total, progress, cancel)
                with tarfile.open(
                    fileobj=counter,
                    mode="w",
                    format=tarfile.PAX_FORMAT,
                    encoding="utf-8",
                ) as archive:
                    for source, arcname in zip(sources, names):
                        _check(cancel)
                        archive.add(
                            str(source),
                            arcname=arcname,
                            recursive=True,
                            filter=_tar_filter,
                        )
                counter.flush(force=True)
    except Cancelled:
        raise
    except ArchiveError:
        raise
    except OSError as exc:
        raise ArchiveError(t("err_io", name=exc.filename or dest)) from exc
    except zstd.ZstdError as exc:
        raise ArchiveError(t("err_compress")) from exc


def _arc_names(paths: Sequence[Path]) -> list[str]:
    names = [path.name for path in paths]
    if len(set(names)) == len(names):
        return names
    used: dict[str, int] = {}
    unique: list[str] = []
    for name in names:
        seen = used.get(name, 0)
        if seen == 0:
            used[name] = 1
            unique.append(name)
            continue
        seen += 1
        used[name] = seen
        stem = Path(name).stem
        suffix = Path(name).suffix
        unique.append(f"{stem}_{seen}{suffix}")
    return unique


def _tar_filter(info: tarfile.TarInfo) -> Optional[tarfile.TarInfo]:
    if info.issym() or info.islnk() or info.isfifo() or info.isdev():
        return None
    return info


def _plain_target(source: Path, output_dir: Path) -> Path:
    name = source.name
    lower = name.lower()
    stem = ""
    for suffix in (".tar.zst", ".tzst", ".zst", ".sz"):
        if lower.endswith(suffix):
            stem = name[: -len(suffix)]
            break
    if not stem or stem in (".", ".."):
        stem = "output"
    return output_dir / stem


def _decompress_file(
    source: Path,
    dest: Path,
    progress: Progress,
    cancel: threading.Event,
) -> int:
    if dest.exists() and dest.is_dir():
        raise ArchiveError(t("err_dest_is_dir", name=dest))
    dest.parent.mkdir(parents=True, exist_ok=True)
    total = source.stat().st_size
    tmp = dest.parent / (dest.name + ".partial")
    decompressor = zstd.ZstdDecompressor()
    written = 0
    try:
        with source.open("rb") as incoming, tmp.open("wb") as outgoing:
            reader = _ByteReader(incoming, total, progress, cancel)
            with decompressor.stream_reader(reader) as decoded:
                while True:
                    _check(cancel)
                    chunk = decoded.read(_CHUNK)
                    if not chunk:
                        break
                    outgoing.write(chunk)
                    written += len(chunk)
        os.replace(tmp, dest)
    except Cancelled:
        _remove_quiet(tmp)
        raise
    except ArchiveError:
        _remove_quiet(tmp)
        raise
    except zstd.ZstdError as exc:
        _remove_quiet(tmp)
        raise ArchiveError(t("err_extract", name=source.name)) from exc
    except OSError as exc:
        _remove_quiet(tmp)
        raise ArchiveError(t("err_io", name=exc.filename or dest)) from exc
    return written


def _decompress_tar(
    source: Path,
    output_dir: Path,
    progress: Progress,
    cancel: threading.Event,
) -> tuple[int, int]:
    total = source.stat().st_size
    decompressor = zstd.ZstdDecompressor()
    count = 0
    produced = 0
    incoming = source.open("rb")
    try:
        reader = _ByteReader(incoming, total, progress, cancel)
        with decompressor.stream_reader(reader) as decoded:
            with tarfile.open(fileobj=decoded, mode="r|") as archive:
                for member in archive:
                    _check(cancel)
                    safe = _safe_member(member)
                    if safe is None:
                        continue
                    target = (output_dir / safe.name).resolve()
                    if not _is_inside(target, output_dir.resolve()) and target != output_dir.resolve():
                        continue
                    archive.extract(safe, path=output_dir, set_attrs=False)
                    if safe.isfile():
                        count += 1
                        produced += safe.size
    except Cancelled:
        raise
    except ArchiveError:
        raise
    except tarfile.TarError as exc:
        raise ArchiveError(t("err_tar", name=source.name)) from exc
    except zstd.ZstdError as exc:
        raise ArchiveError(t("err_extract", name=source.name)) from exc
    except OSError as exc:
        raise ArchiveError(t("err_io", name=exc.filename or output_dir)) from exc
    finally:
        incoming.close()
    return count, produced


def _safe_member(member: tarfile.TarInfo) -> Optional[tarfile.TarInfo]:
    name = member.name.replace("\\", "/")
    if not name or name.startswith("/") or "\x00" in name:
        return None
    parts = [part for part in name.split("/") if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        return None
    if ":" in parts[0]:
        return None
    if not (member.isfile() or member.isdir()):
        return None
    member.name = "/".join(parts)
    return member


def _check(cancel: threading.Event) -> None:
    if cancel.is_set():
        raise Cancelled()


def _remove_quiet(path: Path) -> None:
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass


class _ByteWriter:
    def __init__(self, downstream, total: int, progress: Progress, cancel: threading.Event):
        self.downstream = downstream
        self.total = total
        self.progress = progress
        self.cancel = cancel
        self.done = 0
        self._last = 0.0

    def write(self, data):
        _check(self.cancel)
        self.downstream.write(data)
        self.done += len(data)
        self.flush(force=False)
        return len(data)

    def tell(self) -> int:
        return self.done

    def flush(self, force: bool = False) -> None:
        now = time.perf_counter()
        if force or now - self._last >= 0.05:
            self._last = now
            done = self.done
            total = self.total
            if total > 0:
                done = min(done, total)
            self.progress(done, total)


class _ByteReader:
    def __init__(self, raw, total: int, progress: Progress, cancel: threading.Event):
        self.raw = raw
        self.total = total
        self.progress = progress
        self.cancel = cancel
        self.done = 0
        self._last = 0.0

    def read(self, size=-1):
        _check(self.cancel)
        data = self.raw.read(size)
        if data:
            self.done += len(data)
            now = time.perf_counter()
            if now - self._last >= 0.05 or self.done >= self.total:
                self._last = now
                self.progress(min(self.done, self.total), self.total)
        return data

    def readable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.done
