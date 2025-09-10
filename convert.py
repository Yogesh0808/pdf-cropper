import fitz  # PyMuPDF
from PIL import Image
import io
from typing import Optional, Tuple, List
import numpy as np
import logging
import os

# Set up logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=getattr(logging, LOG_LEVEL))
logger = logging.getLogger(__name__)

def convert_pdf_to_tiff(input_pdf_path: str, 
                       dpi: int = 300, 
                       page_num: int = 0,
                       quality_optimized: bool = True,
                       compression: str = "tiff_lzw") -> bytes:
    """
    Convert PDF page to TIFF with enhanced speed and quality options.
    
    Args:
        input_pdf_path: Path to input PDF file
        dpi: Target DPI for output image (default: 300)
        page_num: Page number to convert (default: 0)
        quality_optimized: Use quality-optimized conversion (default: True)
        compression: TIFF compression method (default: "tiff_lzw")
    
    Returns:
        bytes: TIFF image data
        
    Raises:
        ValueError: If page number is invalid
        Exception: If conversion fails
    """
    
    doc = None
    try:
        logger.debug(f"Starting PDF conversion: {input_pdf_path}, DPI: {dpi}, Page: {page_num}")
        
        # Open PDF document
        doc = fitz.open(input_pdf_path)
        
        # Validate page number
        if page_num >= len(doc):
            raise ValueError(f"Page {page_num} not found. PDF has {len(doc)} pages.")
        
        page = doc[page_num]
        
        # Calculate zoom factor based on DPI
        zoom = dpi / 72.0
        mat = fitz.Matrix(zoom, zoom)
        
        if quality_optimized:
            logger.debug("Using quality-optimized rendering")
            # Enhanced rendering with better quality settings
            pix = page.get_pixmap(
                matrix=mat,
                dpi=dpi,
                colorspace=fitz.csRGB,  # Use RGB colorspace
                clip=None,
                alpha=False,  # No alpha channel for faster processing
                annots=True  # Include annotations
            )
        else:
            logger.debug("Using standard rendering")
            # Fast rendering for speed optimization
            pix = page.get_pixmap(matrix=mat)
        
        # Convert to PIL Image more efficiently
        if pix.alpha:
            # Handle images with alpha channel
            img = Image.frombytes("RGBA", [pix.width, pix.height], pix.samples)
            logger.debug("Converted RGBA image")
        else:
            # Standard RGB image
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            logger.debug("Converted RGB image")
        
        # Enhanced binary conversion with better thresholding
        logger.debug("Converting to binary image")
        bw_img = convert_to_binary_optimized(img)
        
        # Save to in-memory buffer with optimized settings
        buffer = io.BytesIO()
        
        # Use optimized save parameters
        save_kwargs = {
            'format': "TIFF",
            'compression': compression,
        }
        
        # Add quality settings for certain compression types
        if compression in ["tiff_lzw", "tiff_packbits"]:
            save_kwargs['predictor'] = 2  # Horizontal differencing for better compression
        
        logger.debug(f"Saving TIFF with compression: {compression}")
        bw_img.save(buffer, **save_kwargs)
        buffer.seek(0)
        
        logger.info("PDF conversion completed successfully")
        return buffer.read()
        
    except Exception as e:
        logger.error(f"PDF conversion failed: {str(e)}")
        raise
        
    finally:
        # Ensure document is properly closed
        if doc:
            doc.close()

def convert_to_binary_optimized(img: Image.Image) -> Image.Image:
    """
    Optimized binary conversion with better thresholding algorithms.
    
    Args:
        img: Input PIL Image
        
    Returns:
        PIL Image in binary mode
    """
    try:
        # Convert to grayscale first
        gray_img = img.convert("L")
        
        # Use Otsu's method for automatic threshold selection
        # This often produces better results than fixed threshold
        threshold = calculate_otsu_threshold(gray_img)
        logger.debug(f"Calculated Otsu threshold: {threshold}")
        
        # Apply threshold with optimized point operation
        bw_img = gray_img.point(lambda x: 0 if x < threshold else 255, mode='1')
        
        return bw_img
        
    except Exception as e:
        logger.warning(f"Optimized binary conversion failed, using simple threshold: {str(e)}")
        # Fallback to simple conversion
        gray_img = img.convert("L")
        return gray_img.point(lambda x: 0 if x < 128 else 255, mode='1')

def calculate_otsu_threshold(img: Image.Image) -> int:
    """
    Calculate optimal threshold using Otsu's method.
    This provides better binary conversion than fixed thresholds.
    
    Args:
        img: Grayscale PIL Image
        
    Returns:
        Optimal threshold value (0-255)
    """
    try:
        # Convert to numpy array for faster histogram calculation
        img_array = np.array(img)
        
        # Calculate histogram
        hist = np.histogram(img_array, bins=256, range=(0, 256))[0]
        
        # Otsu's method implementation
        total_pixels = img_array.size
        current_max = 0
        threshold = 0
        sum_total = 0
        sum_foreground = 0
        weight_background = 0
        weight_foreground = 0
        
        for i in range(256):
            sum_total += i * hist[i]
        
        for i in range(256):
            weight_background += hist[i]
            if weight_background == 0:
                continue
                
            weight_foreground = total_pixels - weight_background
            if weight_foreground == 0:
                break
                
            sum_foreground += i * hist[i]
            
            mean_background = sum_foreground / weight_background
            mean_foreground = (sum_total - sum_foreground) / weight_foreground
            
            # Calculate between-class variance
            variance_between = weight_background * weight_foreground * \
                              (mean_background - mean_foreground) ** 2
                              
            if variance_between > current_max:
                current_max = variance_between
                threshold = i
        
        # Fallback to simple threshold if Otsu fails
        return threshold if threshold > 0 else 128
        
    except Exception as e:
        logger.warning(f"Otsu threshold calculation failed: {str(e)}")
        return 128  # Fallback threshold

def convert_pdf_to_tiff_fast(input_pdf_path: str, 
                            dpi: int = 300, 
                            page_num: int = 0) -> bytes:
    """
    Ultra-fast PDF to TIFF conversion with minimal processing.
    
    Args:
        input_pdf_path: Path to input PDF file
        dpi: Target DPI for output image (default: 300)
        page_num: Page number to convert (default: 0)
    
    Returns:
        bytes: TIFF image data
        
    Raises:
        ValueError: If page number is invalid
        Exception: If conversion fails
    """
    doc = None
    try:
        logger.debug(f"Starting fast PDF conversion: {input_pdf_path}, DPI: {dpi}")
        
        doc = fitz.open(input_pdf_path)
        
        # Validate page number
        if page_num >= len(doc):
            raise ValueError(f"Page {page_num} not found. PDF has {len(doc)} pages.")
        
        page = doc[page_num]
        
        # High zoom for good quality
        zoom = dpi / 72.0
        mat = fitz.Matrix(zoom, zoom)
        
        # Fast pixmap generation
        pix = page.get_pixmap(
            matrix=mat,
            alpha=False
        )
        
        # Direct binary conversion without intermediate steps
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        gray_img = img.convert("L")
        
        # Simple but fast thresholding
        bw_img = gray_img.point(lambda x: 0 if x < 128 else 255, mode='1')
        
        # Fast save with minimal compression
        buffer = io.BytesIO()
        bw_img.save(buffer, format="TIFF", compression="tiff_lzw")
        buffer.seek(0)
        
        logger.info("Fast PDF conversion completed")
        return buffer.read()
        
    except Exception as e:
        logger.error(f"Fast PDF conversion failed: {str(e)}")
        raise
        
    finally:
        if doc:
            doc.close()

def convert_pdf_pages_to_tiff(input_pdf_path: str, 
                             dpi: int = 300,
                             page_range: Optional[Tuple[int, int]] = None,
                             quality_optimized: bool = True) -> List[bytes]:
    """
    Convert multiple PDF pages to TIFF images.
    
    Args:
        input_pdf_path: Path to input PDF file
        dpi: Target DPI for output images (default: 300)
        page_range: Tuple of (start_page, end_page) or None for all pages
        quality_optimized: Use quality optimization (default: True)
    
    Returns:
        List of TIFF image bytes
        
    Raises:
        Exception: If conversion fails
    """
    doc = None
    tiff_images = []
    
    try:
        logger.debug(f"Starting batch PDF conversion: {input_pdf_path}")
        doc = fitz.open(input_pdf_path)
        
        # Determine page range
        if page_range:
            start_page, end_page = page_range
            end_page = min(end_page, len(doc))
        else:
            start_page, end_page = 0, len(doc)
        
        logger.debug(f"Converting pages {start_page} to {end_page-1}")
        
        # Process pages in batch
        for page_num in range(start_page, end_page):
            logger.debug(f"Processing page {page_num}")
            page = doc[page_num]
            
            zoom = dpi / 72.0
            mat = fitz.Matrix(zoom, zoom)
            
            if quality_optimized:
                pix = page.get_pixmap(
                    matrix=mat, 
                    colorspace=fitz.csRGB, 
                    alpha=False,
                    annots=True
                )
            else:
                pix = page.get_pixmap(matrix=mat)
            
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            
            if quality_optimized:
                bw_img = convert_to_binary_optimized(img)
            else:
                gray_img = img.convert("L")
                bw_img = gray_img.point(lambda x: 0 if x < 128 else 255, mode='1')
            
            buffer = io.BytesIO()
            bw_img.save(buffer, format="TIFF", compression="tiff_lzw", predictor=2)
            buffer.seek(0)
            
            tiff_images.append(buffer.read())
            
        logger.info(f"Batch conversion completed: {len(tiff_images)} pages")
        return tiff_images
        
    except Exception as e:
        logger.error(f"Batch PDF conversion failed: {str(e)}")
        raise
        
    finally:
        if doc:
            doc.close()

def get_pdf_info(input_pdf_path: str) -> dict:
    """
    Get information about a PDF file.
    
    Args:
        input_pdf_path: Path to input PDF file
        
    Returns:
        Dictionary with PDF information
    """
    doc = None
    try:
        doc = fitz.open(input_pdf_path)
        
        info = {
            "page_count": len(doc),
            "metadata": doc.metadata,
            "is_encrypted": doc.is_encrypted,
            "pages_info": []
        }
        
        # Get info for each page
        for page_num in range(min(len(doc), 5)):  # Limit to first 5 pages for performance
            page = doc[page_num]
            page_info = {
                "page_number": page_num,
                "width": page.rect.width,
                "height": page.rect.height,
                "rotation": page.rotation
            }
            info["pages_info"].append(page_info)
            
        return info
        
    except Exception as e:
        logger.error(f"Failed to get PDF info: {str(e)}")
        raise
        
    finally:
        if doc:
            doc.close()