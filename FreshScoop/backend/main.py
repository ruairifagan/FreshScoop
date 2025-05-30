import uvicorn
import sys
from pathlib import Path

def main():
    """
    Main entry point for the application. Starts the FastAPI server.
    """
    # Make sure the app module is in the path
    project_root = Path(__file__).parent
    sys.path.insert(0, str(project_root))
    
    # Fixed configuration for local development
    host = "0.0.0.0"
    port = 8090
    
    # Start the FastAPI server
    print(f"Starting FreshScoop API server...")
    print(f"Server will be available at http://localhost:{port}")
    
    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        reload=True,
        log_level="info"
    )


if __name__ == "__main__":
    main() 