from fastapi import APIRouter, HTTPException, Depends, Query
from typing import Optional, List
from datetime import datetime
import uuid
from loguru import logger

from app.models.schemas import (
    Application,
    ApplicationCreate,
    ApplicationUpdate,
    ApplicationStatus,
    ApplicationStats,
    SuccessResponse,
    JobListing,
    ResumeVersion
)
from app.core.supabase_client import SupabaseClient
from app.api.dependencies import get_current_user_id, get_supabase

router = APIRouter()

# ============================================================
# CRUD ENDPOINTS
# ============================================================

@router.post(
    "",
    response_model=Application,
    summary="Create a new application record"
)
async def create_application(
    request: ApplicationCreate,
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Creates a new application entry linking a job and an optimized resume version.
    """
    # 1. Validate Job Existence
    job = await supabase.get_by_id("jobs", request.job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    # 2. Validate Resume Version Existence (if provided)
    if request.resume_version_id:
        version = await supabase.get_by_id("resume_versions", request.resume_version_id)
        if not version:
            raise HTTPException(status_code=404, detail="Resume version not found")

        # Optional: Check if the resume version belongs to the user (security check)
        resume = await supabase.get_by_id("resumes", version.get("resume_id"))
        if not resume or resume.get("user_id") != user_id:
            raise HTTPException(status_code=403, detail="Resume version access denied")

    # 3. Create Record
    application_id = str(uuid.uuid4())
    record = {
        "id": application_id,
        "user_id": user_id,
        "job_id": request.job_id,
        "resume_version_id": request.resume_version_id,
        "notes": request.notes,
        "status": ApplicationStatus.READY.value,
        "created_at": datetime.utcnow().isoformat(),
        "updated_at": datetime.utcnow().isoformat(),
    }

    await supabase.insert("applications", record)

    logger.info(f"Application created: {application_id} for user {user_id}")
    
    # Return enriched model
    return Application(
        **record,
        job=JobListing(**job),
        resume_version_id=request.resume_version_id
    )


@router.get(
    "",
    response_model=List[Application],
    summary="List all applications for user"
)
async def list_applications(
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase),
    status: Optional[ApplicationStatus] = Query(None, description="Filter by status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0)
):
    """
    Retrieves a list of job applications tracked by the user.
    """
    filters = {"user_id": user_id}
    if status:
        filters["status"] = status.value

    # 1. Get Application Records
    applications = await supabase.query(
        table="applications",
        filters=filters,
        order_by="updated_at",
        ascending=False,
        limit=limit,
        offset=offset
    )
    
    if not applications:
        return []

    # 2. Collect IDs for enrichment
    job_ids = [app.get("job_id") for app in applications if app.get("job_id")]
    
    # 3. Fetch related Job and Resume Version data concurrently
    job_tasks = [supabase.get_by_id("jobs", jid) for jid in job_ids]
    job_results = await asyncio.gather(*job_tasks)

    # 4. Map and enrich applications
    job_map = {job.get("id"): job for job in job_results if job}

    enriched_applications = []
    for app in applications:
        job_data = job_map.get(app.get("job_id"))
        
        enriched_applications.append(Application(
            **app,
            job=JobListing(**job_data) if job_data else None,
            status=ApplicationStatus(app.get("status", ApplicationStatus.READY.value))
        ))
        
    return enriched_applications


@router.get(
    "/{app_id}",
    response_model=Application,
    summary="Get a specific application record"
)
async def get_application(
    app_id: str,
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Retrieve details for a single application.
    """
    app = await supabase.get_by_id("applications", app_id)

    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    
    if app.get("user_id") != user_id:
        raise HTTPException(status_code=403, detail="Access denied")

    # Enrich with Job data
    job = await supabase.get_by_id("jobs", app.get("job_id"))
    
    return Application(
        **app,
        job=JobListing(**job) if job else None,
        status=ApplicationStatus(app.get("status", ApplicationStatus.READY.value))
    )


@router.put(
    "/{app_id}",
    response_model=Application,
    summary="Update application status or notes"
)
async def update_application(
    app_id: str,
    update_data: ApplicationUpdate,
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Updates the status (e.g., 'applied', 'interview') and notes for an application.
    """
    app = await supabase.get_by_id("applications", app_id)

    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    
    if app.get("user_id") != user_id:
        raise HTTPException(status_code=403, detail="Access denied")

    # Prepare update data
    update_record = update_data.model_dump(exclude_none=True, by_alias=True)
    update_record["updated_at"] = datetime.utcnow().isoformat()
    
    # Ensure applied_at is set if status changes to APPLIED
    if update_record.get("status") == ApplicationStatus.APPLIED.value and not update_record.get("applied_at"):
        update_record["applied_at"] = datetime.utcnow().isoformat()
        
    updated_app = await supabase.update("applications", app_id, update_record)
    
    # Enrich with Job data
    job = await supabase.get_by_id("jobs", updated_app.get("job_id"))

    return Application(
        **updated_app,
        job=JobListing(**job) if job else None,
        status=ApplicationStatus(updated_app.get("status"))
    )


@router.delete(
    "/{app_id}",
    response_model=SuccessResponse,
    summary="Delete an application record"
)
async def delete_application(
    app_id: str,
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Deletes the application record. Does NOT delete the associated job or resume version.
    """
    app = await supabase.get_by_id("applications", app_id)

    if not app:
        raise HTTPException(status_code=404, detail="Application not found")
    
    if app.get("user_id") != user_id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    await supabase.delete("applications", app_id)

    return SuccessResponse(message=f"Application {app_id} deleted successfully.")


# ============================================================
# STATS ENDPOINTS
# ============================================================

@router.get(
    "/stats/summary",
    response_model=ApplicationStats,
    summary="Get application summary statistics"
)
async def get_application_stats(
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Returns total count and count by status for the user's applications.
    """
    # NOTE: In a production Supabase setup, this would be a single aggregated query/RPC call for efficiency.
    # For general implementation, we fetch all and count locally.
    
    apps = await supabase.query(
        table="applications",
        filters={"user_id": user_id},
        limit=1000 # Assume limit for stats calculation
    )
    
    stats = {
        "total": len(apps),
        "ready": 0,
        "applied": 0,
        "interview": 0,
        "rejected": 0,
        "offer": 0,
        "withdrawn": 0
    }
    
    for app in apps:
        status = app.get("status", ApplicationStatus.READY.value)
        if status in stats:
             stats[status] += 1
        
    return ApplicationStats(**stats)