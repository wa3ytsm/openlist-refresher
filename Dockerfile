# Use official Python image
FROM python:3.9-slim

# Set working directory
WORKDIR /app

# Install system dependencies for Playwright and Chrome
# These dependencies are required for Playwright to run Chromium
RUN apt-get update && apt-get install -y \
    wget \
    gnupg \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright and its dependencies
# We install only chromium to save space
RUN pip install playwright && \
    playwright install --with-deps chromium

# Copy application code
COPY . .

# Create data directory
RUN mkdir -p /data

# Set environment variables
# Point data directory to /data for persistence
ENV APP_DATA_DIR=/data
# Set timezone to Asia/Shanghai (optional but recommended for China users)
ENV TZ=Asia/Shanghai

# Expose the port
EXPOSE 8349

# Run the application
CMD ["python", "main.py"]
