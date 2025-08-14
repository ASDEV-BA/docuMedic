import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# API Configuration
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8080")

# File Upload Configuration
SUPPORTED_FORMATS = ["pdf", "png", "jpg", "jpeg"]
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB

# UI Configuration
PAGE_TITLE = "DocuMedic - Medical Report Analyzer"
PAGE_ICON = "🏥"
LAYOUT = "wide"

# Chat Configuration
CHAT_TIMEOUT = 30  # seconds
UPLOAD_TIMEOUT = 60  # seconds

# Colors for UI
COLORS = {
    "primary": "#2980b9",
    "secondary": "#3498db",
    "success": "#27ae60",
    "warning": "#f39c12",
    "error": "#e74c3c",
    "info": "#3498db"
}
