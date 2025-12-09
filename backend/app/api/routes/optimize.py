from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import StreamingResponse
from typing import Optional, List
from datetime import datetime
from io import BytesIO
import uuid
from loguru import logger

from app.models.schemas import (
    ParsedResume,
    JobListing,
    ATSScore,
    OptimizedResume,
    OptimizeRequest,
    OptimizeResponse,
    SuccessResponse,
    Skill
)
from app.services.ats_scorer import ATSScorer
from app.services.resume_optimizer import ResumeOptimizer, ResumeRewriter
from app.services.pdf_generator import PDFGenerator
from app.core.supabase_client import SupabaseClient
from app.api.dependencies import get_current_user_id, get_supabase

router = APIRouter()


# ============================================================
# SERVICE INITIALIZATION (Lazy Loading)
# ============================================================

_ats_scorer: Optional[ATSScorer] = None
_resume_optimizer: Optional[ResumeOptimizer] = None
_resume_rewriter: Optional[ResumeRewriter] = None
_pdf_generator: Optional[PDFGenerator] = None


def get_ats_scorer() -> ATSScorer:
    global _ats_scorer
    if _ats_scorer is None:
        _ats_scorer = ATSScorer()
    return _ats_scorer


def get_resume_optimizer() -> ResumeOptimizer:
    global _resume_optimizer
    if _resume_optimizer is None:
        _resume_optimizer = ResumeOptimizer()
    return _resume_optimizer


def get_resume_rewriter() -> ResumeRewriter:
    global _resume_rewriter
    if _resume_rewriter is None:
        _resume_rewriter = ResumeRewriter()
    return _resume_rewriter


def get_pdf_generator() -> PDFGenerator:
    global _pdf_generator
    if _pdf_generator is None:
        _pdf_generator = PDFGenerator()
    return _pdf_generator


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def _create_optimized_parsed_resume(
    original: ParsedResume,
    optimized: OptimizedResume
) -> ParsedResume:
    """Create a ParsedResume from optimized content for re-scoring."""
    optimized_skills = [
        Skill(name=skill, category="Optimized", proficiency=None)
        for skill in optimized.skills
    ]
    
    raw_text_parts = [optimized.summary or ""]
    for exp in optimized.experiences:
        raw_text_parts.append(f"{exp.get('title', '')} {exp.get('company', '')}")
        raw_text_parts.extend(exp.get('bullets', []))
    raw_text_parts.extend(optimized.skills)
    
    return ParsedResume(
        raw_text="\n".join(raw_text_parts),
        contact_info=original.contact_info,
        summary=optimized.summary,
        experiences=original.experiences,
        education=original.education,
        skills=optimized_skills,
        sections=original.sections
    )


def _categorize_fit(score: float) -> str:
    """Categorize job fit based on ATS score."""
    if score >= 80:
        return "Excellent Fit"
    elif score >= 70:
        return "Good Fit"
    elif score >= 60:
        return "Moderate Fit"
    elif score >= 50:
        return "Needs Improvement"
    return "Poor Fit"


def _starts_with_action_verb(text: str) -> bool:
    """Check if text starts with an action verb."""
    action_verbs = {
        "achieved", "built", "created", "delivered", "developed", "designed",
        "established", "executed", "generated", "implemented", "improved",
        "increased", "launched", "led", "managed", "optimized", "orchestrated",
        "pioneered", "reduced", "resolved", "spearheaded", "streamlined",
        "transformed", "drove", "enabled", "accelerated", "architected"
    }
    first_word = text.strip().split()[0].lower() if text.strip() else ""
    return first_word in action_verbs


def _contains_metrics(text: str) -> bool:
    """Check if text contains quantifiable metrics."""
    import re
    patterns = [r'\d+%', r'\$[\d,]+', r'\d+x', r'\d+\+', r'\b\d{2,}\b']
    return any(re.search(p, text) for p in patterns)


# ============================================================
# MAIN OPTIMIZATION ENDPOINT
# ============================================================

@router.post(
    "",
    response_model=OptimizeResponse,
    summary="Optimize resume for a specific job"
)
async def optimize_resume(
    request: OptimizeRequest,
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Optimize a resume for a specific job posting.
    
    **Process:**
    1. Calculate original ATS score
    2. AI-optimize resume content
    3. Generate optimized PDF
    4. Calculate new ATS score
    5. Save version to database
    
    **Parameters:**
    - resume_id: ID of uploaded resume
    - job_id: ID of target job
    - target_score: Target ATS score (default: 75)
    - generate_cover_letter: Also generate cover letter
    """
    ats_scorer = get_ats_scorer()
    resume_optimizer = get_resume_optimizer()
    pdf_generator = get_pdf_generator()
    
    try:
        # Step 1: Get Resume
        logger.info(f"Fetching resume: {request.resume_id}")
        resume_record = await supabase.get_by_id("resumes", request.resume_id)
        
        if not resume_record:
            raise HTTPException(status_code=404, detail="Resume not found")
        if resume_record.get("user_id") != user_id:
            raise HTTPException(status_code=403, detail="Access denied")
        
        parsed_resume = ParsedResume(**resume_record.get("parsed_data", {}))
        
        # Step 2: Get Job
        logger.info(f"Fetching job: {request.job_id}")
        job_record = await supabase.get_by_id("jobs", request.job_id)
        
        if not job_record:
            raise HTTPException(status_code=404, detail="Job not found")
        
        job = JobListing(**job_record)
        
        # Step 3: Calculate Original Score
        logger.info("Calculating original ATS score")
        # FIX APPLIED: Removed 'await' from synchronous call
        original_score = ats_scorer.score(parsed_resume, job)
        logger.info(f"Original score: {original_score.total_score:.1f}")
        
        # Step 4: Optimize Resume
        logger.info(f"Optimizing for: {job.title} at {job.company}")
        optimized_content = await resume_optimizer.optimize(
            resume=parsed_resume,
            job=job,
            ats_score=original_score,
            target_score=request.target_score
        )
        
        # Step 5: Generate Cover Letter (Optional)
        cover_letter = None
        if request.generate_cover_letter:
            logger.info("Generating cover letter")
            cover_letter = await resume_optimizer.generate_cover_letter(
                resume=parsed_resume,
                job=job,
                tone="professional"
            )
        
        # Step 6: Calculate Optimized Score
        logger.info("Calculating optimized ATS score")
        optimized_parsed = _create_optimized_parsed_resume(parsed_resume, optimized_content)
        # FIX APPLIED: Removed 'await' from synchronous call
        optimized_score = ats_scorer.score(optimized_parsed, job)
        logger.info(f"Optimized score: {optimized_score.total_score:.1f}")
        
        # Step 7: Generate PDF
        logger.info("Generating optimized PDF")
        pdf_bytes = pdf_generator.generate(
            resume=parsed_resume,
            optimized=optimized_content,
            template="professional"
        )
        
        # Step 8: Save to Storage
        version_id = str(uuid.uuid4())
        pdf_path = f"optimized/{user_id}/{version_id}/resume.pdf"
        
        pdf_url = await supabase.upload_file(
            bucket="resumes",
            path=pdf_path,
            content=pdf_bytes,
            content_type="application/pdf"
        )
        
        # Step 9: Save Version Record
        version_record = {
            "id": version_id,
            "resume_id": request.resume_id,
            "job_id": request.job_id,
            "optimized_data": optimized_content.model_dump(),
            "file_url": pdf_url,
            "ats_score": optimized_score.total_score,
            "original_score": original_score.total_score,
            "optimization_notes": optimized_content.optimization_notes,
            "cover_letter": cover_letter,
            "created_at": datetime.utcnow().isoformat()
        }
        
        await supabase.insert("resume_versions", version_record)
        
        # Step 10: Return Response
        improvement = optimized_score.total_score - original_score.total_score
        logger.info(f"Optimization complete: +{improvement:.1f} points")
        
        return OptimizeResponse(
            resume_id=request.resume_id,
            job_id=request.job_id,
            original_score=original_score.total_score,
            optimized_score=optimized_score.total_score,
            optimized_content=optimized_content,
            cover_letter=cover_letter,
            pdf_url=pdf_url,
            version_id=version_id
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Optimization error: {e}")
        raise HTTPException(status_code=500, detail=f"Optimization failed: {str(e)}")


# ============================================================
# SCORING ENDPOINTS
# ============================================================

@router.post(
    "/quick-score",
    response_model=ATSScore,
    summary="Quick ATS score without optimization"
)
async def quick_score(
    resume_id: str,
    job_id: Optional[str] = None,
    job_description: Optional[str] = None,
    job_title: str = "Target Position",
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Get ATS score without full optimization.
    
    Provide either:
    - job_id: ID of job from database
    - job_description: Direct job description text
    """
    ats_scorer = get_ats_scorer()
    
    resume_record = await supabase.get_by_id("resumes", resume_id)
    if not resume_record:
        raise HTTPException(status_code=404, detail="Resume not found")
    if resume_record.get("user_id") != user_id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    parsed_resume = ParsedResume(**resume_record.get("parsed_data", {}))
    
    if job_id:
        job_record = await supabase.get_by_id("jobs", job_id)
        if not job_record:
            raise HTTPException(status_code=404, detail="Job not found")
        job = JobListing(**job_record)
    elif job_description:
        job = JobListing(
            external_id="manual",
            source="manual",
            title=job_title,
            company="Target Company",
            description=job_description,
            url=""
        )
    else:
        raise HTTPException(
            status_code=400,
            detail="Provide either job_id or job_description"
        )
    
    # FIX APPLIED: Removed 'await' from synchronous call
    return ats_scorer.score(parsed_resume, job)


@router.post(
    "/compare",
    summary="Compare resume against multiple jobs"
)
async def compare_resume_to_jobs(
    resume_id: str,
    job_ids: List[str],
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Compare resume against multiple jobs and rank by fit.
    Maximum 20 jobs per comparison.
    """
    ats_scorer = get_ats_scorer()
    
    if len(job_ids) > 20:
        raise HTTPException(status_code=400, detail="Maximum 20 jobs per comparison")
    
    resume_record = await supabase.get_by_id("resumes", resume_id)
    if not resume_record:
        raise HTTPException(status_code=404, detail="Resume not found")
    if resume_record.get("user_id") != user_id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    parsed_resume = ParsedResume(**resume_record.get("parsed_data", {}))
    
    comparisons = []
    for job_id in job_ids:
        job_record = await supabase.get_by_id("jobs", job_id)
        if not job_record:
            continue
        
        job = JobListing(**job_record)
        # FIX APPLIED: Removed 'await' from synchronous call
        score = ats_scorer.score(parsed_resume, job)
        
        comparisons.append({
            "job_id": job_id,
            "job_title": job.title,
            "company": job.company,
            "location": job.location,
            "score": score.total_score,
            "breakdown": score.breakdown.model_dump(),
            "missing_skills": score.missing_skills[:5],
            "top_recommendation": score.recommendations[0] if score.recommendations else None,
            "fit_category": _categorize_fit(score.total_score)
        })
    
    comparisons.sort(key=lambda x: x["score"], reverse=True)
    for i, comp in enumerate(comparisons):
        comp["rank"] = i + 1
    
    avg_score = sum(c["score"] for c in comparisons) / len(comparisons) if comparisons else 0
    
    return {
        "resume_id": resume_id,
        "comparisons": comparisons,
        "summary": {
            "total_compared": len(comparisons),
            "excellent_fit": sum(1 for c in comparisons if c["score"] >= 80),
            "good_fit": sum(1 for c in comparisons if 65 <= c["score"] < 80),
            "needs_work": sum(1 for c in comparisons if c["score"] < 65),
            "average_score": round(avg_score, 1)
        }
    }


# ============================================================
# REWRITING ENDPOINTS
# ============================================================

@router.post(
    "/rewrite/bullet",
    summary="Rewrite a single bullet point"
)
async def rewrite_bullet_point(
    bullet: str,
    job_id: Optional[str] = None,
    keywords: Optional[List[str]] = Query(default=None),
    context: Optional[str] = None,
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Rewrite a resume bullet point to be more impactful.
    
    Improvements:
    - Starts with strong action verb
    - Incorporates relevant keywords
    - Adds metrics/quantification
    """
    ats_scorer = get_ats_scorer()
    rewriter = get_resume_rewriter()
    
    try:
        target_keywords = list(keywords) if keywords else []
        
        if job_id and not keywords:
            job_record = await supabase.get_by_id("jobs", job_id)
            if job_record:
                job = JobListing(**job_record)
                target_keywords = ats_scorer._extract_keywords(job.description)[:10]
        
        rewritten = await rewriter.rewrite_bullet_point(
            original_bullet=bullet,
            job_keywords=target_keywords,
            context=context or ""
        )
        
        return {
            "original": bullet,
            "rewritten": rewritten,
            "keywords_used": target_keywords[:5],
            "analysis": {
                "has_action_verb": _starts_with_action_verb(rewritten),
                "has_metrics": _contains_metrics(rewritten),
                "word_count": len(rewritten.split()),
                "character_count": len(rewritten)
            }
        }
        
    except Exception as e:
        logger.error(f"Bullet rewrite error: {e}")
        raise HTTPException(status_code=500, detail="Failed to rewrite bullet point")


@router.post(
    "/rewrite/summary",
    summary="Rewrite professional summary"
)
async def rewrite_summary(
    summary: str,
    job_id: str,
    years_experience: Optional[int] = None,
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """Rewrite professional summary tailored to a specific job."""
    rewriter = get_resume_rewriter()
    
    try:
        job_record = await supabase.get_by_id("jobs", job_id)
        if not job_record:
            raise HTTPException(status_code=404, detail="Job not found")
        
        job = JobListing(**job_record)
        
        rewritten = await rewriter.rewrite_summary(
            original_summary=summary,
            job_title=job.title,
            job_description=job.description,
            years_experience=years_experience
        )
        
        return {
            "original": summary,
            "rewritten": rewritten,
            "target_job": job.title,
            "target_company": job.company,
            "word_count": len(rewritten.split())
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Summary rewrite error: {e}")
        raise HTTPException(status_code=500, detail="Failed to rewrite summary")


@router.post(
    "/suggest/skills",
    summary="Suggest skills to add"
)
async def suggest_skills(
    resume_id: str,
    job_id: str,
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """Suggest skills candidate might have but hasn't listed."""
    ats_scorer = get_ats_scorer()
    rewriter = get_resume_rewriter()
    
    try:
        resume_record = await supabase.get_by_id("resumes", resume_id)
        if not resume_record:
            raise HTTPException(status_code=404, detail="Resume not found")
        if resume_record.get("user_id") != user_id:
            raise HTTPException(status_code=403, detail="Access denied")
        
        parsed_resume = ParsedResume(**resume_record.get("parsed_data", {}))
        
        job_record = await supabase.get_by_id("jobs", job_id)
        if not job_record:
            raise HTTPException(status_code=404, detail="Job not found")
        
        job = JobListing(**job_record)
        current_skills = [s.name for s in parsed_resume.skills]
        
        suggestions = await rewriter.suggest_skills_to_add(
            current_skills=current_skills,
            job_description=job.description,
            resume_text=parsed_resume.raw_text
        )
        
        job_skills = ats_scorer._extract_required_skills(job.description, job.tags or [])
        current_lower = {s.lower() for s in current_skills}
        missing = [s for s in job_skills if s.lower() not in current_lower]
        
        return {
            "current_skills": current_skills,
            "ai_suggestions": suggestions,
            "missing_from_job": missing[:10],
            "job_title": job.title
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Skill suggestion error: {e}")
        raise HTTPException(status_code=500, detail="Failed to suggest skills")


# ============================================================
# COVER LETTER ENDPOINT
# ============================================================

@router.post(
    "/cover-letter",
    summary="Generate a cover letter"
)
async def generate_cover_letter(
    resume_id: str,
    job_id: str,
    tone: str = Query(default="professional", description="professional, enthusiastic, conversational"),
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Generate a tailored cover letter.
    
    **Tones:**
    - professional: Formal, traditional
    - enthusiastic: Energetic, startup-friendly
    - conversational: Friendly but professional
    """
    optimizer = get_resume_optimizer()
    
    try:
        resume_record = await supabase.get_by_id("resumes", resume_id)
        if not resume_record:
            raise HTTPException(status_code=404, detail="Resume not found")
        if resume_record.get("user_id") != user_id:
            raise HTTPException(status_code=403, detail="Access denied")
        
        parsed_resume = ParsedResume(**resume_record.get("parsed_data", {}))
        
        job_record = await supabase.get_by_id("jobs", job_id)
        if not job_record:
            raise HTTPException(status_code=404, detail="Job not found")
        
        job = JobListing(**job_record)
        
        valid_tones = ["professional", "enthusiastic", "conversational"]
        if tone not in valid_tones:
            tone = "professional"
        
        cover_letter = await optimizer.generate_cover_letter(
            resume=parsed_resume,
            job=job,
            tone=tone
        )
        
        return {
            "cover_letter": cover_letter,
            "job_title": job.title,
            "company": job.company,
            "tone": tone,
            "word_count": len(cover_letter.split())
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Cover letter error: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate cover letter")


# ============================================================
# VERSION MANAGEMENT ENDPOINTS
# ============================================================

@router.get(
    "/versions",
    summary="Get all optimized versions for a resume"
)
async def get_resume_versions(
    resume_id: str,
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase),
    limit: int = Query(default=10, ge=1, le=50)
):
    """Get all optimized versions of a resume."""
    resume_record = await supabase.get_by_id("resumes", resume_id)
    if not resume_record:
        raise HTTPException(status_code=404, detail="Resume not found")
    if resume_record.get("user_id") != user_id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    versions = await supabase.query(
        table="resume_versions",
        filters={"resume_id": resume_id},
        order_by="created_at",
        ascending=False,
        limit=limit
    )
    
    enriched = []
    for v in versions:
        job = await supabase.get_by_id("jobs", v.get("job_id"))
        enriched.append({
            "id": v["id"],
            "resume_id": v["resume_id"],
            "job_id": v["job_id"],
            "job_title": job.get("title") if job else "Unknown",
            "company": job.get("company") if job else "Unknown",
            "ats_score": v.get("ats_score"),
            "original_score": v.get("original_score"),
            "improvement": round(v.get("ats_score", 0) - v.get("original_score", 0), 1),
            "file_url": v.get("file_url"),
            "created_at": v.get("created_at")
        })
    
    return {"versions": enriched, "count": len(enriched)}


@router.get(
    "/versions/{version_id}",
    summary="Get a specific optimized version"
)
async def get_version(
    version_id: str,
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """Get details of a specific optimized resume version."""
    version = await supabase.get_by_id("resume_versions", version_id)
    if not version:
        raise HTTPException(status_code=404, detail="Version not found")
    
    resume = await supabase.get_by_id("resumes", version.get("resume_id"))
    if not resume or resume.get("user_id") != user_id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    job = await supabase.get_by_id("jobs", version.get("job_id"))
    
    return {
        "version": version,
        "job": job,
        "optimized_content": version.get("optimized_data")
    }
