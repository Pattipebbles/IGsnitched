"""
IGsnitched.com - FastAPI Backend
Instagram Activity Tracking SaaS Platform
"""

from fastapi import FastAPI, HTTPException, Depends, status, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import text
import os
import logging
from contextlib import asynccontextmanager

# Import our modules
from app.database import engine, Base, get_db
from app.routers import auth, tracking, payments, reports
from app.config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    logger.info("Starting IGsnitched API...")
    
    # Create database tables now that connection is working
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables created/verified successfully")
    
    yield
    
    logger.info("Shutting down IGsnitched API...")

# Create FastAPI app
app = FastAPI(
    title="IGsnitched API",
    description="Instagram Activity Tracking SaaS Platform",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://igsnitched.com", "https://www.igsnitched.com", "*"],  # Production domains
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router, prefix="/api/auth", tags=["authentication"])
app.include_router(tracking.router, prefix="/api/tracking", tags=["tracking"])
app.include_router(payments.router, prefix="/api/payments", tags=["payments"])
app.include_router(reports.router, prefix="/api/reports", tags=["reports"])

# Health check endpoints
@app.get("/api")
async def root():
    return {"message": "IGsnitched API is running", "status": "healthy"}

@app.get("/", response_class=HTMLResponse)
async def home():
    """Serve the main frontend page"""
    with open("templates/index.html", "r") as file:
        html_content = file.read()
    return HTMLResponse(content=html_content)

@app.get("/legal", response_class=HTMLResponse)
async def legal():
    """Serve the legal/terms page"""
    with open("templates/legal.html", "r") as file:
        html_content = file.read()
    return HTMLResponse(content=html_content)

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "IGsnitched API"}

@app.get("/api/dbcheck")
async def database_check(db = Depends(get_db)):
    """Check database connectivity"""
    try:
        # Simple query to test connection
        result = db.execute(text("SELECT 1")).scalar()
        return {
            "status": "success",
            "message": "Database connection successful",
            "result": result
        }
    except Exception as e:
        logger.error(f"Database check failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database connection failed: {str(e)}"
        )

# Static files for frontend
if os.path.exists("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")

# Serve frontend at root (if frontend files exist)
if os.path.exists("frontend"):
    app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=5000,
        reload=True,
        log_level="info"
    )