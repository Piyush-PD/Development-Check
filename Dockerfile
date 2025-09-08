FROM python:3.11-slim

WORKDIR /app

ARG APP_NAME

ENV APP_NAME=$APP_NAME

# Install system dependencies
RUN apt-get update && apt-get install -y \
    git \
    curl \
    libgl1-mesa-dev \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --upgrade pip setuptools wheel \
    && pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

RUN echo "App Name is: $APP_NAME"
RUN sed -i "s|\${APP_NAME}|$APP_NAME|g" custom_path.py
RUN python custom_path.py

# Create directory for translated projects if it doesn't exist
# RUN mkdir -p /app/translated_project

# Set environment variables
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

# Expose the port that FastAPI runs on
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Default command to start the FastAPI application
CMD ["python", "main.py"]
