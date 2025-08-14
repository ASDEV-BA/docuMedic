import pdfplumber
from io import BytesIO
from utils.ocr_utils import extract_text_from_image
import re
import logging

# Set up logging
logger = logging.getLogger(__name__)

def analyze_pdf_type(pdf, sample_pages=3):
    """
    Analyze PDF to determine if it's text-based or image-based.
    
    Args:
        pdf: pdfplumber PDF object
        sample_pages: Number of pages to sample for analysis
    
    Returns:
        dict: Analysis results with type, confidence, and stats
    """
    total_pages = len(pdf.pages)
    pages_to_check = min(sample_pages, total_pages)
    
    text_density_scores = []
    char_counts = []
    has_images = False
    
    for i in range(pages_to_check):
        page = pdf.pages[i]
        
        # Extract text and count characters
        page_text = page.extract_text() or ""
        char_count = len(page_text.strip())
        char_counts.append(char_count)
        
        # Calculate text density (chars per page area)
        page_width = page.width or 1
        page_height = page.height or 1
        page_area = page_width * page_height
        text_density = char_count / page_area if page_area > 0 else 0
        text_density_scores.append(text_density)
        
        # Check for images
        if page.images:
            has_images = True
    
    # Calculate metrics
    avg_char_count = sum(char_counts) / len(char_counts) if char_counts else 0
    avg_text_density = sum(text_density_scores) / len(text_density_scores) if text_density_scores else 0
    
    # Determine PDF type based on heuristics
    is_text_based = False
    confidence = 0
    
    if avg_char_count > 500:  # Good amount of text per page
        is_text_based = True
        confidence = min(95, 60 + (avg_char_count / 50))
    elif avg_char_count > 100:  # Some text but might be mixed
        is_text_based = True
        confidence = 40 + (avg_char_count / 20)
    elif avg_text_density > 0.05:  # Dense text even if low char count
        is_text_based = True
        confidence = 70
    else:  # Likely scanned/image-based
        is_text_based = False
        confidence = 80 if avg_char_count < 50 else 60
    
    return {
        "is_text_based": is_text_based,
        "confidence": min(confidence, 95),
        "avg_char_count": avg_char_count,
        "avg_text_density": avg_text_density,
        "has_images": has_images,
        "total_pages": total_pages,
        "sampled_pages": pages_to_check
    }

def extract_text_pdfplumber_enhanced(pdf):
    """
    Enhanced text extraction using pdfplumber with better formatting.
    
    Args:
        pdf: pdfplumber PDF object
    
    Returns:
        str: Extracted and formatted text
    """
    text_chunks = []
    
    for page_num, page in enumerate(pdf.pages, 1):
        try:
            # Extract text with better formatting
            page_text = page.extract_text(
                x_tolerance=3,
                y_tolerance=3,
                layout=True,
                x_density=7.25,
                y_density=13
            ) or ""
            
            if page_text.strip():
                # Clean up the text
                page_text = clean_extracted_text(page_text)
                text_chunks.append(f"--- Page {page_num} ---\n{page_text}")
                
        except Exception as e:
            logger.warning(f"Error extracting text from page {page_num}: {e}")
            continue
    
    return "\n\n".join(text_chunks)

def extract_text_ocr_enhanced(pdf, resolution=300):
    """
    Enhanced OCR extraction with optimized settings for medical documents.
    
    Args:
        pdf: pdfplumber PDF object
        resolution: Image resolution for OCR
    
    Returns:
        str: OCR-extracted text
    """
    ocr_chunks = []
    
    for page_num, page in enumerate(pdf.pages, 1):
        try:
            # Render page to high-quality image
            page_img = page.to_image(resolution=resolution)
            pil_image = getattr(page_img, "original", None) or getattr(page_img, "image", None)
            
            if pil_image is not None:
                # Convert to bytes for OCR
                buf = BytesIO()
                pil_image.save(buf, format="PNG")
                
                # Extract text using OCR
                ocr_text = extract_text_from_image(buf.getvalue()) or ""
                
                if ocr_text.strip():
                    # Clean up OCR text
                    ocr_text = clean_extracted_text(ocr_text)
                    ocr_chunks.append(f"--- Page {page_num} (OCR) ---\n{ocr_text}")
                    logger.info(f"OCR extracted {len(ocr_text)} chars from page {page_num}")
                    
        except Exception as e:
            logger.warning(f"Error performing OCR on page {page_num}: {e}")
            continue
    
    return "\n\n".join(ocr_chunks)

def extract_text_hybrid(pdf, analysis_result):
    """
    Hybrid extraction that combines both methods for optimal results.
    
    Args:
        pdf: pdfplumber PDF object
        analysis_result: Result from analyze_pdf_type
    
    Returns:
        str: Combined extracted text
    """
    text_chunks = []
    
    for page_num, page in enumerate(pdf.pages, 1):
        try:
            # Always try text extraction first
            page_text = page.extract_text(
                x_tolerance=3,
                y_tolerance=3,
                layout=True
            ) or ""
            
            page_char_count = len(page_text.strip())
            
            # Decide whether to use OCR for this page
            use_ocr = False
            
            if analysis_result["is_text_based"]:
                # For text-based PDFs, use OCR only if this page has very little text
                if page_char_count < 100:
                    use_ocr = True
            else:
                # For image-based PDFs, always use OCR but supplement with any found text
                use_ocr = True
            
            combined_text = ""
            
            if page_text.strip():
                combined_text = clean_extracted_text(page_text)
            
            if use_ocr:
                try:
                    # Render page and perform OCR
                    page_img = page.to_image(resolution=300)
                    pil_image = getattr(page_img, "original", None) or getattr(page_img, "image", None)
                    
                    if pil_image is not None:
                        buf = BytesIO()
                        pil_image.save(buf, format="PNG")
                        ocr_text = extract_text_from_image(buf.getvalue()) or ""
                        
                        if ocr_text.strip():
                            ocr_text = clean_extracted_text(ocr_text)
                            
                            # Combine text and OCR results intelligently
                            if combined_text and len(ocr_text) > len(combined_text) * 1.5:
                                # OCR found significantly more text, prefer it
                                combined_text = ocr_text
                                logger.info(f"Page {page_num}: Using OCR text (more comprehensive)")
                            elif combined_text and len(combined_text) > 50:
                                # Text extraction is good enough, use it
                                logger.info(f"Page {page_num}: Using pdfplumber text")
                            elif ocr_text:
                                # Use OCR as fallback
                                combined_text = ocr_text
                                logger.info(f"Page {page_num}: Using OCR as fallback")
                        
                except Exception as e:
                    logger.warning(f"OCR failed for page {page_num}: {e}")
            
            if combined_text:
                text_chunks.append(f"--- Page {page_num} ---\n{combined_text}")
                
        except Exception as e:
            logger.warning(f"Error processing page {page_num}: {e}")
            continue
    
    return "\n\n".join(text_chunks)

def clean_extracted_text(text):
    """
    Clean and normalize extracted text for better readability.
    
    Args:
        text: Raw extracted text
    
    Returns:
        str: Cleaned text
    """
    if not text:
        return ""
    
    # Remove excessive whitespace
    text = re.sub(r'\n\s*\n\s*\n', '\n\n', text)  # Multiple newlines to double
    text = re.sub(r'[ \t]+', ' ', text)  # Multiple spaces/tabs to single space
    
    # Fix common OCR errors in medical documents
    text = re.sub(r'\b(\d+)\s*-\s*(\d+)\b', r'\1-\2', text)  # Fix ranges like "10 - 20" to "10-20"
    text = re.sub(r'\b(\d+)\s*\.\s*(\d+)\b', r'\1.\2', text)  # Fix decimals like "12 . 5" to "12.5"
    
    # Normalize medical units
    text = re.sub(r'\bmg\s*/\s*dl\b', 'mg/dL', text, flags=re.IGNORECASE)
    text = re.sub(r'\bg\s*/\s*dl\b', 'g/dL', text, flags=re.IGNORECASE)
    text = re.sub(r'\bmmol\s*/\s*l\b', 'mmol/L', text, flags=re.IGNORECASE)
    
    return text.strip()

def extract_text_from_pdf(pdf_bytes):
    """
    Intelligent hybrid PDF text extraction that automatically chooses the best method.
    
    This function:
    1. Analyzes the PDF to determine if it's text-based or image-based
    2. Uses pdfplumber for text-based PDFs (faster, more accurate)
    3. Uses Tesseract OCR for scanned/image-based PDFs
    4. Combines both methods for mixed documents
    
    Args:
        pdf_bytes (bytes): Raw PDF data
    
    Returns:
        str: Extracted text with metadata about extraction method
    """
    if not pdf_bytes:
        return ""
    
    try:
        pdf_stream = BytesIO(pdf_bytes)
        
        with pdfplumber.open(pdf_stream) as pdf:
            # Analyze PDF type
            analysis = analyze_pdf_type(pdf)
            
            logger.info(f"PDF Analysis: {analysis}")
            
            # Choose extraction method based on analysis
            if analysis["confidence"] > 80 and analysis["is_text_based"]:
                # High confidence text-based PDF - use pdfplumber
                logger.info("Using pdfplumber extraction (text-based PDF detected)")
                extracted_text = extract_text_pdfplumber_enhanced(pdf)
                method = "pdfplumber"
                
            elif analysis["confidence"] > 80 and not analysis["is_text_based"]:
                # High confidence image-based PDF - use OCR
                logger.info("Using OCR extraction (image-based PDF detected)")
                extracted_text = extract_text_ocr_enhanced(pdf)
                method = "tesseract_ocr"
                
            else:
                # Mixed or uncertain - use hybrid approach
                logger.info("Using hybrid extraction (mixed/uncertain PDF type)")
                extracted_text = extract_text_hybrid(pdf, analysis)
                method = "hybrid"
            
            # Add extraction metadata
            if extracted_text:
                metadata = f"\n\n--- Extraction Info ---\n"
                metadata += f"Method: {method}\n"
                metadata += f"PDF Type: {'Text-based' if analysis['is_text_based'] else 'Image-based'}\n"
                metadata += f"Confidence: {analysis['confidence']:.1f}%\n"
                metadata += f"Pages: {analysis['total_pages']}\n"
                metadata += f"Avg chars/page: {analysis['avg_char_count']:.0f}\n"
                
                final_text = extracted_text + metadata
                
                logger.info(f"Extraction complete: {len(final_text)} total characters using {method}")
                return final_text
            else:
                logger.warning("No text extracted from PDF")
                return "No text could be extracted from this PDF document."
                
    except Exception as e:
        logger.error(f"PDF extraction failed: {e}")
        return f"Error extracting text from PDF: {str(e)}"
