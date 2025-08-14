#!/usr/bin/env python3
"""
DocuMedic Application Startup Script
Launches both the FastAPI backend and Streamlit frontend
"""

import subprocess
import sys
import os
import time
import threading
from pathlib import Path

def _configure_utf8_console_output():
    """Ensure stdout/stderr use UTF-8 to avoid UnicodeEncodeError on Windows consoles."""
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        # Safe fallback; if we cannot reconfigure, just proceed without emojis
        pass

def check_dependencies():
    """Check if required dependencies are installed"""
    try:
        import streamlit
        import fastapi
        import uvicorn
        print("All dependencies are installed")
        return True
    except ImportError as e:
        print(f"Missing dependency: {e}")
        print("Please run: pip install -r requirements.txt")
        return False

def start_backend():
    """Start the FastAPI backend"""
    print("Starting FastAPI backend...")
    backend_dir = Path("api")
    if backend_dir.exists():
        # Run backend without changing global working directory
        subprocess.run([sys.executable, "main.py"], cwd=str(backend_dir))
    else:
        print("Backend directory not found")
        sys.exit(1)

def start_frontend():
    """Start the Streamlit frontend"""
    print("Starting Streamlit frontend...")
    # Wait a bit for backend to start
    time.sleep(3)
    project_root = Path(__file__).parent.resolve()
    frontend_path = project_root / "frontend.py"
    subprocess.run([sys.executable, "-m", "streamlit", "run", str(frontend_path)], cwd=str(project_root))

def main():
    """Main startup function"""
    _configure_utf8_console_output()
    print("DocuMedic - Medical Report Analyzer")
    print("=" * 50)
    
    # Check dependencies
    if not check_dependencies():
        sys.exit(1)
    
    # Check if .env file exists
    if not Path(".env").exists():
        print(".env file not found. Creating template...")
        with open(".env", "w") as f:
            f.write("""# DocuMedic Configuration
API_BASE_URL=http://localhost:8080
# Hugging Face (BioMistral)
HF_API_TOKEN=
HF_API_URL=https://api-inference.huggingface.co/models/BioMistral/BioMistral-7B
""")
        print("Created .env template. Please add your OpenAI API key.")
    
    print("\nStarting DocuMedic application...")
    print("Backend will be available at: http://localhost:8080")
    print("Frontend will be available at: http://localhost:8501")
    print("API docs will be available at: http://localhost:8080/docs")
    print("\nPress Ctrl+C to stop both services")
    
    try:
        # Start backend in a separate thread
        backend_thread = threading.Thread(target=start_backend, daemon=True)
        backend_thread.start()
        
        # Start frontend in main thread
        start_frontend()
        
    except KeyboardInterrupt:
        print("\nShutting down DocuMedic...")
        sys.exit(0)

if __name__ == "__main__":
    main()
