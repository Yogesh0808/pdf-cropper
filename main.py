import sys
import os
import uuid
import io
from pathlib import Path
import platform
import subprocess
import logging
from fastapi import FastAPI, Request, UploadFile, File, BackgroundTasks, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

# ===========================
# LOGGING SETUP — CRITICAL FOR DEBUGGING IN PYINSTALLER
# ===========================
def setup_logging():
    log_file = os.path.join(os.path.dirname(__file__), "main.log")
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(message)s',
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler()  # Also print to console during dev
        ]
    )
    return logging.getLogger(__name__)

logger = setup_logging()

# ===========================
# PATH RESOLUTION FOR PYINSTALLER
# ===========================
def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# ===========================
# FASTAPI APP SETUP
# ===========================
app = FastAPI(
    title="Tiffly",
    description="Professional PDF to TIFF Converter",
    version="1.0.1"
)

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.mount("/static", StaticFiles(directory=resource_path("static")), name="static")
templates = Jinja2Templates(directory=resource_path("templates"))

# ===========================
# UTILITY FUNCTIONS — UNCHANGED (SAFE)
# ===========================
def remove_file(path: str):
    try:
        if os.path.exists(path):
            os.remove(path)
            logger.info(f"[Cleanup] Deleted: {path}")
    except Exception as e:
        logger.warning(f"[Cleanup Warning] Could not delete {path}: {e}")

def validate_pdf_file(file: UploadFile) -> None:
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

async def save_uploaded_file(file: UploadFile) -> str:
    filename = file.filename
    input_path = os.path.join(UPLOAD_FOLDER, f"{uuid.uuid4()}_{filename}")
    file_content = await file.read()
    if len(file_content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File size exceeds 10MB limit")
    with open(input_path, "wb") as f:
        f.write(file_content)
    logger.info(f"[Upload] Saved: {input_path}")
    return input_path

def get_downloads_folder() -> str:
    """Get the user's Downloads folder path (cross-platform)"""
    if sys.platform == "win32":
        import winreg
        sub_key = r'SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders'
        downloads_guid = '{374DE290-123F-4565-9164-39C4925E467B}'
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, sub_key) as key:
            location = winreg.QueryValueEx(key, downloads_guid)[0]
        return location
    elif sys.platform == "darwin":
        return os.path.join(os.path.expanduser('~'), 'Downloads')
    else:  # Linux and others
        return os.path.join(os.path.expanduser('~'), 'Downloads')

# ===========================
# HELPER TO SAVE TIFF TO DOWNLOADS
# ===========================
def save_tiff_and_respond(tiff_bytes: bytes, base_name: str, suffix: str = "") -> JSONResponse:
    """Helper to save TIFF to Downloads and return success message"""
    downloads_path = get_downloads_folder()
    output_filename = f"{base_name}{suffix}.tiff"
    output_path = os.path.join(downloads_path, output_filename)

    counter = 1
    while os.path.exists(output_path):
        output_filename = f"{base_name}{suffix} ({counter}).tiff"
        output_path = os.path.join(downloads_path, output_filename)
        counter += 1

    with open(output_path, "wb") as f:
        f.write(tiff_bytes)
    logger.info(f"[Download] Saved to: {output_path}")
    return JSONResponse({
        "success": True,
        "message": f"File saved to Downloads as: {output_filename}",
        "filename": output_filename,
        "path": output_path
    })

# ===========================
# ROUTES — NOW LAZY IMPORT CONVERT MODULE
# ===========================

@app.get("/", response_class=HTMLResponse)
def serve_home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/upload/")
async def upload_pdf_standard(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    input_path = None
    try:
        validate_pdf_file(file)
        input_path = await save_uploaded_file(file)

        # ✅ LAZY IMPORT — ONLY WHEN NEEDED
        from convert import convert_pdf_to_tiff
        tiff_bytes = convert_pdf_to_tiff(input_path, dpi=300, quality_optimized=True)
        background_tasks.add_task(remove_file, input_path)

        base_name = os.path.splitext(file.filename)[0]
        return save_tiff_and_respond(tiff_bytes, base_name, "")

    except HTTPException:
        if input_path and os.path.exists(input_path):
            remove_file(input_path)
        raise
    except Exception as e:
        if input_path and os.path.exists(input_path):
            remove_file(input_path)
        logger.exception("❌ Standard conversion failed:")
        raise HTTPException(status_code=500, detail=f"Conversion failed: {str(e)}")

@app.post("/upload/high/")
async def upload_pdf_high_quality(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    input_path = None
    try:
        validate_pdf_file(file)
        input_path = await save_uploaded_file(file)

        # ✅ LAZY IMPORT
        from convert import convert_pdf_to_tiff
        tiff_bytes = convert_pdf_to_tiff(input_path, dpi=600, quality_optimized=True, compression="tiff_lzw")
        background_tasks.add_task(remove_file, input_path)

        base_name = os.path.splitext(file.filename)[0]
        return save_tiff_and_respond(tiff_bytes, base_name, "_hq")

    except HTTPException:
        if input_path and os.path.exists(input_path):
            remove_file(input_path)
        raise
    except Exception as e:
        if input_path and os.path.exists(input_path):
            remove_file(input_path)
        logger.exception("❌ High quality conversion failed:")
        raise HTTPException(status_code=500, detail=f"High quality conversion failed: {str(e)}")

@app.post("/upload/fast/")
async def upload_pdf_fast(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    input_path = None
    try:
        validate_pdf_file(file)
        input_path = await save_uploaded_file(file)
        from convert import convert_pdf_to_tiff_fast
        tiff_bytes = convert_pdf_to_tiff_fast(input_path, dpi=300)
        background_tasks.add_task(remove_file, input_path)

        base_name = os.path.splitext(file.filename)[0]
        return save_tiff_and_respond(tiff_bytes, base_name, "_fast")

    except HTTPException:
        if input_path and os.path.exists(input_path):
            remove_file(input_path)
        raise
    except Exception as e:
        if input_path and os.path.exists(input_path):
            remove_file(input_path)
        logger.exception("❌ Fast conversion failed:")
        raise HTTPException(status_code=500, detail=f"Fast conversion failed: {str(e)}")

@app.post("/api/convert/")
async def api_convert_pdf(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    quality: str = "standard"
):
    input_path = None
    try:
        validate_pdf_file(file)
        input_path = await save_uploaded_file(file)

        if quality == "high":
            from convert import convert_pdf_to_tiff
            tiff_bytes = convert_pdf_to_tiff(input_path, dpi=600, quality_optimized=True)
            suffix = "_hq"
        elif quality == "fast":
            from convert import convert_pdf_to_tiff_fast
            tiff_bytes = convert_pdf_to_tiff_fast(input_path, dpi=300)
            suffix = "_fast"
        else:
            from convert import convert_pdf_to_tiff
            tiff_bytes = convert_pdf_to_tiff(input_path, dpi=300, quality_optimized=True)
            suffix = ""

        background_tasks.add_task(remove_file, input_path)
        base_name = os.path.splitext(file.filename)[0]
        return save_tiff_and_respond(tiff_bytes, base_name, suffix)

    except HTTPException:
        if input_path and os.path.exists(input_path):
            remove_file(input_path)
        raise
    except Exception as e:
        if input_path and os.path.exists(input_path):
            remove_file(input_path)
        logger.exception("❌ API conversion failed:")
        raise HTTPException(status_code=500, detail=f"API conversion failed: {str(e)}")

# ===========================
# OPEN FOLDER ENDPOINT — SAFE (NO IMPORT ISSUES)
# ===========================
@app.post("/api/open-folder/")
async def open_downloads_folder():
    """Open the user's Downloads folder in system file explorer"""
    try:
        downloads_path = get_downloads_folder()
        system = platform.system()
        if system == "Windows":
            os.startfile(downloads_path)
        elif system == "Darwin":
            subprocess.run(["open", downloads_path])
        else:
            subprocess.run(["xdg-open", downloads_path])
        return JSONResponse({"success": True, "message": "Opened Downloads folder"})
    except Exception as e:
        logger.exception("❌ Failed to open Downloads folder:")
        return JSONResponse({"success": False, "message": f"Failed to open folder: {str(e)}"})

# ===========================
# REVEAL FILE IN EXPLORER — SAFE
# ===========================
@app.post("/api/reveal-file/")
async def reveal_file_in_explorer(request: Request):
    try:
        body = await request.json()
        file_path = body.get("path")
        logger.info(f"📩 Received path: {file_path}")

        if not file_path:
            logger.error("❌ Missing path in request")
            raise HTTPException(status_code=400, detail="Missing file path")

        if not os.path.exists(file_path):
            logger.error(f"❌ File does not exist: {file_path}")
            raise HTTPException(status_code=400, detail="Invalid or missing file path")

        system = platform.system()
        logger.info(f"🔎 Detected OS: {system}")

        if system == "Windows":
            folder = os.path.dirname(file_path)
            logger.info(f"➡️ Opening Explorer at: {folder}")
            # Always open the folder itself
            subprocess.Popen(['explorer', folder])
        else:
            logger.error("⚠️ Non-Windows system detected.")
            raise HTTPException(status_code=400, detail="Only Windows is supported.")

        logger.info("✅ Folder open command executed successfully")
        return JSONResponse({"success": True})

    except Exception as e:
        logger.exception("❌ reveal_file_in_explorer failed:")
        return JSONResponse({"success": False, "message": str(e)})
    
# ===========================
# HEALTH & INFO ENDPOINTS — UNCHANGED
# ===========================
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "PixPlot Enterprise",
        "version": "1.0.0"
    }

@app.get("/api/info")
def api_info():
    return {
        "service": "PixPlot Enterprise PDF to TIFF Converter",
        "version": "1.0.0",
        "endpoints": {
            "/": "Web interface",
            "/upload/": "Standard quality conversion → saves to Downloads",
            "/upload/high/": "High quality conversion → saves to Downloads",
            "/upload/fast/": "Fast conversion → saves to Downloads",
            "/api/convert/": "Programmatic API → saves to Downloads",
            "/api/open-folder/": "Open Downloads folder (for desktop app)",
            "/api/reveal-file/": "Reveal specific file in explorer (for desktop app)",
            "/health": "Health check",
            "/api/info": "This endpoint"
        },
        "supported_formats": {
            "input": ["PDF"],
            "output": ["TIFF"]
        },
        "limits": {
            "max_file_size": "10MB",
            "max_pages": "Unlimited"
        }
    }

# ===========================
# DO NOT RUN UVICORN HERE IN BUNDLED APP!
# ===========================
# This file is only imported by app.py — do NOT run uvicorn directly in PyInstaller build.
# If you need to test locally, use:
#   uvicorn main:app --reload