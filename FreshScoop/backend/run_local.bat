@echo off
echo Starting FreshScoop backend locally...

REM Check if Python environment is set up
if not exist ".venv\Scripts\activate" (
    echo Creating virtual environment...
    uv venv
    call .venv\Scripts\activate
    echo Installing dependencies...
    uv pip install -r requirements.txt
    uv pip install https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.6.0/en_core_web_sm-3.6.0-py3-none-any.whl
) else (
    call .venv\Scripts\activate
)

echo Checking if Docker is running...
docker ps >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Docker does not appear to be running.
    echo Please start Docker Desktop and make sure the PostgreSQL container is running.
    exit /b 1
)

echo Checking if PostgreSQL container is running...
docker ps | findstr "freshscoop-postgres" >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: PostgreSQL container is not running.
    echo Please start the container with: docker-compose up -d postgres
    exit /b 1
)

echo Using localhost database connection

REM Set Python path for module imports
set PYTHONPATH=%CD%

echo Running article analysis to generate summaries, sentiment, and bias information...
echo WARNING: Articles that cannot be fully analyzed will be DELETED from the database!
python scripts/generate_article_analysis.py --confirm
if %errorlevel% neq 0 (
    echo WARNING: Article analysis script encountered an error but continuing with server startup.
)

echo Starting backend server with Docker PostgreSQL database...
echo You can connect to the frontend at http://localhost:3000
echo Backend API will be available at http://localhost:8090

uvicorn app.main:app --host 0.0.0.0 --port 8090 --reload 