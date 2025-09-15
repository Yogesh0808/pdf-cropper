
# -*- mode: python ; coding: utf-8 -*-
block_cipher = None

a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
    datas=[('templates', 'templates'), ('static', 'static'), ('MicrosoftEdgeWebview2Setup.exe', '.')],
    hiddenimports=['fastapi', 'uvicorn', 'jinja2', 'webview', 'webview.platforms.edgechromium', 'PIL', 'fitz', 'numpy', 'multipart', 'clr_loader.types', 'clr'],
    hookspath=[],
    runtime_hooks=[],
    excludes=['tkinter'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Tiffly',
    debug=False,
    strip=False,
    upx=True,
    console=False,
    version='version_info.txt',
    icon='tiff_icon.ico' if Path('tiff_icon.ico').exists() else None
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    name='Tiffly'
)
