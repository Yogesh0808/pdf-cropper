#!/usr/bin/env python3
"""
Robust desktop application entry point for Tiffly
Single-file approach with proper resource handling
"""

import os
import sys
import threading
import time
import socket
import requests
import logging
import subprocess
from pathlib import Path
from contextlib import closing
import tempfile
import atexit

# Set up logging first
def setup_logging():
    log_file = os.path.join(os.path.dirname(sys.executable if getattr(sys, 'frozen', False) else __file__), "tiffly_app.log")
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(__name__)

logger = setup_logging()

def get_resource_path(relative_path: str) -> str:
    """Get absolute path to resource, works for dev and PyInstaller"""
    if getattr(sys, 'frozen', False):
        # Running in PyInstaller bundle
        base_path = sys._MEIPASS
    else:
        # Running in development
        base_path = os.path.dirname(os.path.abspath(__file__))
    
    full_path = os.path.join(base_path, relative_path)
    logger.debug(f"Resource path: {relative_path} -> {full_path}")
    return full_path


def find_free_port(start_port=8000, max_attempts=20):
    """Find a free port starting from start_port"""
    for i in range(max_attempts):
        port = start_port + i
        with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as sock:
            try:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind(('127.0.0.1', port))
                logger.info(f"Found free port: {port}")
                return port
            except OSError:
                continue
    
    raise RuntimeError(f"No free ports found in range {start_port}-{start_port + max_attempts}")

def validate_resources():
    """Validate that all required resources are available"""
    required_resources = ['templates', 'static']
    missing_resources = []
    
    for resource in required_resources:
        path = get_resource_path(resource)
        if not os.path.exists(path):
            missing_resources.append(f"{resource} -> {path}")
    
    if missing_resources:
        error_msg = "Missing required resources:\n" + "\n".join(missing_resources)
        logger.error(error_msg)
        raise FileNotFoundError(error_msg)
    
    logger.info("All required resources validated")

def create_server_app():
    """Create and configure the FastAPI application"""
    import uuid
    import io
    from pathlib import Path
    import platform
    import subprocess
    from fastapi import FastAPI, Request, UploadFile, File, BackgroundTasks, HTTPException
    from fastapi.responses import HTMLResponse, JSONResponse
    from fastapi.staticfiles import StaticFiles
    from fastapi.templating import Jinja2Templates
    
    # Create FastAPI app
    app = FastAPI(
        title="Tiffly - PDF to TIFF Converter",
        description="Desktop PDF to TIFF Conversion Application",
        version="2.0.0"
    )
    
    # Setup directories
    UPLOAD_FOLDER = tempfile.mkdtemp(prefix="tiffly_uploads_")
    atexit.register(lambda: __import__('shutil').rmtree(UPLOAD_FOLDER, ignore_errors=True))
    
    # Mount static files and templates
    app.mount("/static", StaticFiles(directory=get_resource_path("static")), name="static")
    templates = Jinja2Templates(directory=get_resource_path("templates"))
    
    # Utility functions
    def remove_file(path: str):
        try:
            if os.path.exists(path):
                os.remove(path)
                logger.debug(f"Cleaned up: {path}")
        except Exception as e:
            logger.warning(f"Cleanup warning for {path}: {e}")

    def validate_pdf_file(file: UploadFile) -> None:
        if not file.filename:
            raise HTTPException(status_code=400, detail="No file provided")
        if not file.filename.lower().endswith('.pdf'):
            raise HTTPException(status_code=400, detail="Only PDF files are supported")

    async def save_uploaded_file(file: UploadFile) -> str:
        filename = file.filename
        input_path = os.path.join(UPLOAD_FOLDER, f"{uuid.uuid4()}_{filename}")
        file_content = await file.read()
        if len(file_content) > 50 * 1024 * 1024:  # 50MB limit
            raise HTTPException(status_code=413, detail="File size exceeds 50MB limit")
        
        with open(input_path, "wb") as f:
            f.write(file_content)
        
        logger.debug(f"Saved upload: {input_path}")
        return input_path

    def get_downloads_folder() -> str:
        """Get the user's Downloads folder (cross-platform)"""
        if sys.platform == "win32":
            import winreg
            try:
                sub_key = r'SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders'
                downloads_guid = '{374DE290-123F-4565-9164-39C4925E467B}'
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, sub_key) as key:
                    location = winreg.QueryValueEx(key, downloads_guid)[0]
                return location
            except:
                return os.path.join(os.path.expanduser('~'), 'Downloads')
        elif sys.platform == "darwin":
            return os.path.join(os.path.expanduser('~'), 'Downloads')
        else:
            return os.path.join(os.path.expanduser('~'), 'Downloads')

    def save_tiff_and_respond(tiff_bytes: bytes, base_name: str, suffix: str = "") -> JSONResponse:
        """Save TIFF to Downloads folder and return response"""
        downloads_path = get_downloads_folder()
        output_filename = f"{base_name}{suffix}.tiff"
        output_path = os.path.join(downloads_path, output_filename)

        # Handle duplicate filenames
        counter = 1
        while os.path.exists(output_path):
            output_filename = f"{base_name}{suffix} ({counter}).tiff"
            output_path = os.path.join(downloads_path, output_filename)
            counter += 1

        with open(output_path, "wb") as f:
            f.write(tiff_bytes)
        
        logger.info(f"Saved TIFF: {output_path}")
        return JSONResponse({
            "success": True,
            "message": f"File saved to Downloads: {output_filename}",
            "filename": output_filename,
            "path": output_path
        })

    # Routes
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

            # Import conversion function
            from convert import convert_pdf_to_tiff
            tiff_bytes = convert_pdf_to_tiff(input_path, dpi=300, quality_optimized=True)
            
            background_tasks.add_task(remove_file, input_path)
            base_name = os.path.splitext(file.filename)[0]
            return save_tiff_and_respond(tiff_bytes, base_name, "")

        except Exception as e:
            if input_path:
                remove_file(input_path)
            logger.exception("Standard conversion failed")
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

            from convert import convert_pdf_to_tiff
            tiff_bytes = convert_pdf_to_tiff(input_path, dpi=1200, quality_optimized=True, compression="tiff_lzw")
            
            background_tasks.add_task(remove_file, input_path)
            base_name = os.path.splitext(file.filename)[0]
            return save_tiff_and_respond(tiff_bytes, base_name, "_hq")

        except Exception as e:
            if input_path:
                remove_file(input_path)
            logger.exception("High quality conversion failed")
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

        except Exception as e:
            if input_path:
                remove_file(input_path)
            logger.exception("Fast conversion failed")
            raise HTTPException(status_code=500, detail=f"Fast conversion failed: {str(e)}")
        
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        logger.info(f"🌐 Incoming: {request.method} {request.url.path}")
        response = await call_next(request)
        logger.info(f"➡️ Status: {response.status_code} for {request.url.path}")
        return response
    
    @app.post("/api/reveal-file/")
    async def reveal_file_in_explorer(request: Request):
        print("API Call: Reveal File")
        try:
            body = await request.json()
            file_path = body.get("path")
            if not file_path or not os.path.exists(file_path):
                raise HTTPException(status_code=400, detail="Invalid or missing file path")

            # Windows Explorer syntax
            explorer_cmd = f'explorer /select,"{file_path}"'
            subprocess.run(explorer_cmd, shell=True)

            logger.info(f"✅ Revealed file in Explorer: {file_path}")
            return JSONResponse({"success": True})

        except Exception as e:
            logger.exception("❌ Failed to reveal file")
            return JSONResponse({"success": False, "message": f"Failed to reveal file: {e}"})

    @app.post("/api/open-folder/")
    async def open_downloads_folder():
        """Open Downloads folder in file explorer"""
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
            logger.exception("Failed to open Downloads folder")
            return JSONResponse({"success": False, "message": f"Failed to open folder: {str(e)}"})

    @app.get("/health")
    def health_check():
        return {
            "status": "healthy",
            "service": "Tiffly Desktop",
            "version": "1.0.2"
        }
    
    return app

def start_server(port: int) -> None:
    """Start the FastAPI server"""
    try:
        import uvicorn
        app = create_server_app()
        
        logger.info(f"Starting FastAPI server on port {port}")
        uvicorn.run(
            app,
            host="127.0.0.1",
            port=port,
            log_level="warning",
            log_config=None,
            access_log=False,
            reload=False
        )
    except Exception as e:
        logger.exception("Server startup failed")
        raise

def wait_for_server(port: int, timeout: int = 30) -> bool:
    """Wait for server to be ready"""
    logger.info("Waiting for server to be ready...")
    url = f"http://127.0.0.1:{port}/health"
    
    for attempt in range(timeout):
        try:
            response = requests.get(url, timeout=2)
            if response.status_code == 200:
                logger.info("✅ Server is ready!")
                return True
        except requests.RequestException:
            pass
        
        if attempt % 5 == 0 and attempt > 0:
            logger.info(f"⏳ Still waiting... ({attempt}/{timeout})")
        
        time.sleep(1)
    
    logger.error("❌ Server failed to start within timeout")
    return False

def ensure_webview2():
    """Ensure WebView2 is available on Windows"""
    if sys.platform != "win32":
        return True
    
    try:
        # Try to detect WebView2
        import subprocess
        result = subprocess.run(
            ['reg', 'query', 'HKEY_LOCAL_MACHINE\\SOFTWARE\\WOW6432Node\\Microsoft\\EdgeUpdate\\Clients\\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'],
            capture_output=True, text=True
        )
        if result.returncode == 0:
            logger.info("✅ WebView2 detected")
            return True
    except:
        pass
    
    logger.warning("⚠️  WebView2 may not be installed. The app might not work properly.")
    logger.info("Please install WebView2 from: https://go.microsoft.com/fwlink/p/?LinkId=2124703")
    return False

def launch_webview(port: int):
    """Launch the webview application"""
    try:
        import webview
        
        # Force EdgeChromium on Windows
        if sys.platform == "win32":
            os.environ['PYWEBVIEW_GUI'] = 'qt'
        
        url = f"http://127.0.0.1:{port}"
        logger.info(f"Opening webview: {url}")
        
        webview.create_window(
            title="Tiffly - PDF to TIFF Converter",
            url=url,
            width=1200,
            height=800,
            resizable=True,
            min_size=(900, 600)
        )
        
        webview.start(debug=False)
        
    except Exception as e:
        logger.exception("Webview launch failed")
        raise

def main():
    """Main application entry point"""
    try:
        logger.info("🚀 Tiffly Desktop Application Starting")
        validate_resources()
        ensure_webview2()
        port = find_free_port()
        server_thread = threading.Thread(
            target=start_server,
            args=(port,),
            daemon=True,
            name="FastAPI-Server"
        )
        server_thread.start()
        if not wait_for_server(port):
            logger.error("❌ Application failed to start - server not ready")
            input("Press Enter to exit...")
            return
        
        # Launch webview
        launch_webview(port)
        
    except KeyboardInterrupt:
        logger.info("Application interrupted by user")
    except Exception as e:
        logger.exception("❌ Application failed to start")
        print(f"\nError: {e}")
        input("Press Enter to exit...")
    finally:
        logger.info("🛑 Tiffly Desktop Application Shutting Down")

if __name__ == "__main__":
    main()