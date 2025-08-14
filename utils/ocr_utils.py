from typing import Any

import os
import pytesseract
from PIL import Image, ImageFilter, ImageOps, ImageEnhance
from io import BytesIO
import logging

# Set up logging
logger = logging.getLogger(__name__)

def is_tesseract_available() -> bool:
    """Return True if Tesseract executable is available and callable."""
    try:
        _ = pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False

def set_tesseract_path(path: str | None = None):
    """
    Set the path for the Tesseract OCR executable.

    - On Windows, try common install location if not provided.
    - On other systems, fall back to /usr/bin/tesseract.
    """
    if path is None:
        if os.name == "nt":
            # Try common Windows installation paths
            possible_paths = [
                r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
                r"C:\Users\%USERNAME%\AppData\Local\Tesseract-OCR\tesseract.exe"
            ]
            path = "tesseract"  # Default fallback
            for test_path in possible_paths:
                expanded_path = os.path.expandvars(test_path)
                if os.path.exists(expanded_path):
                    path = expanded_path
                    break
        else:
            path = "/usr/bin/tesseract"
    pytesseract.pytesseract.tesseract_cmd = path

def preprocess_image_for_medical_ocr(image: Image.Image) -> Image.Image:
    """
    Enhanced image preprocessing specifically optimized for medical documents.
    
    Args:
        image: PIL Image object
    
    Returns:
        PIL Image: Preprocessed image optimized for OCR
    """
    try:
        # Handle EXIF orientation
        image = ImageOps.exif_transpose(image)
        
        # Convert to grayscale for better OCR
        if image.mode != 'L':
            image = image.convert('L')
        
        # Enhance contrast - medical documents often have poor contrast
        enhancer = ImageEnhance.Contrast(image)
        image = enhancer.enhance(1.5)
        
        # Auto-contrast to improve text clarity
        image = ImageOps.autocontrast(image, cutoff=2)
        
        # Sharpen the image for better character recognition
        image = image.filter(ImageFilter.SHARPEN)
        
        # Optional: Denoise for scanned documents (mild blur then sharpen)
        # image = image.filter(ImageFilter.MedianFilter(size=3))
        # image = image.filter(ImageFilter.SHARPEN)
        
        return image
        
    except Exception as e:
        logger.warning(f"Image preprocessing failed: {e}")
        # Return original image if preprocessing fails
        return image.convert('L') if image.mode != 'L' else image

def _try_ocr_with_config(image: Image.Image, config: str) -> tuple[str, float]:
    """
    Try OCR with a specific configuration and return text with confidence.
    
    Args:
        image: PIL Image object
        config: Tesseract configuration string
    
    Returns:
        tuple: (extracted_text, confidence_score)
    """
    try:
        # Get text and confidence data
        text = pytesseract.image_to_string(image, config=config)
        
        # Get confidence data
        data = pytesseract.image_to_data(image, config=config, output_type=pytesseract.Output.DICT)
        confidences = [int(conf) for conf in data['conf'] if int(conf) > 0]
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0
        
        cleaned_text = text.strip()
        
        # Quality check: prefer results with higher confidence and reasonable text
        if cleaned_text and avg_confidence > 30:
            return cleaned_text, avg_confidence
        elif cleaned_text:
            return cleaned_text, avg_confidence
        else:
            return "", 0
            
    except Exception as e:
        logger.warning(f"OCR attempt failed with config '{config}': {e}")
        return "", 0

def extract_text_from_image(image_bytes: bytes) -> Any | None:
    """
    Enhanced text extraction from images using Tesseract OCR with medical document optimization.
    
    This function:
    1. Preprocesses images for optimal OCR results
    2. Tries multiple PSM (Page Segmentation Mode) configurations
    3. Returns the best result based on confidence scores
    4. Includes special handling for medical document layouts
    
    Args:
        image_bytes (bytes): Raw image data in bytes.
    
    Returns:
        str: Extracted text from the image, or None if extraction fails.
    """
    if not image_bytes:
        return None
        
    try:
        # Convert raw image bytes into a PIL Image object
        image = Image.open(BytesIO(image_bytes))
        
        # Preprocess image for optimal OCR
        processed_image = preprocess_image_for_medical_ocr(image)
        
        # OCR configurations optimized for medical documents
        # PSM modes: https://github.com/tesseract-ocr/tesseract/wiki/ImproveQuality
        configs = [
            "--oem 3 --psm 6 -c preserve_interword_spaces=1",  # Uniform block of text
            "--oem 3 --psm 4 -c preserve_interword_spaces=1",  # Single column of text
            "--oem 3 --psm 3 -c preserve_interword_spaces=1",  # Fully automatic page segmentation
            "--oem 3 --psm 1 -c preserve_interword_spaces=1",  # Automatic with OSD
            "--oem 3 --psm 11 -c preserve_interword_spaces=1", # Sparse text
            "--oem 3 --psm 12 -c preserve_interword_spaces=1", # Single word
        ]
        
        best_text = ""
        best_confidence = 0
        
        # Try each configuration and keep the best result
        for config in configs:
            text, confidence = _try_ocr_with_config(processed_image, config)
            
            # Prefer results with higher confidence or significantly more text
            if (confidence > best_confidence or 
                (confidence > 50 and len(text) > len(best_text) * 1.5)):
                best_text = text
                best_confidence = confidence
                
                # If we get high confidence result, we can stop early
                if confidence > 85 and len(text) > 100:
                    break
        
        # Log results
        if best_text:
            logger.info(f"OCR extracted {len(best_text)} characters with {best_confidence:.1f}% confidence")
            
            # Additional cleanup for medical documents
            best_text = clean_medical_ocr_text(best_text)
            
            return best_text if best_text.strip() else None
        else:
            logger.warning("OCR failed to extract any text")
            return None
    
    except Exception as e:
        logger.error(f"OCR extraction failed: {e}")
        return None

def clean_medical_ocr_text(text: str) -> str:
    """
    Clean OCR text with medical document specific corrections.
    
    Args:
        text: Raw OCR text
    
    Returns:
        str: Cleaned text with common OCR errors corrected
    """
    if not text:
        return ""
    
    import re
    
    # Common OCR corrections for medical documents
    corrections = {
        # Number corrections
        r'\bO(\d)': r'0\1',  # O0 -> 00
        r'(\d)O\b': r'\g<1>0',  # 1O -> 10
        r'\bI(\d)': r'1\1',  # I5 -> 15
        r'(\d)I\b': r'\g<1>1',  # 5I -> 51
        
        # Unit corrections
        r'\bmgI?dl\b': 'mg/dL',
        r'\bmg\s*/\s*dl\b': 'mg/dL',
        r'\bg\s*/\s*dl\b': 'g/dL',
        r'\bmmol\s*/\s*l\b': 'mmol/L',
        r'\bmg\s*/\s*l\b': 'mg/L',
        r'\bng\s*/\s*ml\b': 'ng/mL',
        r'\bµg\s*/\s*l\b': 'µg/L',
        
        # Common medical term corrections
        r'\bHaemoglobin\b': 'Hemoglobin',
        r'\bGlucose\s+fasting\b': 'Fasting Glucose',
        r'\bTotal\s+cholesterol\b': 'Total Cholesterol',
        
        # Range corrections
        r'(\d+)\s*-\s*(\d+)': r'\1-\2',  # 10 - 20 -> 10-20
        r'(\d+)\s*\.\s*(\d+)': r'\1.\2',  # 12 . 5 -> 12.5
        
        # Remove excessive whitespace
        r'\s+': ' ',
        r'\n\s*\n\s*\n+': '\n\n',
    }
    
    cleaned_text = text
    for pattern, replacement in corrections.items():
        cleaned_text = re.sub(pattern, replacement, cleaned_text, flags=re.IGNORECASE)
    
    return cleaned_text.strip()

# Set Tesseract path on import
set_tesseract_path()
