# app/api/routes/job.py

import uuid
from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Depends, Query, BackgroundTasks
from loguru import logger

from app.models.schemas import (
    JobSearchParams,
    JobSearchResponse,
    JobListing,
    JobSource,
    SuccessResponse,
)
from app.services.job_fetcher import JobAggregator
from app.core.supabase_client import SupabaseClient
from app.api.dependencies import get_current_user_id, get_supabase
from app.config import get_settings # Added for get_available_sources

router = APIRouter()

# Initialize job aggregator
job_aggregator = JobAggregator()

# ============================================================
# ⚙️ BACKGROUND TASKS (Moved to the top for definition order)
# ============================================================

async def save_jobs_to_db(supabase: SupabaseClient, jobs: List[JobListing]):
    """
    Save jobs to database (runs as background task).
    Uses upsert to avoid duplicates based on source + external_id.
    """
    saved_count = 0
    error_count = 0

    for job in jobs:
        try:
            job_record = {
                "id": str(uuid.uuid4()),
                "external_id": job.external_id,
                "source": job.source,
                "title": job.title,
                "company": job.company,
                "location": job.location,
                "description": job.description[:10000] if job.description else "",
                "url": job.url,
                "salary_min": job.salary_min,
                "salary_max": job.salary_max,
                "tags": job.tags or [],
                "posted_at": job.posted_at.isoformat() if job.posted_at else None,
                "fetched_at": datetime.utcnow().isoformat(),
                "raw_data": job.raw_data or {}
            }

            # Upsert to handle duplicates (requires 'source,external_id' unique constraint in DB)
            await supabase.upsert(
                table="jobs",
                data=job_record,
                on_conflict="source,external_id"
            )
            saved_count += 1

        except Exception as e:
            logger.error(f"Failed to save job {job.external_id}: {e}")
            error_count += 1

    logger.info(f"Background save completed: {saved_count} saved, {error_count} errors")


async def refresh_jobs_background(
    aggregator: JobAggregator,
    supabase: SupabaseClient,
    params: JobSearchParams
):
    """
    Refresh jobs from all sources (runs as background task).
    """
    try:
        logger.info(f"Background job refresh started: {params.role_titles}")

        # Fetch jobs
        jobs = await aggregator.search_all(params)

        # Save to database
        await save_jobs_to_db(supabase, jobs)

        logger.info(f"Background job refresh completed: {len(jobs)} jobs processed")

    except Exception as e:
        logger.error(f"Background job refresh failed: {e}")


## 🔍 Job Search Endpoint
@router.post(
    "/search",
    response_model=JobSearchResponse,
    summary="Search for jobs across multiple sources",
)
async def search_jobs(
    params: JobSearchParams,
    background_tasks: BackgroundTasks,
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase),
    save_results: bool = Query(default=True, description="Save jobs to database"),
):
    """
    Search for jobs across multiple job boards.

    **Supported Sources:**
    - RemoteOK (remote tech jobs)
    - The Muse (quality company listings)
    - Adzuna (job aggregator, requires API key)

    Results are deduplicated and sorted by posting date.
    """
    try:
        # Convert source enums to strings
        sources = [s.value for s in params.sources] if params.sources else None

        # Search all sources
        logger.info(
            f"Searching jobs: roles={params.role_titles}, "
            f"keywords={params.keywords}, sources={sources}"
        )
        jobs = await job_aggregator.search_all(params, sources)

        # Optionally save to database in background (calls save_jobs_to_db)
        if save_results and jobs:
            background_tasks.add_task(
                save_jobs_to_db,
                supabase,
                jobs,
            )

        # Determine which sources were searched (for response clarity)
        sources_searched = sources or ["remoteok", "themuse", "adzuna"]

        return JobSearchResponse(
            jobs=jobs,
            total_count=len(jobs),
            sources_searched=sources_searched,
            search_params=params,
        )

    except Exception as e:
        logger.error(f"Job search error: {e}")
        raise HTTPException(status_code=500, detail=f"Job search failed: {str(e)}")

## 💾 Saved Jobs and CRUD Endpoints

@router.get(
    "",
    summary="Get saved jobs from database"
)
async def get_saved_jobs(
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase),
    source: Optional[str] = Query(default=None, description="Filter by source"),
    search: Optional[str] = Query(default=None, description="Search in title/company"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    days: int = Query(default=7, ge=1, le=30, description="Jobs from last N days")
):
    """
    Get jobs from the database with optional filtering.

    **Filters:**
    - source: Filter by job source (remoteok, themuse, adzuna)
    - search: Text search in job title and company name
    - days: Only return jobs posted within last N days

    **Pagination:**
    - limit: Number of results per page (1-100)
    - offset: Number of results to skip
    """
    try:
        # Build filters
        filters = {}
        if source:
            filters["source"] = source

        # Get jobs from database
        jobs = await supabase.query(
            table="jobs",
            filters=filters,
            order_by="posted_at",
            ascending=False,
            limit=limit,
            offset=offset
        )

        # Apply text search if provided
        if search:
            search_lower = search.lower()
            jobs = [
                j for j in jobs
                if search_lower in j.get("title", "").lower()
                or search_lower in j.get("company", "").lower()
                or any(search_lower in tag.lower() for tag in j.get("tags", []))
            ]

        # Filter by date
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        filtered_jobs = []

        for job in jobs:
            posted_at = job.get("posted_at")
            if posted_at:
                try:
                    # Handle different date formats
                    if isinstance(posted_at, str):
                        posted_dt = datetime.fromisoformat(posted_at.replace("Z", "+00:00"))
                    else:
                        posted_dt = posted_at

                    if posted_dt.replace(tzinfo=None) > cutoff_date:
                        filtered_jobs.append(job)
                except (ValueError, TypeError):
                    # Include jobs with unparseable dates
                    filtered_jobs.append(job)
            else:
                # Include jobs without dates
                filtered_jobs.append(job)

        return {
            "jobs": filtered_jobs,
            "count": len(filtered_jobs),
            "filters": {
                "source": source,
                "search": search,
                "days": days,
                "limit": limit,
                "offset": offset
            }
        }

    except Exception as e:
        logger.error(f"Get saved jobs error: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve jobs")


@router.get(
    "/{job_id}",
    response_model=JobListing,
    summary="Get a specific job by ID"
)
async def get_job(
    job_id: str,
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Retrieve a specific job by its database ID.

    Returns full job details including description and metadata.
    """
    job = await supabase.get_by_id("jobs", job_id)

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    return JobListing(**job)


@router.get(
    "/external/{source}/{external_id}",
    response_model=JobListing,
    summary="Get job by external source ID"
)
async def get_job_by_external_id(
    source: str,
    external_id: str,
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Retrieve a job by its source and external ID.

    Useful when you have the original job ID from RemoteOK, The Muse, etc.
    """
    jobs = await supabase.query(
        table="jobs",
        filters={
            "source": source,
            "external_id": external_id
        },
        limit=1
    )

    if not jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    return JobListing(**jobs[0])


@router.post(
    "/save",
    summary="Manually save a job to database"
)
async def save_job_manually(
    job: JobListing,
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Manually save a job to the database.

    Useful for:
    - Adding jobs from unsupported sources
    - Saving jobs found via manual URL input
    """
    try:
        job_record = {
            "id": str(uuid.uuid4()),
            "external_id": job.external_id or str(uuid.uuid4()),
            "source": job.source or "manual",
            "title": job.title,
            "company": job.company,
            "location": job.location,
            "description": job.description[:10000] if job.description else "",
            "url": job.url,
            "salary_min": job.salary_min,
            "salary_max": job.salary_max,
            "tags": job.tags or [],
            "posted_at": job.posted_at.isoformat() if job.posted_at else datetime.utcnow().isoformat(),
            "fetched_at": datetime.utcnow().isoformat(),
            "raw_data": job.raw_data or {}
        }

        await supabase.insert("jobs", job_record)

        return {
            "success": True,
            "job_id": job_record["id"],
            "message": "Job saved successfully"
        }

    except Exception as e:
        logger.error(f"Failed to save job: {e}")
        raise HTTPException(status_code=500, detail="Failed to save job")


@router.delete(
    "/{job_id}",
    response_model=SuccessResponse,
    summary="Delete a job from database"
)
async def delete_job(
    job_id: str,
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Delete a specific job from the database.
    """
    job = await supabase.get_by_id("jobs", job_id)

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    await supabase.delete("jobs", job_id)

    return SuccessResponse(message="Job deleted successfully")

## ⚙️ Management Endpoints
@router.post(
    "/refresh",
    response_model=SuccessResponse,
    summary="Trigger background job refresh"
)
async def refresh_jobs(
    background_tasks: BackgroundTasks,
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase),
    role_titles: List[str] = Query(
        default=["Software Engineer", "ML Engineer"],
        description="Job titles to search for"
    ),
    locations: List[str] = Query(
        default=["Remote"],
        description="Locations to search"
    )
):
    """
    Trigger a background job to fetch and save new jobs from all sources.

    This is useful for:
    - Refreshing the job database periodically
    - Fetching jobs for specific role preferences

    The task runs in the background and returns immediately.
    """
    # Create search params
    params = JobSearchParams(
        role_titles=role_titles,
        locations=locations,
        limit=50
    )

    # Run in background (calls refresh_jobs_background)
    background_tasks.add_task(
        refresh_jobs_background,
        job_aggregator,
        supabase,
        params
    )

    return SuccessResponse(
        message=f"Job refresh started for: {', '.join(role_titles)} in {', '.join(locations)}"
    )


@router.delete(
    "/cleanup/old",
    response_model=SuccessResponse,
    summary="Delete old jobs from database"
)
async def cleanup_old_jobs(
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase),
    days: int = Query(default=30, ge=7, le=90, description="Delete jobs older than N days")
):
    """
    Clean up old jobs from the database.

    This helps keep the database size manageable and removes outdated listings.
    """
    cutoff_date = datetime.utcnow() - timedelta(days=days)

    try:
        deleted_count = await supabase.delete_where(
            table="jobs",
            condition={"posted_at": {"lt": cutoff_date.isoformat()}}
        )

        return SuccessResponse(
            message=f"Deleted {deleted_count} jobs older than {days} days"
        )

    except Exception as e:
        logger.error(f"Cleanup error: {e}")
        raise HTTPException(status_code=500, detail="Failed to cleanup old jobs")


@router.get(
    "/sources/available",
    summary="Get available job sources and their status"
)
async def get_available_sources():
    """
    Get list of available job sources with configuration status.

    Each source includes:
    - Availability status
    - Rate limits
    - Attribution requirements
    """
    settings = get_settings()

    sources = [
        {
            "id": "remoteok",
            "name": "RemoteOK",
            "available": True,
            "configured": True,
            "description": "Remote tech jobs - JSON feed of all active listings",
            "rate_limit": "No strict limit (please cache and be gentle)",
            "requires_attribution": False,
            "best_for": "Remote tech/startup positions",
            "documentation": "https://remoteok.com/api"
        },
        {
            "id": "themuse",
            "name": "The Muse",
            "available": True,
            "configured": True,
            "description": "Quality job listings with detailed company profiles",
            "rate_limit": "500 requests/hour (no key) or 3,600 requests/hour (with key)",
            "requires_attribution": True,
            "attribution_text": "Jobs provided by The Muse",
            "best_for": "Quality company data and established companies",
            "documentation": "https://www.themuse.com/developers/api/v2"
        },
        {
            "id": "adzuna",
            "name": "Adzuna",
            "available": bool(settings.adzuna_app_id and settings.adzuna_app_key),
            "configured": bool(settings.adzuna_app_id and settings.adzuna_app_key),
            "description": "Large job aggregator scraping many boards",
            "rate_limit": "250 requests/day (free tier)",
            "requires_attribution": True,
            "attribution_text": "Jobs by Adzuna",
            "best_for": "High volume, general job searches",
            "documentation": "https://developer.adzuna.com/",
            "setup_required": not bool(settings.adzuna_app_id) and "Set ADZUNA_APP_ID and ADZUNA_APP_KEY in .env"
        }
    ]

    # Count available sources
    available_count = sum(1 for s in sources if s["available"])

    return {
        "sources": sources,
        "total": len(sources),
        "available": available_count,
        "note": "Adzuna requires free API registration at developer.adzuna.com"
    }


@router.get(
    "/stats/summary",
    summary="Get job database statistics"
)
async def get_job_stats(
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Get summary statistics about jobs in the database.
    """
    try:
        # Get counts by source
        all_jobs = await supabase.query(table="jobs", limit=10000)

        stats = {
            "total_jobs": len(all_jobs),
            "by_source": {},
            "by_location": {},
            "recent_7_days": 0,
            "with_salary": 0
        }

        cutoff_7_days = datetime.utcnow() - timedelta(days=7)

        for job in all_jobs:
            # Count by source
            source = job.get("source", "unknown")
            stats["by_source"][source] = stats["by_source"].get(source, 0) + 1

            # Count by location (top locations)
            location = job.get("location", "Unknown")
            if location:
                # Simplify location
                location_simple = location.split(",")[0].strip()
                stats["by_location"][location_simple] = stats["by_location"].get(location_simple, 0) + 1

            # Count recent jobs
            posted_at = job.get("posted_at")
            if posted_at:
                try:
                    if isinstance(posted_at, str):
                        posted_dt = datetime.fromisoformat(posted_at.replace("Z", "+00:00"))
                    else:
                        posted_dt = posted_at

                    if posted_dt.replace(tzinfo=None) > cutoff_7_days:
                        stats["recent_7_days"] += 1
                except (ValueError, TypeError):
                    pass

            # Count jobs with salary
            if job.get("salary_min") or job.get("salary_max"):
                stats["with_salary"] += 1

        # Sort locations by count and take top 10
        stats["by_location"] = dict(
            sorted(stats["by_location"].items(), key=lambda x: x[1], reverse=True)[:10]
        )

        return stats

    except Exception as e:
        logger.error(f"Stats error: {e}")
        raise HTTPException(status_code=500, detail="Failed to get job stats")