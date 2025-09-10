from fastapi import FastAPI, Request, UploadFile, File, BackgroundTasks, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import os
import uuid
import io
from convert import convert_pdf_to_tiff, convert_pdf_to_tiff_fast

app = FastAPI(
    title="PixPlot Enterprise",
    description="Professional PDF to TIFF Conversion Service",
    version="1.0.0"
)

# Folder for temporary uploads
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Mount static and template folders
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Clean up function after conversion
def remove_file(path: str):
    """Remove uploaded file after processing"""
    if os.path.exists(path):
        os.remove(path)

def validate_pdf_file(file: UploadFile) -> None:
    """Validate uploaded PDF file"""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

async def save_uploaded_file(file: UploadFile) -> str:
    """Save uploaded file and return the file path"""
    filename = file.filename
    input_path = os.path.join(UPLOAD_FOLDER, f"{uuid.uuid4()}_{filename}")
    
    # Read file content and check size
    file_content = await file.read()
    if len(file_content) > 10 * 1024 * 1024:  # 10MB limit
        raise HTTPException(status_code=413, detail="File size exceeds 10MB limit")
    
    # Save file
    with open(input_path, "wb") as f:
        f.write(file_content)
    
    return input_path

@app.get("/", response_class=HTMLResponse)
def serve_home(request: Request):
    """Serve the main homepage with upload form"""
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/upload/")
async def upload_pdf_standard(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    """
    Standard quality PDF to TIFF conversion
    - 300 DPI
    - Quality optimized processing
    - Recommended for most use cases
    """
    input_path = None
    try:
        validate_pdf_file(file)
        input_path = await save_uploaded_file(file)
        
        # Convert PDF to TIFF using standard quality
        tiff_bytes = convert_pdf_to_tiff(
            input_path, 
            dpi=300, 
            quality_optimized=True
        )
        
        # Schedule cleanup
        background_tasks.add_task(remove_file, input_path)
        
        # Generate output filename
        base_name = os.path.splitext(file.filename)[0]
        output_filename = f"{base_name}.tiff"
        
        # Return streaming response with proper headers for download
        return StreamingResponse(
            io.BytesIO(tiff_bytes),
            media_type="image/tiff",
            headers={
                "Content-Disposition": f"attachment; filename=\"{output_filename}\"",
                "Content-Length": str(len(tiff_bytes))
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        # Clean up file if it exists
        if input_path and os.path.exists(input_path):
            os.remove(input_path)
        raise HTTPException(status_code=500, detail=f"Conversion failed: {str(e)}")

@app.post("/upload/high/")
async def upload_pdf_high_quality(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    """
    High quality PDF to TIFF conversion
    - 600 DPI
    - Enhanced quality processing
    - Slower processing time
    """
    input_path = None
    try:
        validate_pdf_file(file)
        input_path = await save_uploaded_file(file)
        
        # Convert PDF to TIFF using high quality settings
        tiff_bytes = convert_pdf_to_tiff(
            input_path, 
            dpi=600, 
            quality_optimized=True,
            compression="tiff_lzw"
        )
        
        # Schedule cleanup
        background_tasks.add_task(remove_file, input_path)
        
        # Generate output filename
        base_name = os.path.splitext(file.filename)[0]
        output_filename = f"{base_name}_hq.tiff"
        
        # Return streaming response with proper headers for download
        return StreamingResponse(
            io.BytesIO(tiff_bytes),
            media_type="image/tiff",
            headers={
                "Content-Disposition": f"attachment; filename=\"{output_filename}\"",
                "Content-Length": str(len(tiff_bytes))
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        # Clean up file if it exists
        if input_path and os.path.exists(input_path):
            os.remove(input_path)
        raise HTTPException(status_code=500, detail=f"High quality conversion failed: {str(e)}")

@app.post("/upload/fast/")
async def upload_pdf_fast(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    """
    Fast PDF to TIFF conversion
    - 300 DPI
    - Minimal processing for speed
    - Basic quality output
    """
    input_path = None
    try:
        validate_pdf_file(file)
        input_path = await save_uploaded_file(file)
        
        # Convert PDF to TIFF using fast conversion
        tiff_bytes = convert_pdf_to_tiff_fast(input_path, dpi=300)
        
        # Schedule cleanup
        background_tasks.add_task(remove_file, input_path)
        
        # Generate output filename
        base_name = os.path.splitext(file.filename)[0]
        output_filename = f"{base_name}_fast.tiff"
        
        # Return streaming response with proper headers for download
        return StreamingResponse(
            io.BytesIO(tiff_bytes),
            media_type="image/tiff",
            headers={
                "Content-Disposition": f"attachment; filename=\"{output_filename}\"",
                "Content-Length": str(len(tiff_bytes))
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        # Clean up file if it exists
        if input_path and os.path.exists(input_path):
            os.remove(input_path)
        raise HTTPException(status_code=500, detail=f"Fast conversion failed: {str(e)}")

# API endpoint for external/programmatic access
@app.post("/api/convert/")
async def api_convert_pdf(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    quality: str = "standard"
):
    """
    API endpoint for programmatic PDF to TIFF conversion
    
    Parameters:
    - file: PDF file to convert
    - quality: Conversion quality ('standard', 'high', 'fast')
    
    Returns:
    - TIFF file as response
    """
    input_path = None
    try:
        validate_pdf_file(file)
        input_path = await save_uploaded_file(file)
        
        # Convert based on quality parameter
        if quality == "high":
            tiff_bytes = convert_pdf_to_tiff(
                input_path, 
                dpi=600, 
                quality_optimized=True
            )
            suffix = "_hq"
        elif quality == "fast":
            tiff_bytes = convert_pdf_to_tiff_fast(input_path, dpi=300)
            suffix = "_fast"
        else:  # standard
            tiff_bytes = convert_pdf_to_tiff(
                input_path, 
                dpi=300, 
                quality_optimized=True
            )
            suffix = ""
        
        # Schedule cleanup
        background_tasks.add_task(remove_file, input_path)
        
        # Generate output filename
        base_name = os.path.splitext(file.filename)[0]
        output_filename = f"{base_name}{suffix}.tiff"
        
        # Return streaming response with proper headers for download
        return StreamingResponse(
            io.BytesIO(tiff_bytes),
            media_type="image/tiff",
            headers={
                "Content-Disposition": f"attachment; filename=\"{output_filename}\"",
                "Content-Length": str(len(tiff_bytes))
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        # Clean up file if it exists
        if input_path and os.path.exists(input_path):
            os.remove(input_path)
        raise HTTPException(status_code=500, detail=f"API conversion failed: {str(e)}")

@app.get("/health")
def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "PixPlot Enterprise",
        "version": "1.0.0"
    }

@app.get("/api/info")
def api_info():
    """API information endpoint"""
    return {
        "service": "PixPlot Enterprise PDF to TIFF Converter",
        "version": "1.0.0",
        "endpoints": {
            "/": "Web interface",
            "/upload/": "Standard quality conversion (300 DPI)",
            "/upload/high/": "High quality conversion (600 DPI)",
            "/upload/fast/": "Fast conversion (300 DPI, minimal processing)",
            "/api/convert/": "Programmatic API with quality parameter",
            "/health": "Health check",
            "/api/info": "This endpoint"
        },
        "supported_formats": {
            "input": ["PDF"],
            "output": ["TIFF"]
        },
        "limits": {
            "max_file_size": "20MB",
            "max_pages": "Unlimited"
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)