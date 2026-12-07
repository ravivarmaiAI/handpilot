# -*- mode: python ; coding: utf-8 -*-
# Build from this folder:  build.bat
import os
HERE = os.path.abspath(SPECPATH)

a = Analysis(
    [os.path.join(HERE, 'handpilot.py')],
    pathex=[HERE],
    binaries=[],
    datas=[(os.path.join(HERE, 'handpilot.html'), '.')],
    hiddenimports=['winput'],
    hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=['tkinter'],
    noarchive=False, optimize=0,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name='HandPilot', debug=False, bootloader_ignore_signals=False,
    strip=False, upx=True, upx_exclude=[], runtime_tmpdir=None,
    console=False, disable_windowed_traceback=False, argv_emulation=False,
    target_arch=None, codesign_identity=None, entitlements_file=None,
)
