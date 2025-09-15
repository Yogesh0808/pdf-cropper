# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec file for Tiffly Desktop Application
Optimized for reliability and proper resource bundling
"""

import os
import sys
from pathlib import Path

# Application metadata
APP_NAME = 'Tiffly'
APP_VERSION = '1.0.2'
APP_DESCRIPTION = 'PDF to TIFF Converter'

block_cipher = None

# Data files to include
datas = [
    ('templates', 'templates'),
    ('static', 'static'),
]

# Add WebView2 bootstrapper if it exists
webview2_path = 'MicrosoftEdgeWebview2Setup.exe'
if os.path.exists(webview2_path):
    datas.append((webview2_path, '.'))

# Hidden imports for proper bundling
hiddenimports = [
    # Core FastAPI and Uvicorn
    'fastapi',
    'uvicorn',
    'uvicorn.logging',
    'uvicorn.loops',
    'uvicorn.loops.auto',
    'uvicorn.protocols',
    'uvicorn.protocols.http',
    'uvicorn.protocols.http.auto',
    'uvicorn.protocols.websockets',
    'uvicorn.protocols.websockets.auto',
    'uvicorn.lifespan',
    'uvicorn.lifespan.on',
    
    # FastAPI dependencies
    'jinja2',
    'starlette',
    'starlette.applications',
    'starlette.routing',
    'starlette.responses',
    'starlette.staticfiles',
    'starlette.templating',
    'starlette.middleware',
    'starlette.middleware.cors',
    
    # WebView
    'webview',
    'webview.platforms',
    'webview.platforms.winforms',
    'webview.platforms.edgechromium',
    'webview.platforms.cef',
    'webview.platforms.qt',
    'webview.platforms.cocoa',
    
    # Image processing
    'PIL',
    'PIL._tkinter_finder',
    'fitz',  # PyMuPDF
    'numpy',
    
    # System libraries
    'multipart',
    'python_multipart',
    'email.mime',
    'email.mime.multipart',
    'email.mime.text',
    
    # Conversion module
    'convert',
]

# Files to exclude for smaller build
excludes = [
    'tkinter',
    'matplotlib',
    'PyQt5',
    'PySide2',
    'jupyter',
    'IPython',
    'sphinx',
    'pytest',
]

a = Analysis(
    ['tiffly_app.py'],  # Main entry point
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

# Remove duplicate files
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,  # Set to True for debugging
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version=f'version_info.txt',  # Create this file for version info
    icon='icon.ico' if os.path.exists('icon.ico') else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name=APP_NAME
)