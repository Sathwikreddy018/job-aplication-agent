from fastapi import APIRouter

from app.api.routes import resume, jobs, optimize, applications, users

# Main API router
api_router = APIRouter()

# Include all route modules
api_router.include_router(
    resume.router,
    prefix="/resume",
    tags=["Resume"]
)

api_router.include_router(
    jobs.router,
    prefix="/jobs",
    tags=["Jobs"]
)

api_router.include_router(
    optimize.router,
    prefix="/optimize",
    tags=["Optimization"]
)

api_router.include_router(
    applications.router,
    prefix="/applications",
    tags=["Applications"]
)

api_router.include_router(
    users.router,
    prefix="/users",
    tags=["Users"]
)