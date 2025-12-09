from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import time
from datetime import datetime
from loguru import logger
import sys

from app.config import get_settings
from app.api.routes import api_router
from app.core.supabase_client import SupabaseClient
from app.models.schemas import HealthCheck

settings = get_settings()


# ============================================================
# LOGGING CONFIGURATION
# ============================================================

def setup_logging():
    """Configure loguru logging."""
    logger.remove()
    
    log_format = (
        "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
        "<level>{message}</level>"
    )
    
    logger.add(
        sys.stdout,
        format=log_format,
        level="DEBUG" if settings.debug else "INFO",
        colorize=True
    )
    
    if not settings.debug:
        logger.add(
            "logs/app.log",
            rotation="10 MB",
            retention="7 days",
            compression="zip",
            format=log_format,
            level="INFO"
        )


setup_logging()


# ============================================================
# LIFESPAN MANAGEMENT
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager for startup and shutdown."""
    # Startup
    logger.info("=" * 50)
    logger.info("Starting Job Application Agent API")
    logger.info(f"Debug mode: {settings.debug}")
    logger.info("=" * 50)
    
    try:
        supabase = SupabaseClient(
            url=settings.supabase_url,
            key=settings.supabase_key
        )
        logger.info("Supabase client initialized")
        app.state.supabase = supabase
    except Exception as e:
        logger.error(f"Failed to initialize services: {e}")
        raise
    
    logger.info("API startup complete")
    
    yield
    
    # Shutdown
    logger.info("Shutting down API...")
    if hasattr(app.state, 'supabase'):
        await app.state.supabase.close()
    logger.info("API shutdown complete")


# ============================================================
# APPLICATION INSTANCE
# ============================================================

app = FastAPI(
    title="Job Application Agent API",
    description="""
## AI-Powered Job Application Agent

This API provides endpoints for:

### 📄 Resume Management
- Upload and parse resumes (PDF/DOCX)
- Extract structured data (contact, experience, skills, education)
- Generate optimized PDF resumes

### 🔍 Job Search
- Search jobs across multiple sources (RemoteOK, The Muse, Adzuna)
- Filter by role, location, salary, remote options
- Save and track interesting jobs

### 📊 ATS Scoring
- Calculate ATS compatibility scores
- Identify missing keywords and skills
- Get actionable recommendations

### ✨ Resume Optimization
- AI-powered resume tailoring for specific jobs
- Keyword optimization
- Bullet point and summary rewriting
- Cover letter generation

### 📋 Application Tracking
- Track application status
- View analytics and insights
- Monitor response rates

---

**Authentication:** Use Bearer token or X-User-ID header (debug mode)
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan
)


# ============================================================
# MIDDLEWARE
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:8080",
        "http://localhost:8081",
        "http://localhost:8082",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:8080",
        "http://127.0.0.1:8081",
        "http://127.0.0.1:8082",
        "*"  # Remove in production
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all incoming requests."""
    start_time = time.time()
    request_id = f"{int(time.time() * 1000)}"
    
    logger.info(
        f"[{request_id}] {request.method} {request.url.path} "
        f"- Client: {request.client.host if request.client else 'unknown'}"
    )
    
    try:
        response = await call_next(request)
        duration = time.time() - start_time
        
        logger.info(
            f"[{request_id}] {request.method} {request.url.path} "
            f"- Status: {response.status_code} - Duration: {duration:.3f}s"
        )
        
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time"] = str(duration)
        
        return response
    except Exception as e:
        logger.error(f"[{request_id}] Request failed: {e}")
        raise


@app.middleware("http")
async def handle_errors(request: Request, call_next):
    """Global error handling middleware."""
    try:
        return await call_next(request)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unhandled error: {e}")
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": "Internal server error",
                "detail": str(e) if settings.debug else None
            }
        )


# ============================================================
# ROUTES
# ============================================================

app.include_router(api_router, prefix="/api/v1")


# ============================================================
# ROOT ENDPOINTS
# ============================================================

@app.get("/", tags=["Root"])
async def root():
    """Root endpoint - API information."""
    return {
        "name": "Job Application Agent API",
        "version": "1.0.0",
        "description": "AI-powered job application automation",
        "docs": "/docs",
        "redoc": "/redoc",
        "health": "/health",
        "api": "/api/v1"
    }


@app.get("/health", response_model=HealthCheck, tags=["Root"])
async def health_check():
    """Health check endpoint."""
    services = {}
    
    # Check Supabase
    try:
        if hasattr(app.state, 'supabase'):
            await app.state.supabase.query("users", limit=1)
            services["database"] = "connected"
        else:
            services["database"] = "not initialized"
    except Exception as e:
        services["database"] = f"error: {str(e)[:50]}"
    
    # Check OpenAI
    services["llm"] = "configured" if settings.openai_api_key else "not configured"
    
    # Check job APIs
    job_apis = ["remoteok", "themuse"]
    if settings.adzuna_app_id and settings.adzuna_app_key:
        job_apis.append("adzuna")
    services["job_apis"] = ", ".join(job_apis)
    
    status = "healthy"
    if "error" in services.get("database", ""):
        status = "degraded"
    
    return HealthCheck(
        status=status,
        version="1.0.0",
        timestamp=datetime.utcnow(),
        services=services
    )


@app.get("/api/v1", tags=["Root"])
async def api_root():
    """API v1 root - list available endpoints."""
    return {
        "version": "v1",
        "endpoints": {
            "resume": {
                "base": "/api/v1/resume",
                "methods": ["POST /upload", "GET /{id}", "GET /", "DELETE /{id}", "POST /{id}/score", "GET /{id}/download"]
            },
            "jobs": {
                "base": "/api/v1/jobs",
                "methods": ["POST /search", "GET /", "GET /{id}", "GET /sources/available", "POST /refresh", "DELETE /cleanup/old"]
            },
            "optimize": {
                "base": "/api/v1/optimize",
                "methods": ["POST /", "POST /quick-score", "POST /compare", "POST /rewrite/bullet", "POST /rewrite/summary", "POST /suggest/skills", "POST /cover-letter", "GET /versions"]
            },
            "applications": {
                "base": "/api/v1/applications",
                "methods": ["POST /", "GET /", "GET /{id}", "PATCH /{id}", "GET /stats/summary", "GET /stats/detailed"]
            },
            "users": {
                "base": "/api/v1/users",
                "methods": ["POST /", "GET /me", "PATCH /me", "DELETE /me", "GET /me/preferences", "PUT /me/preferences", "GET /me/export"]
            }
        },
        "documentation": {
            "swagger": "/docs",
            "redoc": "/redoc",
            "openapi": "/openapi.json"
        }
    }


# ============================================================
# EXCEPTION HANDLERS
# ============================================================

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": exc.detail,
            "status_code": exc.status_code
        }
    )


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    """Handle validation errors."""
    return JSONResponse(
        status_code=400,
        content={
            "success": False,
            "error": "Validation error",
            "detail": str(exc)
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle all other exceptions."""
    logger.error(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": "Internal server error",
            "detail": str(exc) if settings.debug else "An unexpected error occurred"
        }
    )


# ============================================================
# RUN WITH UVICORN (for development)
# ============================================================

if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
        log_level="debug" if settings.debug else "info"
    )