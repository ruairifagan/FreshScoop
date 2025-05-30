# FreshScoop Backend

The backend for FreshScoop is a FastAPI application that handles RSS feed aggregation, article processing, topic modeling, and provides API endpoints for the frontend.

## Local Development Setup

The backend is designed to run locally on your machine for development, with the PostgreSQL database running in Docker.

### Prerequisites

- Python 3.10+
- Docker (for the PostgreSQL database)
- uv package manager (for dependency management)

### Quick Start

Just run one of the following scripts depending on your operating system:

**Windows:**
```bash
run_local.bat
```

**Linux/macOS:**
```bash
chmod +x run_local.sh
./run_local.sh
```

These scripts will:
1. Create a virtual environment if one doesn't exist
2. Install all dependencies including the spaCy model
3. Check if Docker and PostgreSQL container are running
4. Start the FastAPI server with hot-reload enabled

## Environment Variables

Key environment variables (configured in app/core/config.py):

- `DATABASE_URL`: PostgreSQL connection string
- `SECRET_KEY`: Secret key for JWT authentication
- `ENABLE_TOPIC_MODELING`: Enable/disable ML topic processing
- `FEED_FETCH_INTERVAL_MINUTES`: How often to fetch feeds (default: 30 minutes)
- `ENABLE_SCHEDULED_TASKS`: Enable/disable background tasks

## Project Structure

- `app/`: Main application directory
  - `api/`: API endpoints (feeds, articles, users, admin, organizations, topics)
  - `core/`: Core configuration and settings
  - `database/`: Database models and connection
  - `services/`: Business logic services
    - `feed/`: Feed processing and scheduling
    - `topic_modeling/`: Article topic analysis
    - `trending_topics/`: Trending topics identification
  - `schemas/`: Pydantic data models
  - `cli/`: Command-line tools
- `scripts/`: Utility scripts including article analysis
- `static/`: Static files served by the application
- `main.py`: Entry point for the application

## Available API Endpoints

The API includes endpoints for:
- User authentication and management
- Feed management (add, remove, update)
- Article retrieval and filtering
- Topic browsing and searching
- Admin functionality
- Organization management

## API Documentation

The API documentation is available at:
- Swagger UI: http://localhost:8090/api/docs
- ReDoc: http://localhost:8090/api/redoc

## Health and Status Endpoints

- `GET /`: Basic health check
- `GET /health`: Detailed health check with service status
- `GET /scheduler-status`: Scheduler status information
- `POST /run-feed-fetch`: Manually trigger feed fetching

## Technologies Used

- FastAPI: Web framework
- SQLAlchemy: ORM for database access
- Spacy: NLP for topic modeling and content analysis
- Newspaper3k: Article extraction and parsing
- FeedParser: RSS feed parsing
- JWT: Authentication
