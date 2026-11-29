FROM python:3.12-slim

WORKDIR /app

# Install system dependencies for matplotlib
RUN apt-get update && apt-get install -y \
    build-essential \
    python3-dev \
    python3-pip \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt requirements-bot.txt ./
RUN pip install --no-cache-dir -r requirements-bot.txt

# Copy the rest of the application
COPY . .

# Run as non-root user
RUN useradd -m myuser
USER myuser

# Run the application
CMD exec gunicorn --bind :$PORT --workers 1 --threads 8 --timeout 120 main:flask_app