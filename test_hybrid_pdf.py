"""
Hybrid PDF Processing Test and Demo Script

This script demonstrates the intelligent hybrid PDF processing approach
that automatically detects whether a PDF is text-based or scanned and
chooses the optimal extraction method.
"""

import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from utils.pdf_utils import extract_text_from_pdf, analyze_pdf_type
from utils.ocr_utils import is_tesseract_available
import pdfplumber

def test_pdf_analysis(pdf_path):
    """Test the PDF analysis functionality on a sample PDF"""
    if not os.path.exists(pdf_path):
        print(f"Error: PDF file not found at {pdf_path}")
        return
    
    print(f"\n=== Testing PDF Analysis: {os.path.basename(pdf_path)} ===")
    
    # Read PDF file
    with open(pdf_path, 'rb') as f:
        pdf_bytes = f.read()
    
    print(f"PDF file size: {len(pdf_bytes) / 1024:.1f} KB")
    
    # Test the hybrid extraction
    extracted_text = extract_text_from_pdf(pdf_bytes)
    
    print(f"\nExtracted text length: {len(extracted_text)} characters")
    print(f"First 500 characters:")
    print("-" * 50)
    print(extracted_text[:500])
    print("-" * 50)
    
    if "Extraction Info" in extracted_text:
        print("\nExtraction metadata found in output!")
        metadata_section = extracted_text.split("--- Extraction Info ---")[1]
        print("Metadata:", metadata_section.strip())

def check_system_requirements():
    """Check if all required components are available"""
    print("=== System Requirements Check ===")
    
    # Check pdfplumber
    try:
        import pdfplumber
        print("✅ pdfplumber: Available")
    except ImportError:
        print("❌ pdfplumber: Not available - install with 'pip install pdfplumber'")
    
    # Check pytesseract
    try:
        import pytesseract
        print("✅ pytesseract: Available")
    except ImportError:
        print("❌ pytesseract: Not available - install with 'pip install pytesseract'")
    
    # Check Tesseract OCR executable
    if is_tesseract_available():
        print("✅ Tesseract OCR: Available")
        try:
            import pytesseract
            version = pytesseract.get_tesseract_version()
            print(f"   Version: {version}")
        except:
            pass
    else:
        print("❌ Tesseract OCR: Not available")
        print("   Install from: https://github.com/tesseract-ocr/tesseract")
        print("   Windows: Download installer or use 'winget install UB-Mannheim.TesseractOCR'")
        print("   Linux: 'sudo apt install tesseract-ocr'")
        print("   macOS: 'brew install tesseract'")
    
    # Check PIL/Pillow
    try:
        from PIL import Image
        print("✅ PIL/Pillow: Available")
    except ImportError:
        print("❌ PIL/Pillow: Not available - install with 'pip install Pillow'")

def demo_pdf_types():
    """Demonstrate how the system handles different PDF types"""
    print("\n=== PDF Type Detection Demo ===")
    print("""
The hybrid PDF processing system automatically detects:

📄 TEXT-BASED PDFs:
   - Born-digital documents (created from Word, etc.)
   - PDFs with selectable text
   - Uses pdfplumber for fast, accurate extraction
   - Maintains formatting and structure
   
📸 SCANNED/IMAGE-BASED PDFs:
   - Scanned documents from physical papers
   - Photos of documents saved as PDF
   - PDFs with only images, no text layer
   - Uses Tesseract OCR for text recognition
   - Preprocesses images for optimal OCR results
   
🔄 HYBRID/MIXED PDFs:
   - Documents with both text and scanned elements
   - PDFs with poor text extraction quality
   - Uses both methods and chooses the best result
   - Combines text and OCR when beneficial

DETECTION ALGORITHM:
1. Analyzes sample pages (default: first 3 pages)
2. Counts characters per page and text density
3. Calculates confidence score for PDF type
4. Chooses extraction method based on analysis
5. Falls back to hybrid approach if uncertain
""")

def main():
    """Main demonstration function"""
    print("🏥 Medical Report PDF Processing - Hybrid Approach Demo")
    print("=" * 60)
    
    # Check system requirements
    check_system_requirements()
    
    # Demo explanation
    demo_pdf_types()
    
    # Test with sample PDF if available
    sample_pdf = "sample_medical_report.pdf"
    if os.path.exists(sample_pdf):
        test_pdf_analysis(sample_pdf)
    else:
        print(f"\n📁 To test with a real PDF, place a medical report named")
        print(f"   '{sample_pdf}' in the current directory and run this script again.")
    
    print("\n" + "=" * 60)
    print("✅ Demo complete! The hybrid system is ready for use.")
    print("\nKey Benefits:")
    print("• Automatic PDF type detection")
    print("• Optimal method selection for each document")
    print("• High accuracy for both text-based and scanned PDFs")
    print("• Enhanced preprocessing for medical documents")
    print("• Robust error handling and fallback options")

if __name__ == "__main__":
    main()
