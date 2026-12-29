# -*- mode: python ; coding: utf-8 -*-

import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

block_cipher = None
base_path = Path(SPECPATH).resolve()
icon_file = base_path / 'src' / 'assets' / 'icons' / 'ghosttrax-player.ico'
web_dist = base_path / 'frontend' / 'dist'
assets_dir = base_path / 'src' / 'assets'

if not (web_dist / 'index.html').is_file():
    raise SystemExit(
        'frontend/dist/index.html not found. Build the frontend first: cd frontend && npm ci && npm run build'
    )

datas = [
    (str(web_dist), 'web'),
    (str(assets_dir), 'assets'),
]
binaries = []
hiddenimports = [
    'cdg_player_lib',
    'library',
    'naming',
    'trackpack',
    'server',
    'mutagen',
    'mutagen.mp3',
]

# Bundle pywebview runtime data & native bindings
for pkg in ('webview', 'proxy_tools', 'bottle'):
    try:
        d, b, h = collect_all(pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

if sys.platform == 'win32':
    for pkg in ('clr_loader', 'pythonnet'):
        try:
            d, b, h = collect_all(pkg)
            datas += d
            binaries += b
            hiddenimports += h
        except Exception:
            pass
    hiddenimports += ['clr', 'webview.platforms.edgechromium', 'webview.platforms.winforms']

a = Analysis(
    [str(base_path / 'src' / 'player.py')],
    pathex=[str(base_path), str(base_path / 'src')],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['pygame', 'tkinter', '_tkinter', 'PIL', 'Pillow', 'matplotlib', 'numpy', 'scipy'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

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
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(icon_file) if icon_file.is_file() else None,
)
