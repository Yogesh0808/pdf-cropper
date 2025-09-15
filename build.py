#!/usr/bin/env python3
"""
Fixed / Optimised Build Script for Tiffly Desktop App
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path
import zipfile
import requests
import time

APP_NAME = "Tiffly"
VERSION = "2.0.0"
BUILD_DIR = Path("build")
DIST_DIR = Path("dist")
SPEC_FILE = Path(f"{APP_NAME}.spec")
ICON_FILE = Path("tiff_icon.ico")
VERSION_FILE = Path("version_info.txt")


def log(msg, level="INFO"):
    print(f"[{level}] {msg}")


def clean():
    """Remove old build artifacts."""
    for p in (BUILD_DIR, DIST_DIR):
        if p.exists():
            shutil.rmtree(p)
            log(f"Removed {p}")
    for spec in Path(".").glob("*.spec"):
        spec.unlink()
        log(f"Removed {spec}")


def validate():
    """Check required files & packages."""
    required = ["app.py", "convert.py", "templates", "static"]
    missing = [r for r in required if not Path(r).exists()]
    if missing:
        log(f"Missing: {', '.join(missing)}", "ERROR")
        return False
    try:
        import fastapi, uvicorn, jinja2, webview  # noqa
        import fitz, PIL, numpy, requests         # noqa
    except ImportError as e:
        log(f"Missing dependency: {e}", "ERROR")
        log("Run: pip install fastapi uvicorn jinja2 pywebview PyMuPDF Pillow numpy requests pythonnet")
        return False
    return True


def download_webview2():
    """Download WebView2 bootstrapper for offline install (optional)."""
    exe = Path("MicrosoftEdgeWebview2Setup.exe")
    if exe.exists():
        return
    log("Downloading WebView2 bootstrapper...")
    url = "https://go.microsoft.com/fwlink/p/?LinkId=2124703"
    try:
        r = requests.get(url, stream=True, timeout=30)
        r.raise_for_status()
        with open(exe, "wb") as f:
            for chunk in r.iter_content(8192):
                f.write(chunk)
        log("WebView2 bootstrapper downloaded.")
    except Exception as e:
        log(f"Warning: WebView2 download failed ({e})", "WARN")


def create_version_info():
    content = f'''# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=({VERSION.replace('.', ', ')}, 0),
    prodvers=({VERSION.replace('.', ', ')}, 0),
    mask=0x3f,
    flags=0x0,
    OS=0x4,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        '040904B0', [
          StringStruct('CompanyName', 'Your Company'),
          StringStruct('FileDescription', 'PDF to TIFF Converter'),
          StringStruct('FileVersion', '{VERSION}'),
          StringStruct('InternalName', '{APP_NAME}'),
          StringStruct('OriginalFilename', '{APP_NAME}.exe'),
          StringStruct('ProductName', '{APP_NAME}'),
          StringStruct('ProductVersion', '{VERSION}')
        ])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)'''
    VERSION_FILE.write_text(content, encoding="utf-8")
    log("Version info file created.")


def create_spec():
    """Generate a PyInstaller spec with correct datas & hidden imports."""
    datas = [
        ("templates", "templates"),
        ("static", "static"),
    ]
    if Path("MicrosoftEdgeWebview2Setup.exe").exists():
        datas.append(("MicrosoftEdgeWebview2Setup.exe", "."))

    hidden_imports = [
        "fastapi", "uvicorn", "jinja2",
        "webview", "webview.platforms.edgechromium",
        "PIL", "fitz", "numpy", "multipart",
        "clr_loader.types", "clr"
    ]

    spec = f"""
# -*- mode: python ; coding: utf-8 -*-
block_cipher = None

a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
    datas={datas},
    hiddenimports={hidden_imports},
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
    name='{APP_NAME}',
    debug=False,
    strip=False,
    upx=True,
    console=False,
    version='version_info.txt',
    icon='{ICON_FILE}' if Path('{ICON_FILE}').exists() else None
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    name='{APP_NAME}'
)
"""
    SPEC_FILE.write_text(spec, encoding="utf-8")
    log(f"Spec file created: {SPEC_FILE}")


def build():
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--clean", "--noconfirm", "--log-level=INFO",
        "--collect-binaries", "pythonnet",
        str(SPEC_FILE)
    ]
    log("Running PyInstaller build...")
    result = subprocess.run(cmd, text=True)
    if result.returncode != 0:
        log("Build failed.", "ERROR")
        sys.exit(1)
    log("✅ Build completed.")


def package_zip():
    app_dir = DIST_DIR / APP_NAME
    if not app_dir.exists():
        log("dist folder missing", "ERROR")
        return
    zip_path = DIST_DIR / f"{APP_NAME}_v{VERSION}_Windows.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in app_dir.rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(app_dir))
    size = zip_path.stat().st_size / (1024 * 1024)
    log(f"Distribution package: {zip_path} ({size:.1f} MB)")


def main():
    log(f"🚀 Starting {APP_NAME} v{VERSION} build")
    if not validate():
        sys.exit(1)
    clean()
    download_webview2()
    create_version_info()
    create_spec()
    build()
    package_zip()
    log("🎉 Build process finished!")


if __name__ == "__main__":
    main()