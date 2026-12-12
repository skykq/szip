# -*- mode: python ; coding: utf-8 -*-
import os

spec_dir = SPECPATH

a = Analysis(
    ['../szip.py'],
    pathex=[],
    binaries=[],
    datas=[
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
    [],
    exclude_binaries=True,
    name='szip',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version=os.path.join(spec_dir, 'version_info.txt'),
    icon=[os.path.join(spec_dir, 'szip.ico')],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='szip',
)
