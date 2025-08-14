# Hybrid PDF Processing System

## Overview

This enhanced PDF processing system automatically detects whether a PDF is text-based or image-based and uses the optimal extraction method for maximum accuracy and speed.

## Architecture

### Core Components

1. **PDF Type Analyzer** (`analyze_pdf_type`)
   - Analyzes PDF structure and content
   - Calculates text density and character counts
   - Determines confidence scores for PDF type classification

2. **Text-based Extraction** (`extract_text_pdfplumber_enhanced`)
   - Uses `pdfplumber` for fast, accurate text extraction
   - Maintains document formatting and structure
   - Optimized for born-digital documents

3. **Image-based Extraction** (`extract_text_ocr_enhanced`)
   - Uses Tesseract OCR for scanned documents
   - Enhanced image preprocessing for medical documents
   - Multiple PSM (Page Segmentation Mode) configurations

4. **Hybrid Extraction** (`extract_text_hybrid`)
   - Combines both methods intelligently
   - Page-by-page analysis and method selection
   - Optimal for mixed content documents

## Automatic Detection Algorithm

```
Input: PDF document
↓
1. Sample Analysis (first 3 pages)
   - Extract text with pdfplumber
   - Count characters per page
   - Calculate text density (chars/page_area)
   - Check for embedded images
↓
2. Classification Logic
   - High char count (>500/page) → Text-based
   - Medium char count (100-500/page) → Mixed
   - Low char count (<100/page) → Image-based
   - High text density → Text-based
↓
3. Confidence Scoring
   - >80% confidence → Use single method
   - <80% confidence → Use hybrid approach
↓
4. Method Selection
   - Text-based: pdfplumber only
   - Image-based: OCR only  
   - Mixed/Uncertain: Hybrid approach
```

## Usage

### Basic Usage

```python
from utils.pdf_utils import extract_text_from_pdf

# Read PDF file
with open('medical_report.pdf', 'rb') as f:
    pdf_bytes = f.read()

# Extract text automatically
extracted_text = extract_text_from_pdf(pdf_bytes)
print(extracted_text)
```

### Manual Analysis

```python
from utils.pdf_utils import analyze_pdf_type
import pdfplumber

# Analyze PDF type manually
with open('report.pdf', 'rb') as f:
    pdf_bytes = f.read()

with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
    analysis = analyze_pdf_type(pdf)
    print(f"PDF Type: {'Text-based' if analysis['is_text_based'] else 'Image-based'}")
    print(f"Confidence: {analysis['confidence']:.1f}%")
```

## Method Selection Criteria

### Text-based PDFs (pdfplumber)
- **Criteria**: >500 chars/page OR high text density
- **Advantages**: 
  - Extremely fast extraction
  - Preserves formatting and structure
  - Perfect accuracy for digital text
- **Best for**: 
  - Lab reports generated from systems
  - Digital medical forms
  - Electronic health records

### Image-based PDFs (Tesseract OCR)
- **Criteria**: <100 chars/page AND low text density
- **Advantages**:
  - Works with scanned documents
  - Handles various image qualities
  - Medical document optimizations
- **Best for**:
  - Scanned paper reports
  - Faxed documents
  - Photos saved as PDFs

### Hybrid Approach
- **Criteria**: Medium char count OR uncertain classification
- **Process**:
  1. Try pdfplumber first for each page
  2. Use OCR if text extraction yields poor results
  3. Compare results and choose the best
  4. Combine text and OCR when beneficial
- **Best for**:
  - Mixed content documents
  - Partially scanned reports
  - Poor quality digital PDFs

## Image Preprocessing for OCR

The system includes specialized preprocessing for medical documents:

1. **EXIF Orientation Correction**: Handles rotated images
2. **Grayscale Conversion**: Improves OCR accuracy
3. **Contrast Enhancement**: Better text visibility
4. **Auto-contrast**: Adaptive brightness/contrast
5. **Sharpening**: Clearer character edges
6. **Noise Reduction**: Optional for very noisy scans

## OCR Configuration

Multiple Tesseract PSM modes are tested automatically:

- **PSM 6**: Uniform block of text (medical reports)
- **PSM 4**: Single column of text (lab results)  
- **PSM 3**: Fully automatic (mixed layouts)
- **PSM 1**: Automatic with orientation detection
- **PSM 11**: Sparse text (forms with fields)
- **PSM 12**: Single word/line (specific extractions)

## Text Cleaning & Normalization

Both extraction methods include medical-specific text cleaning:

- **Unit Normalization**: `mg / dL` → `mg/dL`
- **Range Formatting**: `10 - 20` → `10-20`
- **Decimal Correction**: `12 . 5` → `12.5`
- **Common OCR Fixes**: `O` → `0`, `I` → `1` in numbers
- **Medical Term Corrections**: Common spelling variations

## Performance Characteristics

| PDF Type | Method | Speed | Accuracy | Memory Usage |
|----------|--------|-------|----------|--------------|
| Text-based | pdfplumber | Very Fast | Perfect | Low |
| Image-based | OCR | Moderate | High | Moderate |
| Mixed | Hybrid | Moderate | High | Moderate |

## Error Handling

The system includes robust error handling:

1. **Graceful Fallbacks**: OCR if pdfplumber fails
2. **Page-level Recovery**: Skip problematic pages
3. **Method Fallbacks**: Try alternative PSM modes
4. **Memory Management**: Process large files efficiently
5. **Detailed Logging**: Track extraction methods used

## Output Format

The extracted text includes metadata about the extraction process:

```
[Extracted content...]

--- Extraction Info ---
Method: hybrid
PDF Type: Text-based
Confidence: 85.2%
Pages: 5
Avg chars/page: 1250
```

## Configuration Options

### Environment Variables
- `TESSERACT_CMD`: Path to Tesseract executable
- `OCR_RESOLUTION`: Image resolution for OCR (default: 300)
- `MAX_SAMPLE_PAGES`: Pages to analyze for type detection (default: 3)

### Method Overrides
```python
# Force OCR for all pages
extracted_text = extract_text_ocr_enhanced(pdf, resolution=400)

# Force pdfplumber only
extracted_text = extract_text_pdfplumber_enhanced(pdf)

# Custom hybrid with different thresholds
analysis_result["is_text_based"] = False  # Force OCR preference
extracted_text = extract_text_hybrid(pdf, analysis_result)
```

## Installation Requirements

### Python Packages
```bash
pip install pdfplumber pytesseract pillow
```

### System Dependencies

#### Windows
```bash
# Using winget
winget install UB-Mannheim.TesseractOCR

# Or download from: https://github.com/UB-Mannheim/tesseract/wiki
```

#### Linux
```bash
sudo apt update
sudo apt install tesseract-ocr
```

#### macOS
```bash
brew install tesseract
```

## Testing

Run the test script to verify your installation:

```bash
python test_hybrid_pdf.py
```

This will:
- Check all system requirements
- Demonstrate the detection algorithm
- Test with sample PDFs if available
- Show performance characteristics

## Troubleshooting

### Common Issues

1. **"Tesseract not found"**
   - Install Tesseract OCR system package
   - Set `TESSERACT_CMD` environment variable
   - Check PATH includes Tesseract directory

2. **Poor OCR Results**
   - Increase OCR resolution (300-600 DPI)
   - Check image quality and contrast
   - Try different PSM modes manually

3. **Missing Text from Digital PDFs**
   - PDF may have unusual encoding
   - Try hybrid mode to combine methods
   - Check for password protection or DRM

4. **Memory Issues with Large PDFs**
   - Process pages individually
   - Reduce OCR resolution
   - Use streaming extraction for huge files

### Performance Optimization

1. **For Speed**: Prefer text-based detection
2. **For Accuracy**: Use hybrid approach with high-resolution OCR
3. **For Memory**: Process pages sequentially rather than all at once

## Integration with Medical Report Processor

The hybrid system is automatically used by the medical report processor:

```python
# In api/report_processor.py
extracted_text = extract_text(contents, file_extension)
```

The system automatically:
1. Detects PDF type
2. Chooses optimal extraction method
3. Applies medical-specific preprocessing
4. Returns cleaned, normalized text
5. Includes extraction metadata

This provides the best possible text extraction for medical document analysis and AI processing.
