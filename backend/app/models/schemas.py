from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field, EmailStr, HttpUrl


# ============================================================
# ENUMS
# ============================================================

class JobSource(str, Enum):
    """Supported job board sources"""
    REMOTEOK = "remoteok"
    THEMUSE = "themuse"
    ADZUNA = "adzuna"
    GREENHOUSE = "greenhouse"
    LEVER = "lever"


class ApplicationStatus(str, Enum):
    """Job application status tracking"""
    READY = "ready"
    APPLIED = "applied"
    VIEWED = "viewed"
    INTERVIEW = "interview"
    REJECTED = "rejected"
    OFFER = "offer"
    WITHDRAWN = "withdrawn"


class ResumeTemplate(str, Enum):
    """Available resume templates"""
    PROFESSIONAL = "professional"
    MODERN = "modern"
    MINIMAL = "minimal"


# ============================================================
# CONTACT INFO
# ============================================================

class ContactInfo(BaseModel):
    """Parsed contact information from resume"""
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    linkedin: Optional[str] = None
    github: Optional[str] = None
    website: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "name": "John Doe",
                "email": "john.doe@email.com",
                "phone": "+1 (555) 123-4567",
                "location": "San Francisco, CA",
                "linkedin": "johndoe",
                "github": "johndoe"
            }
        }


# ============================================================
# EXPERIENCE
# ============================================================

class Experience(BaseModel):
    """Work experience entry"""
    title: str = ""
    company: str = ""
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    location: Optional[str] = None
    description: Optional[str] = None
    bullets: List[str] = Field(default_factory=list)
    
    class Config:
        json_schema_extra = {
            "example": {
                "title": "Senior Software Engineer",
                "company": "Tech Corp",
                "start_date": "Jan 2020",
                "end_date": "Present",
                "location": "San Francisco, CA",
                "bullets": [
                    "Led team of 5 engineers to deliver microservices platform",
                    "Reduced API latency by 40% through optimization",
                    "Implemented CI/CD pipeline using GitHub Actions"
                ]
            }
        }


# ============================================================
# EDUCATION
# ============================================================

class Education(BaseModel):
    """Education entry"""
    degree: str = ""
    institution: Optional[str] = None
    graduation_year: Optional[str] = None
    gpa: Optional[str] = None
    field_of_study: Optional[str] = None
    honors: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "degree": "Bachelor of Science",
                "institution": "Stanford University",
                "graduation_year": "2018",
                "gpa": "3.8",
                "field_of_study": "Computer Science"
            }
        }


# ============================================================
# SKILLS
# ============================================================

class Skill(BaseModel):
    """Individual skill entry"""
    name: str
    category: Optional[str] = None
    proficiency: Optional[str] = None  # beginner, intermediate, advanced, expert
    years_experience: Optional[int] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "name": "Python",
                "category": "Programming Languages",
                "proficiency": "expert",
                "years_experience": 5
            }
        }


# ============================================================
# PARSED RESUME
# ============================================================

class ParsedResume(BaseModel):
    """Complete parsed resume structure"""
    raw_text: str
    contact_info: ContactInfo = Field(default_factory=ContactInfo)
    summary: Optional[str] = None
    experiences: List[Experience] = Field(default_factory=list)
    education: List[Education] = Field(default_factory=list)
    skills: List[Skill] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    projects: List[Dict[str, Any]] = Field(default_factory=list)
    sections: Dict[str, str] = Field(default_factory=dict)
    
    class Config:
        json_schema_extra = {
            "example": {
                "raw_text": "John Doe\njohn@email.com\n...",
                "contact_info": {
                    "name": "John Doe",
                    "email": "john@email.com"
                },
                "summary": "Experienced software engineer...",
                "experiences": [],
                "education": [],
                "skills": []
            }
        }


# ============================================================
# JOB LISTINGS
# ============================================================

class JobSearchParams(BaseModel):
    """Parameters for job search"""
    role_titles: List[str] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)
    locations: List[str] = Field(default_factory=list)
    remote_only: bool = False
    min_salary: Optional[int] = None
    max_salary: Optional[int] = None
    experience_level: Optional[str] = None  # entry, mid, senior, lead
    sources: List[JobSource] = Field(default_factory=list)
    excluded_companies: List[str] = Field(default_factory=list)
    limit: int = Field(default=20, ge=1, le=100)
    country: str = "us"
    
    class Config:
        json_schema_extra = {
            "example": {
                "role_titles": ["ML Engineer", "Machine Learning Engineer"],
                "keywords": ["Python", "TensorFlow", "PyTorch"],
                "locations": ["Remote", "India"],
                "remote_only": True,
                "min_salary": 120000,
                "limit": 20
            }
        }


class JobListing(BaseModel):
    """Job listing from any source"""
    external_id: str
    source: str
    title: str
    company: str = ""
    location: str = ""
    description: str = ""
    url: str
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    tags: List[str] = Field(default_factory=list)
    posted_at: Optional[datetime] = None
    raw_data: Dict[str, Any] = Field(default_factory=dict)
    
    class Config:
        json_schema_extra = {
            "example": {
                "external_id": "abc123",
                "source": "remoteok",
                "title": "Senior ML Engineer",
                "company": "AI Startup",
                "location": "Remote",
                "description": "We are looking for...",
                "url": "https://example.com/apply",
                "salary_min": 150000,
                "salary_max": 200000,
                "tags": ["python", "machine-learning", "tensorflow"]
            }
        }


class JobListingDB(JobListing):
    """Job listing with database fields"""
    id: str
    fetched_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        from_attributes = True


# ============================================================
# ATS SCORING
# ============================================================

class ATSBreakdown(BaseModel):
    """Breakdown of ATS score components"""
    keyword_match: float = Field(ge=0, le=100)
    semantic_similarity: float = Field(ge=0, le=100)
    skills_match: float = Field(ge=0, le=100)
    experience_relevance: float = Field(ge=0, le=100)
    formatting_quality: float = Field(ge=0, le=100)
    
    class Config:
        json_schema_extra = {
            "example": {
                "keyword_match": 72.5,
                "semantic_similarity": 68.3,
                "skills_match": 80.0,
                "experience_relevance": 65.0,
                "formatting_quality": 90.0
            }
        }


class ATSScore(BaseModel):
    """Complete ATS scoring result"""
    total_score: float = Field(ge=0, le=100)
    breakdown: ATSBreakdown
    missing_keywords: List[str] = Field(default_factory=list)
    missing_skills: List[str] = Field(default_factory=list)
    matched_keywords: List[str] = Field(default_factory=list)
    matched_skills: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    
    class Config:
        json_schema_extra = {
            "example": {
                "total_score": 72.5,
                "breakdown": {
                    "keyword_match": 72.5,
                    "semantic_similarity": 68.3,
                    "skills_match": 80.0,
                    "experience_relevance": 65.0,
                    "formatting_quality": 90.0
                },
                "missing_keywords": ["kubernetes", "aws", "microservices"],
                "missing_skills": ["Docker", "Terraform"],
                "matched_keywords": ["python", "machine learning"],
                "matched_skills": ["Python", "TensorFlow"],
                "recommendations": [
                    "Add missing keywords to your resume",
                    "Highlight relevant experience"
                ]
            }
        }


# ============================================================
# OPTIMIZED RESUME
# ============================================================

class OptimizedResume(BaseModel):
    """Optimized resume content"""
    summary: str
    experiences: List[Dict[str, Any]] = Field(default_factory=list)
    skills: List[str] = Field(default_factory=list)
    highlights: List[str] = Field(default_factory=list)
    changes_made: List[str] = Field(default_factory=list)
    optimization_notes: str = ""
    
    class Config:
        json_schema_extra = {
            "example": {
                "summary": "Results-driven ML Engineer with 5+ years...",
                "experiences": [
                    {
                        "title": "Senior ML Engineer",
                        "company": "Tech Corp",
                        "bullets": ["Deployed models to production..."]
                    }
                ],
                "skills": ["Python", "TensorFlow", "PyTorch", "AWS"],
                "highlights": ["Increased model accuracy by 25%"],
                "changes_made": ["Added keywords: kubernetes, mlops"],
                "optimization_notes": "Focused on ML deployment experience"
            }
        }


# ============================================================
# API REQUEST/RESPONSE MODELS
# ============================================================

class ResumeUploadResponse(BaseModel):
    """Response after uploading a resume"""
    id: str
    filename: str
    parsed_data: ParsedResume
    created_at: datetime
    message: str = "Resume uploaded and parsed successfully"


class JobSearchResponse(BaseModel):
    """Response from job search"""
    jobs: List[JobListing]
    total_count: int
    sources_searched: List[str]
    search_params: JobSearchParams


class ATSScoreRequest(BaseModel):
    """Request to score a resume against a job"""
    # resume_id comes from the path param in the route, so it is not needed here
    job_id: Optional[str] = None
    job_url: Optional[str] = None
    job_description: Optional[str] = None  # Direct JD input


class ATSScoreResponse(BaseModel):
    """Response with ATS score"""
    resume_id: str
    job_id: Optional[str] = None
    job_title: str
    company: str
    score: ATSScore
    scored_at: datetime = Field(default_factory=datetime.utcnow)


class OptimizeRequest(BaseModel):
    """Request to optimize a resume"""
    resume_id: str
    job_id: str
    target_score: float = Field(default=75.0, ge=50, le=100)
    preserve_formatting: bool = True
    generate_cover_letter: bool = False


class OptimizeResponse(BaseModel):
    """Response with optimized resume"""
    resume_id: str
    job_id: str
    original_score: float
    optimized_score: float
    optimized_content: OptimizedResume
    cover_letter: Optional[str] = None
    pdf_url: Optional[str] = None
    version_id: str
    optimized_at: datetime = Field(default_factory=datetime.utcnow)


# ============================================================
# APPLICATION TRACKING
# ============================================================

class ApplicationCreate(BaseModel):
    """Create a new application record"""
    job_id: str
    resume_version_id: Optional[str] = None
    notes: Optional[str] = None


class ApplicationUpdate(BaseModel):
    """Update application status"""
    status: ApplicationStatus
    notes: Optional[str] = None
    applied_at: Optional[datetime] = None


class Application(BaseModel):
    """Full application record"""
    id: str
    user_id: str
    job_id: str
    job: Optional[JobListing] = None
    resume_version_id: Optional[str] = None
    status: ApplicationStatus
    applied_at: Optional[datetime] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class ApplicationStats(BaseModel):
    """Application statistics for dashboard"""
    total: int = 0
    ready: int = 0
    applied: int = 0
    interview: int = 0
    rejected: int = 0
    offer: int = 0


# ============================================================
# USER & PREFERENCES
# ============================================================

class UserCreate(BaseModel):
    """Create new user"""
    email: EmailStr
    # FIX APPLIED: Added for initial preference setting
    role_titles: Optional[List[str]] = None 


class User(BaseModel):
    """User model"""
    id: str
    email: EmailStr
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class SearchPreferences(BaseModel):
    """User's saved job search preferences"""
    role_titles: List[str] = Field(default_factory=list)
    locations: List[str] = Field(default_factory=list)
    min_salary: Optional[int] = None
    excluded_companies: List[str] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)
    remote_only: bool = False
    sources: List[JobSource] = Field(default_factory=list)
    
    class Config:
        json_schema_extra = {
            "example": {
                "role_titles": ["ML Engineer", "Data Scientist"],
                "locations": ["Remote", "San Francisco, CA"],
                "min_salary": 150000,
                "keywords": ["Python", "PyTorch"],
                "remote_only": True,
                "sources": ["remoteok", "themuse"]
            }
        }


class SearchPreferencesDB(SearchPreferences):
    """Search preferences with database fields"""
    id: str
    user_id: str
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# ============================================================
# RESUME VERSIONS (for tracking optimizations)
# ============================================================

class ResumeVersion(BaseModel):
    """A specific version of an optimized resume"""
    id: str
    resume_id: str
    job_id: str
    optimized_data: OptimizedResume
    file_url: Optional[str] = None
    ats_score: float
    optimization_notes: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


# ============================================================
# GENERIC RESPONSES
# ============================================================

class SuccessResponse(BaseModel):
    """Generic success response"""
    success: bool = True
    message: str


class ErrorResponse(BaseModel):
    """Generic error response"""
    success: bool = False
    error: str
    detail: Optional[str] = None


class PaginatedResponse(BaseModel):
    """Generic paginated response"""
    items: List[Any]
    total: int
    page: int
    page_size: int
    total_pages: int


# ============================================================
# HEALTH CHECK
# ============================================================

class HealthCheck(BaseModel):
    """API health check response"""
    status: str = "healthy"
    version: str = "1.0.0"
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    services: Dict[str, str] = Field(default_factory=dict)
    
    class Config:
        json_schema_extra = {
            "example": {
                "status": "healthy",
                "version": "1.0.0",
                "timestamp": "2024-01-15T10:30:00Z",
                "services": {
                    "database": "connected",
                    "job_apis": "available",
                    "llm": "available"
                }
            }
        }
