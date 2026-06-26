# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path
block_cipher = None
base_path = Path(SPECPATH).resolve()
icon_file = base_path / 'src' / 'assets' / 'icons' / 'ghosttrax-player.ico'


a = Analysis(
    [str(base_path / 'src' / 'player.py')],
    pathex=[str(base_path), str(base_path / 'src')],
    binaries=[],
    datas=[],
    hiddenimports=['pygame', 'tkinter', 'cdg_player_lib', 'library', 'naming'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=None,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=None)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='GhostTraxPlayer',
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
    icon=str(icon_file),
)
