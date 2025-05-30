#!/bin/bash
echo "Starting FreshScoop backend locally..."

# Check if Python environment is set up
if [ ! -d ".venv" ]; then
    echo "Creating virtual environment..."
    uv venv
    source .venv/bin/activate
    echo "Installing dependencies..."
    uv pip install -r requirements.txt
    uv pip install https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.6.0/en_core_web_sm-3.6.0-py3-none-any.whl
else
    source .venv/bin/activate
fi

# Check if Docker is running
echo "Checking if Docker is running..."
if ! docker ps > /dev/null 2>&1; then
    echo "ERROR: Docker does not appear to be running."
    echo "Please start Docker and make sure the PostgreSQL container is running."
    exit 1
fi

# Check if PostgreSQL container is running
echo "Checking if PostgreSQL container is running..."
if ! docker ps | grep -q "freshscoop-postgres"; then
    echo "ERROR: PostgreSQL container is not running."
    echo "Please start the container with: docker-compose up -d postgres"
    exit 1
fi

# Use localhost with the proper port
echo "Using localhost database connection"

# Set Python path for module imports
export PYTHONPATH=$(pwd)

echo "Starting backend server with Docker PostgreSQL database..."
echo "You can connect to the frontend at http://localhost:3000"
echo "Backend API will be available at http://localhost:8090"

uvicorn app.main:app --host 0.0.0.0 --port 8090 --reload 