# FreshScoop - News Article Aggregator and Analyzer

FreshScoop is a comprehensive news aggregation platform that collects articles from various RSS feeds, processes them using natural language processing techniques, and presents them to users in a clean, organized interface.

## Project Requirements

This project has several key dependencies that are strictly required:

### Database Requirements
- PostgreSQL database
- pg_trgm extension enabled (for keyword-based article linking)
- Database user with permissions to create extensions or pg_trgm pre-installed

### Python Requirements
- Python 3.10+
- spaCy with en_core_web_sm model installed
- All packages listed in backend/requirements.txt

### Runtime Environment
- Docker and Docker Compose (recommended deployment method)
- Alternatively: Local Python environment with all dependencies installed

## Features

- RSS feed aggregation from multiple sources
- Automatic article categorization
- Article keyword extraction and linking
- User authentication and personalization
- Mobile-responsive interface
- Admin dashboard for managing feeds and organizations

## Architecture

FreshScoop follows a microservices architecture:

- **Frontend**: Next.js application with React components
- **Backend**: FastAPI service with SQLAlchemy ORM
- **Database**: PostgreSQL database for persistent storage
- **Background Workers**: Python-based services for feed processing

## Tech Stack

### Backend
- **FastAPI**: Modern, high-performance web framework
- **SQLAlchemy**: SQL toolkit and ORM
- **PostgreSQL**: Relational database
- **Redis**: Caching and real-time features
- **Transformers4Rec**: ML recommendation engine
- **PyTorch**: Machine learning framework
- **uv**: Fast Python package manager

### Frontend
- **Next.js**: React framework for SSR and static sites
- **Tailwind CSS**: Utility-first CSS framework
- **TypeScript**: Type-safe JavaScript
- **Axios**: HTTP client

### Infrastructure
- **Docker**: Containerization
- **Docker Compose**: Multi-container application orchestration

## Getting Started

### Prerequisites

- Docker and Docker Compose (for containerized setup)
- Python 3.11
- Node.js and npm
- PostgreSQL database
- Git

### Development Setup

This project uses a hybrid development approach:
- Backend runs locally for easier debugging and development
- Frontend and supporting services (PostgreSQL) run in Docker Compose

1. Clone the repository:
   ```bash
   git clone <repository-url>
   cd FreshScoop
   ```

2. Start PostgreSQL and Frontend using Docker Compose:
   ```bash
   docker-compose up -d
   ```

3. Set up the backend locally:
   ```bash
   cd backend
   
   # Create a virtual environment
   python -m venv venv
   
   # Activate virtual environment
   # On Windows
   venv\Scripts\activate
   
   # On Linux/macOS
   source venv/bin/activate
   
   # Install dependencies
   pip install -r requirements.txt
   
   # Install spaCy model
   python -m spacy download en_core_web_sm
   ```

4. Run the backend locally:
   ```bash
   # On Windows
   run_local.bat
   
   # On Linux/macOS
   chmod +x run_local.sh
   ./run_local.sh
   ```

5. Access the application:
   - Frontend: http://localhost:3000
   - Backend API: http://localhost:8090
   - API docs: http://localhost:8090/api/docs

### Legacy Docker Setup

If you prefer to run the entire stack in Docker, follow these steps:

1. Create a `.env` file in the `docker` directory:
   ```
   # API
   SECRET_KEY=your-secret-key
   
   # Database
   POSTGRES_USER=postgres
   POSTGRES_PASSWORD=postgres
   POSTGRES_DB=newsaggregator
   POSTGRES_PORT=5432
   
   # Redis
   REDIS_HOST=redis
   REDIS_PORT=6379
   ```

2. Start the application with Docker Compose:
   ```bash
   cd docker
   docker-compose up -d
   ```

3. Access the application:
   - Frontend: http://localhost:3000
   - API: http://localhost:8000
   - API docs: http://localhost:8000/docs

## Development

### Backend Development

The backend is in the `backend` directory with the following structure:

- `app/`: Main application directory
  - `api/`: API endpoints
  - `core/`: Core configuration
  - `database/`: Database models and config
  - `ml/`: ML models and training
  - `schemas/`: Pydantic schemas
  - `services/`: Service layer

To run the backend locally (preferred for development):

```bash
cd backend

# On Windows
run_local.bat

# On Linux/macOS
chmod +x run_local.sh
./run_local.sh
```

### Frontend Development

The frontend is in the `frontend` directory.

To run the frontend separately:

```bash
cd frontend
npm install
npm run dev
```

## Project Structure

```
NewsAggregator/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── database/
│   │   ├── ml/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── components/
│   ├── pages/
│   ├── public/
│   ├── styles/
│   └── types/
├── docker/
│   ├── backend.Dockerfile
│   ├── frontend.Dockerfile
│   └── docker-compose.yml
└── README.md
```

## License

[MIT License](LICENSE) 