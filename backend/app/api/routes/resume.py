from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, Query
from fastapi.responses import StreamingResponse
from typing import Optional, List
from datetime import datetime
from io import BytesIO
import uuid
from loguru import logger

from app.models.schemas import (
    ParsedResume,
    ResumeUploadResponse,
    ATSScore,
    ATSScoreRequest,
    ATSScoreResponse,
    SuccessResponse,
    ErrorResponse
)
from app.services.resume_parser import ResumeParser
from app.services.ats_scorer import ATSScorer
from app.services.pdf_generator import PDFGenerator, ResumeTemplateManager
from app.core.supabase_client import SupabaseClient
from app.api.dependencies import get_current_user_id, get_supabase

router = APIRouter()

# Initialize services
resume_parser = ResumeParser()
ats_scorer = ATSScorer()
pdf_generator = PDFGenerator()


@router.post(
    "/upload",
    response_model=ResumeUploadResponse,
    summary="Upload and parse a resume",
    description="Upload a PDF or DOCX resume file. The system will parse it into structured data."
)
async def upload_resume(
    file: UploadFile = File(..., description="Resume file (PDF or DOCX)"),
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Upload and parse a resume file.
    
    - Accepts PDF and DOCX formats
    - Extracts contact info, experience, education, skills
    - Stores original file and parsed data in database
    """
    # Validate file type
    allowed_types = [
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/msword"
    ]
    
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type: {file.content_type}. Allowed: PDF, DOCX"
        )
    
    # Validate file size (max 5MB)
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail="File too large. Maximum size is 5MB."
        )
    
    try:
        # Parse resume
        logger.info(f"Parsing resume: {file.filename}")
        parsed_data = await resume_parser.parse(content, file.filename)
        logger.debug(f"Resume parsed successfully")
        
        # Generate unique ID
        resume_id = str(uuid.uuid4())
        
        # Store parsed data in database (file storage bucket will be implemented later)
        logger.debug(f"Storing resume record in database...")
        resume_record = {
            "id": resume_id,
            "user_id": user_id,
            "original_filename": file.filename,
            "file_url": None,  # Will be set when storage bucket is available
            "parsed_data": parsed_data.model_dump(),
            "created_at": datetime.utcnow().isoformat()
        }
        
        logger.debug(f"Resume record to insert: {resume_record}")
        result = await supabase.insert("resumes", resume_record)
        logger.debug(f"Insert result: {result}")
        logger.info(f"Resume uploaded successfully: {resume_id}")
        
        return ResumeUploadResponse(
            id=resume_id,
            filename=file.filename,
            parsed_data=parsed_data,
            created_at=datetime.utcnow(),
            message="Resume uploaded and parsed successfully"
        )
        
    except ValueError as e:
        logger.error(f"Resume parsing error: {e}")
        raise HTTPException(status_code=400, detail=f"Parse error: {str(e)}")
    except Exception as e:
        logger.exception(f"Resume upload error")
        error_detail = f"Resume upload failed: {type(e).__name__}: {str(e)}"
        logger.error(error_detail)
        raise HTTPException(status_code=500, detail=error_detail)


@router.get(
    "/{resume_id}",
    response_model=ParsedResume,
    summary="Get parsed resume by ID"
)
async def get_resume(
    resume_id: str,
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Retrieve a parsed resume by its ID.
    """
    resume = await supabase.get_by_id("resumes", resume_id)
    
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    
    if resume.get("user_id") != user_id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    return ParsedResume(**resume.get("parsed_data", {}))


@router.get(
    "",
    summary="List all resumes for current user"
)
async def list_resumes(
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase),
    limit: int = Query(default=10, ge=1, le=50),
    offset: int = Query(default=0, ge=0)
):
    """
    List all resumes uploaded by the current user.
    """
    resumes = await supabase.query(
        table="resumes",
        filters={"user_id": user_id},
        order_by="created_at",
        ascending=False,
        limit=limit,
        offset=offset
    )
    
    # Return simplified list (without full parsed data)
    return {
        "resumes": [
            {
                "id": r["id"],
                "filename": r["original_filename"],
                "created_at": r["created_at"],
                "contact_name": r.get("parsed_data", {}).get("contact_info", {}).get("name")
            }
            for r in resumes
        ],
        "count": len(resumes)
    }


@router.delete(
    "/{resume_id}",
    response_model=SuccessResponse,
    summary="Delete a resume"
)
async def delete_resume(
    resume_id: str,
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Delete a resume and all associated data.
    """
    resume = await supabase.get_by_id("resumes", resume_id)
    
    if not resume:
        raise HTTPException(status_code=404, detail="Resume not found")
    
    if resume.get("user_id") != user_id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Delete from storage
    if resume.get("file_url"):
        try:
            await supabase.delete_file("resumes", resume["file_url"])
        except Exception as e:
            logger.warning(f"Failed to delete file from storage: {e}")
    
    # Delete from database
    await supabase.delete("resumes", resume_id)
    
    return SuccessResponse(message="Resume deleted successfully")


@router.post(
    "/{resume_id}/score",
    response_model=ATSScoreResponse,
    summary="Score resume against a job"
)
async def score_resume(
    resume_id: str,
    request: ATSScoreRequest,
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Calculate ATS score for a resume against a specific job.
    
    Provide either:
    - job_id: ID of a job from our database
    - job_description: Direct job description text
    """
    # Get resume
    resume_record = await supabase.get_by_id("resumes", resume_id)
    
    if not resume_record:
        raise HTTPException(status_code=404, detail="Resume not found")
    
    if resume_record.get("user_id") != user_id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    parsed_resume = ParsedResume(**resume_record.get("parsed_data", {}))
    
    # Get job details
    job = None
    job_title = "Unknown"
    company = "Unknown"
    
    if request.job_id:
        job_record = await supabase.get_by_id("jobs", request.job_id)
        if not job_record:
            raise HTTPException(status_code=404, detail="Job not found")
        
        from app.models.schemas import JobListing
        job = JobListing(**job_record)
        job_title = job.title
        company = job.company
        
    elif request.job_description:
        # Create temporary job object for scoring
        from app.models.schemas import JobListing
        job = JobListing(
            external_id="manual",
            source="manual",
            title=job_title,
            company=company,
            description=request.job_description,
            url=""
        )
    else:
        raise HTTPException(
            status_code=400,
            detail="Provide either job_id or job_description"
        )
    
    # Calculate score
    try:
        score = await ats_scorer.score(parsed_resume, job)
        
        return ATSScoreResponse(
            resume_id=resume_id,
            job_id=request.job_id,
            job_title=job_title,
            company=company,
            score=score
        )
        
    except Exception as e:
        logger.error(f"Scoring error: {e}")
        raise HTTPException(status_code=500, detail="Failed to calculate score")


@router.get(
    "/{resume_id}/download",
    summary="Download resume as PDF"
)
async def download_resume_pdf(
    resume_id: str,
    template: str = Query(default="professional", description="PDF template style"),
    user_id: str = Depends(get_current_user_id),
    supabase: SupabaseClient = Depends(get_supabase)
):
    """
    Download the parsed resume as a formatted PDF.
    
    Templates available: professional, modern, minimal
    """
    # Get resume
    resume_record = await supabase.get_by_id("resumes", resume_id)
    
    if not resume_record:
        raise HTTPException(status_code=404, detail="Resume not found")
    
    if resume_record.get("user_id") != user_id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    parsed_resume = ParsedResume(**resume_record.get("parsed_data", {}))
    
    # Validate template
    valid_templates = ["professional", "modern", "minimal"]
    if template not in valid_templates:
        template = "professional"
    
    try:
        # Generate PDF
        pdf_bytes = pdf_generator.generate_with_template(
            resume=parsed_resume,
            template=template
        )
        
        # Return as streaming response
        filename = f"resume_{template}.pdf"
        
        return StreamingResponse(
            BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename={filename}"
            }
        )
        
    except Exception as e:
        logger.error(f"PDF generation error: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate PDF")


@router.get(
    "/templates",
    summary="Get available resume templates"
)
async def get_templates():
    """
    Get list of available PDF templates.
    """
    return {
        "templates": ResumeTemplateManager.get_available_templates()
    }