# -*- mode: python ; coding: utf-8 -*-
import os

spec_dir = SPECPATH

a = Analysis(
    ['../installer/setup_app.py'],
    pathex=[],
    binaries=[],
    datas=[
        (os.path.join(spec_dir, 'payload.zip'), '.'),
        (os.path.join(spec_dir, 'szip.ico'), '.'),
        (os.path.join(spec_dir, 'szip-title.png'), '.'),
    ],
    hiddenimports=[],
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
    a.binaries,
    a.datas,
    [],
    name='SzipSetup',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version=os.path.join(spec_dir, 'version_info.txt'),
    icon=[os.path.join(spec_dir, 'szip.ico')],
)
