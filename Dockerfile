# Use official Python image
FROM python:3.12-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    libpoppler-cpp-dev \
    tesseract-ocr \
    libtesseract-dev \
    poppler-utils \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy project files
COPY . .

# Expose ports for FastAPI and Streamlit
EXPOSE 8080 8501

# Set environment variables
ENV PYTHONUNBUFFERED=1

# Start both FastAPI and Streamlit
CMD ["bash", "-c", "uvicorn api.main:app --host 0.0.0.0 --port 8080 & streamlit run frontend.py --server.port 8501"]
