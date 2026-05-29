# Use a lightweight official Python runtime as a parent image
FROM python:3.11-slim

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Set the working directory in the container
WORKDIR /app

# Copy the requirements file into the container
COPY requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy the application code
COPY app.py env_loader.py ./
# Copy config.json if present, or users can mount it
COPY config.json* ./

# Expose the port uvicorn runs on
EXPOSE 8000

# Start the application
CMD ["python", "app.py"]
