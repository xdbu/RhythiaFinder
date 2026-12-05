# -*- mode: python ; coding: utf-8 -*-

import os

ROOT_DIR = SPECPATH

a = Analysis(
    [os.path.join(ROOT_DIR, 'rhythia_finder.py')],
    pathex=[ROOT_DIR],
    binaries=[],
    datas=[(os.path.join(ROOT_DIR, 'assets'), 'assets')],
    hiddenimports=['pysspm_rhythia', 'PySide6.QtSvg', 'PySide6.QtMultimedia'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'PIL'],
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
    name='RhythiaFinder',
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
    icon=[os.path.join(ROOT_DIR, 'assets', 'app_icon.ico')],
)
