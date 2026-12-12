"""Szip 的安装向导。第一步选择语言。"""

from __future__ import annotations

import ctypes
import json
import os
import queue
import subprocess
import sys
import threading
import winreg
import zipfile
from pathlib import Path
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk

VERSION = "1.0.0"
EXE_NAME = "szip.exe"
BG = "#F7F8FA"
CARD = "#ffffff"
INK = "#1D2129"
MUTED = "#666E7B"
LINE = "#DCDFE6"
HEAD = "#E8EBF0"
TEAL = "#108070"
TEAL_DARK = "#149986"
DISABLED = "#99BBB6"
WHITE = "#ffffff"
FONT = ("Microsoft YaHei UI", 11)
FONT_BOLD = ("Microsoft YaHei UI", 11, "bold")
FONT_TITLE = ("Microsoft YaHei UI", 14, "bold")
FONT_SMALL = ("Microsoft YaHei UI", 9)


def choose_family(root: tk.Misc) -> str:
    names = set(tkfont.families(root))
    if "Segoe UI Variable" in names:
        return "Segoe UI Variable"
    for name in ("Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI"):
        if name in names:
            return name
    return "Microsoft YaHei UI"


def apply_fonts(root: tk.Misc) -> None:
    global FONT, FONT_BOLD, FONT_TITLE, FONT_SMALL
    family = choose_family(root)
    FONT = (family, 11)
    FONT_BOLD = (family, 11, "bold")
    FONT_TITLE = (family, 14, "bold")
    FONT_SMALL = (family, 9)


def _round_points(x1, y1, x2, y2, radius):
    radius = max(1, min(radius, (x2 - x1) / 2, (y2 - y1) / 2))
    return [
        x1 + radius, y1, x2 - radius, y1, x2, y1, x2, y1 + radius,
        x2, y2 - radius, x2, y2, x2 - radius, y2, x1 + radius, y2,
        x1, y2, x1, y2 - radius, x1, y1 + radius, x1, y1,
    ]


class SoftButton(tk.Canvas):
    def __init__(self, parent, text, command, *, primary=False):
        self.primary = primary
        self.command = command
        self.label = text
        self.font = FONT_BOLD if primary else FONT
        self._hover = False
        width = tkfont.Font(font=self.font).measure(text) + 36
        super().__init__(
            parent, width=max(width, 88), height=36, highlightthickness=0, bd=0,
            bg=parent.cget("bg"), cursor="hand2",
        )
        self.bind("<Button-1>", lambda _event: self.command())
        self.bind("<Enter>", lambda _event: self._set_hover(True))
        self.bind("<Leave>", lambda _event: self._set_hover(False))
        self.bind("<Configure>", lambda _event: self._paint())
        self._paint()

    def configure(self, cnf=None, **kw):
        if cnf:
            kw.update(cnf)
        if "text" in kw:
            self.label = kw.pop("text")
            width = tkfont.Font(font=self.font).measure(self.label) + 36
            super().configure(width=max(width, 88))
        if kw:
            super().configure(**kw)
        self._paint()

    config = configure

    def _set_hover(self, hover: bool) -> None:
        self._hover = hover
        self._paint()

    def _paint(self) -> None:
        self.delete("all")
        width = max(int(self.winfo_width()), 8)
        height = max(int(self.winfo_height()), 8)
        if self.primary:
            fill = TEAL_DARK if self._hover else TEAL
            outline, fg = fill, WHITE
        else:
            fill = "#F3F5F8" if self._hover else WHITE
            outline = TEAL if self._hover else LINE
            fg = INK
        self.create_rectangle(1, 1, width - 2, height - 2, fill=fill, outline=outline, width=1)
        self.create_text(width / 2, height / 2, text=self.label, fill=fg, font=self.font)


def rounded_entry(parent, variable):
    entry = tk.Entry(
        parent,
        textvariable=variable,
        font=FONT,
        relief="solid",
        bd=1,
        highlightthickness=0,
        bg=WHITE,
        fg=INK,
        insertbackground=INK,
    )
    entry.pack(side="left", fill="x", expand=True, ipady=4)
    return entry


class BigCheck(tk.Frame):
    """About twice a normal checkbox, with a larger check mark."""

    def __init__(self, parent, variable: tk.BooleanVar):
        super().__init__(parent, bg=BG)
        self.variable = variable
        self.box = tk.Canvas(self, width=28, height=28, bg=BG, highlightthickness=0, bd=0)
        self.box.pack(side="left")
        self.caption = tk.Label(self, text="", bg=BG, fg=INK, font=FONT)
        self.caption.pack(side="left", padx=(8, 0))
        for widget in (self, self.box, self.caption):
            widget.bind("<Button-1>", self._toggle)
        self.variable.trace_add("write", lambda *_args: self._draw())
        self._draw()

    def configure(self, cnf=None, **kw):
        if cnf:
            kw.update(cnf)
        if "text" in kw:
            self.caption.configure(text=kw.pop("text"))
        if "font" in kw:
            self.caption.configure(font=kw.pop("font"))
        if kw:
            super().configure(**kw)

    config = configure

    def _toggle(self, _event=None) -> None:
        self.variable.set(not bool(self.variable.get()))

    def _draw(self) -> None:
        self.box.delete("all")
        self.box.create_rectangle(2, 2, 26, 26, outline=TEAL, width=2, fill=WHITE)
        if self.variable.get():
            self.box.create_line(
                7, 14, 12, 21, 22, 7,
                fill=TEAL, width=3, capstyle="round", joinstyle="round",
            )

LANGS = (
    ("zh", "简体中文"),
    ("zht", "繁體中文"),
    ("en", "English"),
    ("ja", "日本語"),
    ("ko", "한국어"),
)

TEXT = {
    "zh": {
        "name": "Szip",
        "setup_title": "Szip 安装程序",
        "wizard": "安装向导",
        "choose_lang": "选择安装语言",
        "next": "下一步",
        "back": "上一步",
        "cancel": "取消",
        "install": "安装",
        "finish": "完成",
        "welcome_title": "欢迎安装 Szip",
        "welcome_body": "Szip 是压缩和解压软件。\n\n安装完成后，可以从开始菜单或桌面图标打开。\n以后可以在“设置 → 应用”里卸载。\n\n安装不需要管理员权限，只会安装到当前 Windows 用户。",
        "folder_title": "选择安装位置",
        "browse": "浏览",
        "desktop": "创建桌面快捷方式",
        "start_menu": "加入开始菜单",
        "installing": "正在安装…",
        "preparing": "正在准备文件…",
        "copying": "正在复制文件…  {done} / {total}",
        "done_title": "安装完成",
        "installed": "Szip 已经安装到：\n{path}",
        "run_now": "立即运行 Szip",
        "need_folder": "请选择安装位置。",
        "bad_folder": "安装位置不能是一个文件。",
        "fail_title": "安装没有完成",
        "still_running": "安装还在进行，确定要退出吗？",
        "pick_folder": "选择安装位置",
        "missing_payload": "安装包里缺少程序文件。",
        "missing_exe": "安装后没有找到程序。",
        "shortcut_fail": "创建快捷方式失败。",
        "menu_compress": "Szip 压缩",
        "menu_extract": "Szip 解压",
        "archive_type": "Szip 压缩文件",
        "uninstall_ask": "确定要卸载 Szip 吗？",
        "uninstall_keep": "压缩设置会保留。",
        "uninstall_title": "卸载 Szip",
        "uninstall_link": "卸载 Szip",
    },
    "zht": {
        "name": "Szip",
        "setup_title": "Szip 安裝程式",
        "wizard": "安裝精靈",
        "choose_lang": "選擇安裝語言",
        "next": "下一步",
        "back": "上一步",
        "cancel": "取消",
        "install": "安裝",
        "finish": "完成",
        "welcome_title": "歡迎安裝 Szip",
        "welcome_body": "Szip 是壓縮和解壓縮軟體。\n\n安裝完成後，可以從開始功能表或桌面圖示開啟。\n以後可以在「設定 → 應用程式」裡解除安裝。\n\n安裝不需要系統管理員權限，只會安裝到目前的 Windows 使用者。",
        "folder_title": "選擇安裝位置",
        "browse": "瀏覽",
        "desktop": "建立桌面捷徑",
        "start_menu": "加入開始功能表",
        "installing": "正在安裝…",
        "preparing": "正在準備檔案…",
        "copying": "正在複製檔案…  {done} / {total}",
        "done_title": "安裝完成",
        "installed": "Szip 已經安裝到：\n{path}",
        "run_now": "立即執行 Szip",
        "need_folder": "請選擇安裝位置。",
        "bad_folder": "安裝位置不能是一個檔案。",
        "fail_title": "安裝沒有完成",
        "still_running": "安裝還在進行，確定要結束嗎？",
        "pick_folder": "選擇安裝位置",
        "missing_payload": "安裝包裡缺少程式檔案。",
        "missing_exe": "安裝後沒有找到程式。",
        "shortcut_fail": "建立捷徑失敗。",
        "menu_compress": "Szip 壓縮",
        "menu_extract": "Szip 解壓縮",
        "archive_type": "Szip 壓縮檔",
        "uninstall_ask": "確定要解除安裝 Szip 嗎？",
        "uninstall_keep": "壓縮設定會保留。",
        "uninstall_title": "解除安裝 Szip",
        "uninstall_link": "解除安裝 Szip",
    },
    "en": {
        "name": "Szip",
        "setup_title": "Szip Setup",
        "wizard": "Setup",
        "choose_lang": "Choose a language",
        "next": "Next",
        "back": "Back",
        "cancel": "Cancel",
        "install": "Install",
        "finish": "Finish",
        "welcome_title": "Welcome to Szip",
        "welcome_body": "Szip compresses and extracts files.\n\nAfter setup, open it from the Start menu or the desktop icon.\nYou can remove it later from Settings → Apps.\n\nSetup does not need administrator rights. It installs for the current Windows user only.",
        "folder_title": "Choose the install folder",
        "browse": "Browse",
        "desktop": "Create a desktop shortcut",
        "start_menu": "Add to the Start menu",
        "installing": "Installing…",
        "preparing": "Preparing files…",
        "copying": "Copying files…  {done} / {total}",
        "done_title": "Setup complete",
        "installed": "Szip was installed to:\n{path}",
        "run_now": "Run Szip now",
        "need_folder": "Choose an install folder.",
        "bad_folder": "The install location cannot be a file.",
        "fail_title": "Setup did not finish",
        "still_running": "Setup is still running. Quit anyway?",
        "pick_folder": "Choose the install folder",
        "missing_payload": "The setup package is missing program files.",
        "missing_exe": "The program was not found after setup.",
        "shortcut_fail": "Could not create the shortcut.",
        "menu_compress": "Compress with Szip",
        "menu_extract": "Extract with Szip",
        "archive_type": "Szip archive",
        "uninstall_ask": "Uninstall Szip?",
        "uninstall_keep": "Your settings will be kept.",
        "uninstall_title": "Uninstall Szip",
        "uninstall_link": "Uninstall Szip",
    },
    "ja": {
        "name": "Szip",
        "setup_title": "Szip セットアップ",
        "wizard": "セットアップ",
        "choose_lang": "言語を選択",
        "next": "次へ",
        "back": "戻る",
        "cancel": "キャンセル",
        "install": "インストール",
        "finish": "完了",
        "welcome_title": "Szip のインストール",
        "welcome_body": "Szip は圧縮と解凍のソフトです。\n\nインストール後は、スタートメニューまたはデスクトップのアイコンから開きます。\nあとから「設定 → アプリ」で削除できます。\n\n管理者権限は不要です。現在の Windows ユーザーにだけインストールします。",
        "folder_title": "インストール先",
        "browse": "参照",
        "desktop": "デスクトップにショートカットを作成",
        "start_menu": "スタートメニューに追加",
        "installing": "インストールしています…",
        "preparing": "ファイルを準備しています…",
        "copying": "ファイルをコピーしています…  {done} / {total}",
        "done_title": "インストール完了",
        "installed": "Szip をインストールしました：\n{path}",
        "run_now": "今すぐ Szip を起動",
        "need_folder": "インストール先を選択してください。",
        "bad_folder": "インストール先にファイルは指定できません。",
        "fail_title": "インストールは完了しませんでした",
        "still_running": "インストール中です。終了しますか？",
        "pick_folder": "インストール先を選択",
        "missing_payload": "セットアップにプログラムファイルがありません。",
        "missing_exe": "インストール後にプログラムが見つかりません。",
        "shortcut_fail": "ショートカットを作成できません。",
        "menu_compress": "Szip で圧縮",
        "menu_extract": "Szip で解凍",
        "archive_type": "Szip アーカイブ",
        "uninstall_ask": "Szip をアンインストールしますか？",
        "uninstall_keep": "設定は残ります。",
        "uninstall_title": "Szip のアンインストール",
        "uninstall_link": "Szip をアンインストール",
    },
    "ko": {
        "name": "Szip",
        "setup_title": "Szip 설치",
        "wizard": "설치",
        "choose_lang": "언어 선택",
        "next": "다음",
        "back": "이전",
        "cancel": "취소",
        "install": "설치",
        "finish": "완료",
        "welcome_title": "Szip 설치",
        "welcome_body": "Szip은 압축과 압축 풀기 프로그램입니다.\n\n설치 후 시작 메뉴나 바탕 화면 아이콘에서 엽니다.\n나중에 설정 → 앱에서 제거할 수 있습니다.\n\n관리자 권한은 필요 없습니다. 현재 Windows 사용자에게만 설치됩니다.",
        "folder_title": "설치 위치",
        "browse": "찾아보기",
        "desktop": "바탕 화면 바로 가기 만들기",
        "start_menu": "시작 메뉴에 추가",
        "installing": "설치하는 중…",
        "preparing": "파일을 준비하는 중…",
        "copying": "파일을 복사하는 중…  {done} / {total}",
        "done_title": "설치 완료",
        "installed": "Szip을 여기에 설치했습니다:\n{path}",
        "run_now": "지금 Szip 실행",
        "need_folder": "설치 위치를 선택하세요.",
        "bad_folder": "설치 위치는 파일이 될 수 없습니다.",
        "fail_title": "설치가 끝나지 않았습니다",
        "still_running": "설치가 진행 중입니다. 끝낼까요?",
        "pick_folder": "설치 위치 선택",
        "missing_payload": "설치 패키지에 프로그램 파일이 없습니다.",
        "missing_exe": "설치 후에 프로그램을 찾지 못했습니다.",
        "shortcut_fail": "바로 가기를 만들지 못했습니다.",
        "menu_compress": "Szip으로 압축",
        "menu_extract": "Szip으로 압축 풀기",
        "archive_type": "Szip 압축 파일",
        "uninstall_ask": "Szip을 제거할까요?",
        "uninstall_keep": "설정은 남습니다.",
        "uninstall_title": "Szip 제거",
        "uninstall_link": "Szip 제거",
    },
}


def tr(lang: str, key: str, **kwargs) -> str:
    table = TEXT.get(lang) or TEXT["zh"]
    text = table.get(key) or TEXT["zh"].get(key) or key
    return text.format(**kwargs) if kwargs else text


def product_name(lang: str) -> str:
    return tr(lang, "name")


def enable_windows_dpi() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def resource_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def payload_zip() -> Path:
    return resource_root() / "payload.zip"


def shell_folder(csidl: int) -> Path:
    buffer = ctypes.create_unicode_buffer(32768)
    result = ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buffer)
    if result != 0:
        raise OSError(str(result))
    return Path(buffer.value)


def default_install_dir(lang: str) -> Path:
    local = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(local) / "Programs" / product_name(lang)


def settings_file() -> Path:
    local = os.environ.get("LOCALAPPDATA") or str(Path.home())
    folder = Path(local) / "Szip"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "settings.json"


def remember_language(lang: str) -> None:
    path = settings_file()
    data = {}
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            data = loaded
    except (OSError, json.JSONDecodeError):
        data = {}
    data["language"] = lang
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def zip_members(path: Path) -> list[zipfile.ZipInfo]:
    with zipfile.ZipFile(path) as archive:
        members = []
        for info in archive.infolist():
            name = info.filename.replace("\\", "/")
            if not name or name.endswith("/"):
                continue
            parts = [part for part in name.split("/") if part not in ("", ".")]
            if any(part == ".." for part in parts):
                continue
            members.append(info)
        return members


def _set_key(path: str, values: dict) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as key:
        for name, value in values.items():
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)


def register_shell(exe: Path, lang: str) -> None:
    command = f'"{exe}" "%1"'
    icon = f"{exe},0"
    compress = tr(lang, "menu_compress")
    extract = tr(lang, "menu_extract")
    for key in (
        r"Software\Classes\*\shell\Szip",
        r"Software\Classes\Directory\shell\Szip",
        r"Software\Classes\AllFilesystemObjects\shell\Szip",
    ):
        _set_key(key, {"": compress, "Icon": icon, "MultiSelectModel": "Document"})
        _set_key(key + r"\command", {"": command})
    _set_key(
        r"Software\Classes\Directory\Background\shell\Szip",
        {"": compress, "Icon": icon},
    )
    _set_key(
        r"Software\Classes\Directory\Background\shell\Szip\command",
        {"": f'"{exe}" "%V"'},
    )
    _set_key(r"Software\Classes\.sz", {"": "Szip.Archive"})
    _set_key(r"Software\Classes\Szip.Archive", {"": tr(lang, "archive_type")})
    _set_key(r"Software\Classes\Szip.Archive\DefaultIcon", {"": icon})
    _set_key(r"Software\Classes\Szip.Archive\shell\open\command", {"": command})
    _set_key(r"Software\Classes\Szip.Archive\shell\extract", {"": extract, "Icon": icon})
    _set_key(r"Software\Classes\Szip.Archive\shell\extract\command", {"": command})
    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x0000, None, None)


def install_to(dest: Path, desktop: bool, start_menu: bool, language: str = "zh", progress=None) -> None:
    archive_path = payload_zip()
    if not archive_path.exists():
        raise FileNotFoundError(tr(language, "missing_payload"))
    dest.mkdir(parents=True, exist_ok=True)
    members = zip_members(archive_path)
    total = max(len(members), 1)
    with zipfile.ZipFile(archive_path) as archive:
        for index, info in enumerate(members, start=1):
            archive.extract(info, dest)
            if progress is not None:
                progress(index, total)
    exe = dest / EXE_NAME
    if not exe.exists():
        raise FileNotFoundError(tr(language, "missing_exe"))
    vbs = dest / "uninstall.vbs"
    vbs.write_bytes(b"\xff\xfe" + uninstall_script(dest, language).encode("utf-16-le"))
    create_shortcut(dest, desktop, start_menu, language)
    write_uninstall_key(dest, exe, vbs, language)
    register_shell(exe, language)
    remember_language(language)


def uninstall_script(dest: Path, language: str) -> str:
    name = product_name(language)
    ask = tr(language, "uninstall_ask") + '" & vbCrLf & vbCrLf & "' + tr(language, "uninstall_keep")
    title = tr(language, "uninstall_title")
    return (
        'Set shell = CreateObject("WScript.Shell")\r\n'
        'Set files = CreateObject("Scripting.FileSystemObject")\r\n'
        f'answer = MsgBox("{ask}", vbQuestion + vbYesNo, "{title}")\r\n'
        "If answer <> vbYes Then WScript.Quit 0\r\n"
        "folder = files.GetParentFolderName(WScript.ScriptFullName)\r\n"
        "On Error Resume Next\r\n"
        f'files.DeleteFile shell.SpecialFolders("Desktop") & "\\{name}.lnk", True\r\n'
        f'files.DeleteFile shell.SpecialFolders("Programs") & "\\{name}\\{name}.lnk", True\r\n'
        f'files.DeleteFile shell.SpecialFolders("Programs") & "\\{name}\\{tr(language, "uninstall_link")}.lnk", True\r\n'
        f'files.DeleteFolder shell.SpecialFolders("Programs") & "\\{name}", True\r\n'
        'files.DeleteFile shell.SpecialFolders("Desktop") & "\\灵匣.lnk", True\r\n'
        'shell.Run "reg delete ""HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\Szip"" /f", 0, True\r\n'
        'shell.Run "reg delete ""HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\灵匣"" /f", 0, True\r\n'
        'shell.Run "reg delete ""HKCU\\Software\\szip"" /f", 0, True\r\n'
        'shell.Run "reg delete ""HKCU\\Software\\Classes\\*\\shell\\Szip"" /f", 0, True\r\n'
        'shell.Run "reg delete ""HKCU\\Software\\Classes\\Directory\\shell\\Szip"" /f", 0, True\r\n'
        'shell.Run "reg delete ""HKCU\\Software\\Classes\\Directory\\Background\\shell\\Szip"" /f", 0, True\r\n'
        'shell.Run "reg delete ""HKCU\\Software\\Classes\\AllFilesystemObjects\\shell\\Szip"" /f", 0, True\r\n'
        'shell.Run "reg delete ""HKCU\\Software\\Classes\\.sz"" /f", 0, True\r\n'
        'shell.Run "reg delete ""HKCU\\Software\\Classes\\Szip.Archive"" /f", 0, True\r\n'
        "On Error GoTo 0\r\n"
        'command = "cmd /c ping -n 2 127.0.0.1 >nul & rmdir /s /q """ & folder & """"\r\n'
        "shell.Run command, 0, False\r\n"
    )


def create_shortcut(dest: Path, desktop: bool, start_menu: bool, language: str) -> None:
    name = product_name(language)
    exe = str(dest / EXE_NAME)
    uninstaller = str(dest / "uninstall.vbs")
    desktop_dir = shell_folder(0x0010)
    programs = shell_folder(0x0002) / name
    remove_name = tr(language, "uninstall_link")
    script = f"""
$shell = New-Object -ComObject WScript.Shell
$desktopLink = Join-Path {ps(desktop_dir)} {ps(name + '.lnk')}
$oldDesktop = Join-Path {ps(desktop_dir)} '灵匣.lnk'
$menuDir = {ps(programs)}
$menuLink = Join-Path $menuDir {ps(name + '.lnk')}
$removeLink = Join-Path $menuDir {ps(remove_name + '.lnk')}
foreach ($link in @($desktopLink, $oldDesktop, $menuLink, $removeLink)) {{
  if (Test-Path -LiteralPath $link) {{ Remove-Item -LiteralPath $link -Force }}
}}
if ({'$true' if desktop else '$false'}) {{
  $item = $shell.CreateShortcut($desktopLink)
  $item.TargetPath = {ps(exe)}
  $item.WorkingDirectory = {ps(dest)}
  $item.IconLocation = {ps(exe + ',0')}
  $item.Description = {ps(name)}
  $item.Save()
}}
if ({'$true' if start_menu else '$false'}) {{
  New-Item -ItemType Directory -Force -Path $menuDir | Out-Null
  $item = $shell.CreateShortcut($menuLink)
  $item.TargetPath = {ps(exe)}
  $item.WorkingDirectory = {ps(dest)}
  $item.IconLocation = {ps(exe + ',0')}
  $item.Description = {ps(name)}
  $item.Save()
  $item = $shell.CreateShortcut($removeLink)
  $item.TargetPath = 'wscript.exe'
  $item.Arguments = '//nologo "' + {ps(uninstaller)} + '"'
  $item.WorkingDirectory = {ps(dest)}
  $item.IconLocation = {ps(exe + ',0')}
  $item.Description = {ps(remove_name)}
  $item.Save()
}}
"""
    run_powershell(script, language)


def ps(value) -> str:
    text = str(value).replace("'", "''")
    return "'" + text + "'"


def run_powershell(script: str, language: str) -> None:
    path = Path(os.environ.get("TEMP", ".")) / "szip-setup.ps1"
    path.write_text(script, encoding="utf-8-sig")
    completed = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(path)],
        capture_output=True,
        text=True,
        creationflags=0x08000000,
    )
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        raise RuntimeError(detail or tr(language, "shortcut_fail"))


def write_uninstall_key(dest: Path, exe: Path, vbs: Path, language: str) -> None:
    size_kb = 0
    for path in dest.rglob("*"):
        if path.is_file():
            size_kb += path.stat().st_size // 1024
    name = product_name(language)
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Szip"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as key:
        values = {
            "DisplayName": name,
            "DisplayVersion": VERSION,
            "Publisher": name,
            "DisplayIcon": str(exe),
            "UninstallString": f'wscript.exe //nologo "{vbs}"',
            "InstallLocation": str(dest),
        }
        for item_name, value in values.items():
            winreg.SetValueEx(key, item_name, 0, winreg.REG_SZ, value)
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "EstimatedSize", 0, winreg.REG_DWORD, max(size_kb, 1))
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\szip") as key:
        winreg.SetValueEx(key, "InstallDir", 0, winreg.REG_SZ, str(dest))
        winreg.SetValueEx(key, "Language", 0, winreg.REG_SZ, language)


def _hwnd(widget, outer: bool) -> int:
    user32 = ctypes.windll.user32
    user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    user32.GetAncestor.restype = ctypes.c_void_p
    hwnd = int(widget.winfo_id())
    if outer:
        root = user32.GetAncestor(hwnd, 2)
        if root:
            return int(root)
    return hwnd


def apply_sharp_icon(widget, path: Path) -> None:
    if not path.exists():
        return
    try:
        widget.iconbitmap(default=str(path))
    except tk.TclError:
        try:
            widget.iconbitmap(str(path))
        except tk.TclError:
            pass
    user32 = ctypes.windll.user32
    user32.LoadImageW.argtypes = [
        ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
    ]
    user32.LoadImageW.restype = ctypes.c_void_p
    user32.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_void_p]
    user32.SendMessageW.restype = ctypes.c_void_p
    targets = {int(widget.winfo_id()), _hwnd(widget, True)}
    big = user32.LoadImageW(None, str(path), 1, user32.GetSystemMetrics(11), user32.GetSystemMetrics(12), 0x10)
    small = user32.LoadImageW(None, str(path), 1, user32.GetSystemMetrics(49), user32.GetSystemMetrics(50), 0x10)
    for hwnd in targets:
        if big:
            user32.SendMessageW(hwnd, 0x0080, 1, big)
        if small:
            user32.SendMessageW(hwnd, 0x0080, 0, small)
            user32.SendMessageW(hwnd, 0x0080, 2, small)


def round_widget(widget, radius_dip: int, outer: bool = False) -> None:
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    user32.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    user32.GetDpiForWindow.argtypes = [ctypes.c_void_p]
    user32.GetDpiForWindow.restype = ctypes.c_uint
    gdi32.CreateRoundRectRgn.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    gdi32.CreateRoundRectRgn.restype = ctypes.c_void_p
    user32.SetWindowRgn.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
    user32.SetWindowRgn.restype = ctypes.c_int
    hwnd = _hwnd(widget, outer)
    try:
        dpi = user32.GetDpiForWindow(hwnd) or 96
    except Exception:
        dpi = 96
    radius = max(8, int(radius_dip * dpi / 96))
    if outer:
        rect = ctypes.wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        width = rect.right - rect.left
        height = rect.bottom - rect.top
    else:
        width = int(widget.winfo_width())
        height = int(widget.winfo_height())
    if width < 16 or height < 16:
        return
    previous = getattr(widget, "_round_size", None)
    if previous == (width, height, radius, outer):
        return
    widget._round_size = (width, height, radius, outer)
    region = gdi32.CreateRoundRectRgn(0, 0, width + 1, height + 1, radius * 2, radius * 2)
    user32.SetWindowRgn(hwnd, region, 1)


def keep_round(widget, radius_dip: int, outer: bool = False) -> None:
    def apply(_event=None) -> None:
        round_widget(widget, radius_dip, outer)

    widget.bind("<Configure>", apply, add="+")
    widget.after(60, apply)


def own_rounded_frame(root, radius_dip: int = 22) -> None:
    root.overrideredirect(True)
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
    user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    user32.SetWindowPos.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
    ]
    user32.GetDpiForWindow.argtypes = [ctypes.c_void_p]
    user32.GetDpiForWindow.restype = ctypes.c_uint
    gdi32.CreateRoundRectRgn.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    gdi32.CreateRoundRectRgn.restype = ctypes.c_void_p
    user32.SetWindowRgn.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]

    def apply(_event=None) -> None:
        if _event is not None and _event.widget is not root:
            return
        width = int(root.winfo_width())
        height = int(root.winfo_height())
        if width < 40 or height < 40:
            return
        hwnd = int(root.winfo_id())
        try:
            dpi = user32.GetDpiForWindow(hwnd) or 96
        except Exception:
            dpi = 96
        radius = max(16, int(radius_dip * dpi / 96))
        if getattr(root, "_frame_size", None) == (width, height, radius):
            return
        root._frame_size = (width, height, radius)
        region = gdi32.CreateRoundRectRgn(0, 0, width + 1, height + 1, radius * 2, radius * 2)
        user32.SetWindowRgn(hwnd, region, 1)

    def show_on_taskbar() -> None:
        hwnd = int(root.winfo_id())
        style = user32.GetWindowLongPtrW(hwnd, -20)
        style = (style & ~0x00000080) | 0x00040000
        user32.SetWindowLongPtrW(hwnd, -20, style)
        user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x0027)

    root._reclip = apply
    root.bind("<Configure>", apply, add="+")
    root.after(20, apply)
    root.after(60, show_on_taskbar)
    root.after(100, apply)


class Setup(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        apply_fonts(self)
        self.lang = "zh"
        self.configure(bg=BG)
        self.resizable(True, True)
        self.minsize(720, 520)
        self.events: queue.Queue = queue.Queue()
        self.install_dir = tk.StringVar(value=str(default_install_dir(self.lang)))
        self.desktop = tk.BooleanVar(value=True)
        self.start_menu = tk.BooleanVar(value=True)
        self.run_after = tk.BooleanVar(value=True)
        self.installed_exe: Path | None = None
        self._dir_edited = False
        icon = resource_root() / "szip.ico"
        if not icon.exists():
            icon = resource_root() / "build" / "szip.ico"
        self._icon_path = icon
        self._build()
        self.geometry("780x560")
        self.update_idletasks()
        width, height = 780, 560
        x = max(0, (self.winfo_screenwidth() - width) // 2)
        y = max(0, (self.winfo_screenheight() - height) // 3)
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._apply_language()
        self.show("language")
        self.after(80, lambda: apply_sharp_icon(self, self._icon_path))

    def _build(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "teal.Horizontal.TProgressbar",
            troughcolor=HEAD,
            background=TEAL,
            bordercolor=HEAD,
            lightcolor=TEAL,
            darkcolor=TEAL,
        )
        header = tk.Frame(self, bg=TEAL, height=44)
        header.pack(fill="x")
        header.pack_propagate(False)
        picture = self._icon_path.with_name("szip-title.png")
        if picture.exists():
            try:
                image = tk.PhotoImage(file=str(picture)).subsample(2, 2)
                self._caption_icon = image
                icon = tk.Label(header, image=image, bg=TEAL, bd=0)
                icon.pack(side="left", padx=(14, 8))
            except tk.TclError:
                icon = None
        else:
            icon = None
        self.header_name = tk.Label(header, text="", bg=TEAL, fg=WHITE, font=FONT_TITLE)
        self.header_name.pack(side="left")
        self.header_sub = tk.Label(header, text="", bg=TEAL, fg="#D7F3EE", font=FONT_SMALL)
        self.header_sub.pack(side="left", padx=(8, 0))

        self.footer = tk.Frame(self, bg=BG)
        self.footer.pack(side="bottom", fill="x")
        self.body = tk.Frame(self, bg=BG)
        self.body.pack(fill="both", expand=True)
        self.pages = {
            "language": self._language_page(),
            "welcome": self._welcome(),
            "options": self._folder_page(),
            "progress": self._progress(),
            "done": self._done(),
        }

    def _paragraph(self, page) -> tk.Label:
        widget = tk.Label(
            page,
            text="",
            bg=BG,
            fg=INK,
            justify="left",
            anchor="nw",
            font=FONT,
            padx=8,
            pady=2,
            wraplength=640,
        )
        widget.pack(fill="x", padx=28, anchor="w")

        def fit(event) -> None:
            if event.widget is not page or event.width < 120:
                return
            widget.configure(wraplength=max(240, event.width - 72))

        page.bind("<Configure>", fit, add="+")
        return widget

    def _set_paragraph(self, widget: tk.Label, text: str) -> None:
        widget.configure(text=text)

    def _language_page(self) -> tk.Frame:
        page = tk.Frame(self.body, bg=BG)
        self.lang_title = tk.Label(page, text="", bg=BG, fg=INK, font=FONT_TITLE)
        self.lang_title.pack(anchor="w", padx=28, pady=(22, 10))
        self.lang_list = tk.Listbox(
            page,
            font=FONT,
            height=8,
            activestyle="none",
            selectbackground=TEAL,
            selectforeground=WHITE,
            relief="solid",
            bd=1,
            highlightthickness=0,
            exportselection=False,
        )
        for _code, label in LANGS:
            self.lang_list.insert("end", label)
        self.lang_list.selection_set(0)
        self.lang_list.pack(fill="x", padx=28)
        self.lang_list.bind("<<ListboxSelect>>", self._on_language)
        self.lang_list.bind("<Double-Button-1>", lambda _event: self.show("welcome"))
        return page

    def _welcome(self) -> tk.Frame:
        page = tk.Frame(self.body, bg=BG)
        self.welcome_title = tk.Label(page, text="", bg=BG, fg=INK, font=FONT_TITLE)
        self.welcome_title.pack(anchor="w", padx=28, pady=(22, 8))
        self.welcome_body = self._paragraph(page)
        return page

    def _folder_page(self) -> tk.Frame:
        page = tk.Frame(self.body, bg=BG)
        self.folder_title = tk.Label(page, text="", bg=BG, fg=INK, font=FONT_TITLE)
        self.folder_title.pack(anchor="w", padx=28, pady=(22, 10))
        row = tk.Frame(page, bg=BG)
        row.pack(fill="x", padx=28)
        entry = rounded_entry(row, self.install_dir)
        entry.bind("<Key>", lambda _event: self._mark_dir_edited())
        self.browse_btn = self._button(row, "", self._browse)
        self.browse_btn.pack(side="left", padx=(8, 0))
        self.desktop_check = BigCheck(page, self.desktop)
        self.desktop_check.pack(anchor="w", padx=28, pady=(16, 0))
        self.menu_check = BigCheck(page, self.start_menu)
        self.menu_check.pack(anchor="w", padx=28, pady=(4, 0))
        return page

    def _progress(self) -> tk.Frame:
        page = tk.Frame(self.body, bg=BG)
        self.progress_title = tk.Label(page, text="", bg=BG, fg=INK, font=FONT_TITLE)
        self.progress_title.pack(anchor="w", padx=28, pady=(28, 12))
        self.bar = ttk.Progressbar(page, style="teal.Horizontal.TProgressbar", maximum=1000)
        self.bar.pack(fill="x", padx=28)
        self.progress_text = tk.Label(page, text="", bg=BG, fg=MUTED, font=FONT, anchor="w")
        self.progress_text.pack(fill="x", padx=28, pady=(8, 0))
        return page

    def _done(self) -> tk.Frame:
        page = tk.Frame(self.body, bg=BG)
        self.done_title = tk.Label(page, text="", bg=BG, fg=INK, font=FONT_TITLE)
        self.done_title.pack(anchor="w", padx=28, pady=(28, 8))
        self.done_text = self._paragraph(page)
        self.run_check = BigCheck(page, self.run_after)
        self.run_check.pack(anchor="w", padx=28, pady=(16, 0))
        return page

    def _mark_dir_edited(self) -> None:
        self._dir_edited = True

    def _on_language(self, _event=None) -> None:
        picked = self.lang_list.curselection()
        if not picked:
            return
        self.lang = LANGS[picked[0]][0]
        if not self._dir_edited:
            self.install_dir.set(str(default_install_dir(self.lang)))
        self._apply_language()
        if getattr(self, "current", "") == "language":
            self._set_footer("language")

    def _apply_language(self) -> None:
        lang = self.lang
        self.title(tr(lang, "setup_title"))
        self.header_name.configure(text=product_name(lang))
        self.header_sub.configure(text=f"{tr(lang, 'wizard')}  {VERSION}")
        self.lang_title.configure(text=tr(lang, "choose_lang"))
        self.welcome_title.configure(text=tr(lang, "welcome_title"))
        self._set_paragraph(self.welcome_body, tr(lang, "welcome_body"))
        self.folder_title.configure(text=tr(lang, "folder_title"))
        self.browse_btn.configure(text=tr(lang, "browse"))
        self.desktop_check.configure(text=tr(lang, "desktop"))
        self.menu_check.configure(text=tr(lang, "start_menu"))
        self.progress_title.configure(text=tr(lang, "installing"))
        self.done_title.configure(text=tr(lang, "done_title"))
        self.run_check.configure(text=tr(lang, "run_now"))

    def show(self, name: str) -> None:
        for page in self.pages.values():
            page.pack_forget()
        self.pages[name].pack(fill="both", expand=True)
        self.current = name
        self._set_footer(name)

    def _set_footer(self, name: str) -> None:
        for child in self.footer.winfo_children():
            child.destroy()
        lang = self.lang
        if name == "language":
            self._button(self.footer, tr(lang, "next"), lambda: self.show("welcome"), primary=True).pack(
                side="right", padx=(0, 24), pady=16
            )
            self._button(self.footer, tr(lang, "cancel"), self._close).pack(side="right", padx=(0, 8), pady=16)
        elif name == "welcome":
            self._button(self.footer, tr(lang, "next"), lambda: self.show("options"), primary=True).pack(
                side="right", padx=(0, 24), pady=16
            )
            self._button(self.footer, tr(lang, "back"), lambda: self.show("language")).pack(
                side="right", padx=(0, 8), pady=16
            )
        elif name == "options":
            self._button(self.footer, tr(lang, "install"), self._start, primary=True).pack(
                side="right", padx=(0, 24), pady=16
            )
            self._button(self.footer, tr(lang, "back"), lambda: self.show("welcome")).pack(
                side="right", padx=(0, 8), pady=16
            )
        elif name == "done":
            self._button(self.footer, tr(lang, "finish"), self._finish, primary=True).pack(
                side="right", padx=(0, 24), pady=16
            )

    def _browse(self) -> None:
        selected = filedialog.askdirectory(title=tr(self.lang, "pick_folder"), initialdir=self.install_dir.get() or None)
        if selected:
            self._dir_edited = True
            self.install_dir.set(selected)

    def _start(self) -> None:
        text = self.install_dir.get().strip()
        if not text:
            messagebox.showinfo(tr(self.lang, "setup_title"), tr(self.lang, "need_folder"))
            return
        dest = Path(text)
        if dest.exists() and not dest.is_dir():
            messagebox.showerror(tr(self.lang, "setup_title"), tr(self.lang, "bad_folder"))
            return
        self.show("progress")
        self.bar.configure(value=0)
        self.progress_text.configure(text=tr(self.lang, "preparing"))
        threading.Thread(target=self._worker, args=(dest,), daemon=True).start()
        self.after(40, self._poll)

    def _worker(self, dest: Path) -> None:
        try:
            def progress(done: int, total: int) -> None:
                self.events.put(("progress", done, total))

            install_to(dest, self.desktop.get(), self.start_menu.get(), self.lang, progress)
            self.events.put(("done", dest / EXE_NAME))
        except Exception as exc:
            self.events.put(("error", str(exc)))

    def _poll(self) -> None:
        try:
            while True:
                kind, *payload = self.events.get_nowait()
                if kind == "progress":
                    done, total = payload
                    self.bar.configure(value=int(done / total * 1000))
                    self.progress_text.configure(text=tr(self.lang, "copying", done=done, total=total))
                elif kind == "done":
                    self.installed_exe = payload[0]
                    self._set_paragraph(self.done_text, tr(self.lang, "installed", path=payload[0].parent))
                    self.show("done")
                    return
                elif kind == "error":
                    self.progress_title.configure(text=tr(self.lang, "fail_title"))
                    self.progress_text.configure(text=payload[0])
                    messagebox.showerror(tr(self.lang, "setup_title"), payload[0])
                    self.show("options")
                    return
        except queue.Empty:
            pass
        if self.current == "progress":
            self.after(40, self._poll)

    def _finish(self) -> None:
        exe = self.installed_exe
        if self.run_after.get() and exe is not None and exe.exists():
            subprocess.Popen([str(exe)], cwd=str(exe.parent), close_fds=True)
        self.destroy()

    def _caption_button(self, parent, text, command, danger=False):
        button = tk.Label(parent, text=text, bg=TEAL, fg=WHITE, width=4, font=("Segoe UI", 16), cursor="hand2")

        def enter(_event) -> None:
            button.configure(bg="#E81123" if danger else "#0C6558")

        def leave(_event) -> None:
            button.configure(bg=TEAL)

        button.bind("<Enter>", enter)
        button.bind("<Leave>", leave)
        button.bind("<Button-1>", lambda _event: command() or "break")
        return button

    def _drag_start(self, event) -> None:
        self._drag_at = (event.x_root - self.winfo_x(), event.y_root - self.winfo_y())

    def _drag_move(self, event) -> None:
        dx, dy = self._drag_at
        self.geometry(f"+{event.x_root - dx}+{event.y_root - dy}")

    def _minimize(self) -> None:
        self.overrideredirect(False)
        self.iconify()

        def restore(_event=None) -> None:
            self.overrideredirect(True)
            self._frame_size = None
            reclip = getattr(self, "_reclip", None)
            if reclip is not None:
                self.after(30, reclip)
            self.unbind("<Map>", token)

        token = self.bind("<Map>", restore, add="+")

    def _close(self) -> None:
        if getattr(self, "current", "") == "progress":
            if not messagebox.askokcancel(tr(self.lang, "setup_title"), tr(self.lang, "still_running")):
                return
        self.destroy()

    def _button(self, parent, text, command, primary=False):
        return SoftButton(parent, text, command, primary=primary)


def silent_install(dest: Path) -> None:
    install_to(dest, desktop=False, start_menu=False, language="zh")


def main() -> None:
    enable_windows_dpi()
    if "--silent" in sys.argv:
        index = sys.argv.index("--silent")
        if index + 1 >= len(sys.argv):
            raise SystemExit(2)
        silent_install(Path(sys.argv[index + 1]))
        return
    Setup().mainloop()


if __name__ == "__main__":
    main()
