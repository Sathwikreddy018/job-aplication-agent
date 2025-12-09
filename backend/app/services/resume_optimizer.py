import json
from typing import Optional, List, Dict, Any
from openai import AsyncOpenAI
from loguru import logger

from app.models.schemas import (
    ParsedResume, 
    JobListing, 
    ATSScore, 
    OptimizedResume,
    Experience
)
from app.config import get_settings

settings = get_settings()


class ResumeOptimizer:
    """
    LLM-powered resume optimization engine
    """
    
    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = "gpt-4o-mini"  # Cost-effective, good for this task
    
    async def optimize(
        self,
        resume: ParsedResume,
        job: JobListing,
        ats_score: ATSScore,
        target_score: float = 75.0
    ) -> OptimizedResume:
        """
        Optimize resume to improve ATS score for specific job
        """
        # Build optimization prompt
        prompt = self._build_optimization_prompt(resume, job, ats_score)
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": self._get_system_prompt()
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.7,
                max_tokens=4000,
                response_format={"type": "json_object"}
            )
            
            # Parse response
            result = json.loads(response.choices[0].message.content)
            
            return OptimizedResume(
                summary=result.get("summary", resume.summary),
                experiences=self._parse_optimized_experiences(
                    result.get("experiences", []),
                    resume.experiences
                ),
                skills=result.get("skills", [s.name for s in resume.skills]),
                highlights=result.get("highlights", []),
                changes_made=result.get("changes_made", []),
                optimization_notes=result.get("notes", "")
            )
            
        except Exception as e:
            logger.error(f"Resume optimization error: {e}")
            raise
    
    def _get_system_prompt(self) -> str:
        return """You are an expert resume writer and ATS optimization specialist. 
Your job is to optimize resumes to pass Applicant Tracking Systems while maintaining 
authenticity and professionalism.

Rules:
1. NEVER fabricate experience or skills the candidate doesn't have
2. DO incorporate relevant keywords naturally into existing content
3. DO rewrite bullet points to highlight relevant achievements
4. DO quantify achievements where possible (use realistic estimates if exact numbers aren't provided)
5. DO reorder skills to prioritize those mentioned in the job description
6. DO tailor the professional summary to the specific role
7. Keep the resume concise (aim for 1-2 pages worth of content)
8. Use strong action verbs at the start of bullet points
9. Mirror language and terminology from the job description where appropriate

Output must be valid JSON with the following structure:
{
    "summary": "Optimized professional summary",
    "experiences": [
        {
            "title": "Job Title",
            "company": "Company Name",
            "bullets": ["Achievement 1", "Achievement 2", ...]
        }
    ],
    "skills": ["Skill 1", "Skill 2", ...],
    "highlights": ["Key highlight 1", "Key highlight 2"],
    "changes_made": ["Change 1", "Change 2", ...],
    "notes": "Additional optimization notes"
}"""
    
    def _build_optimization_prompt(
        self,
        resume: ParsedResume,
        job: JobListing,
        ats_score: ATSScore
    ) -> str:
        # Format current resume content
        experiences_text = ""
        for i, exp in enumerate(resume.experiences[:5]):  # Limit to 5 experiences
            bullets = "\n    - ".join(exp.bullets[:6]) if exp.bullets else "No bullets provided"
            experiences_text += f"""
  {i+1}. {exp.title} at {exp.company}
     Duration: {exp.start_date} - {exp.end_date}
     Bullets:
    - {bullets}
"""
        
        skills_text = ", ".join([s.name for s in resume.skills[:30]])
        
        missing_keywords = ", ".join(ats_score.missing_keywords[:10])
        missing_skills = ", ".join(ats_score.missing_skills[:10])
        matched_keywords = ", ".join(ats_score.matched_keywords[:10])
        
        return f"""
## TASK
Optimize this resume for the following job posting. The current ATS score is {ats_score.total_score}/100.
Target score: 75+

## JOB DETAILS
**Title:** {job.title}
**Company:** {job.company}
**Location:** {job.location}

**Job Description:**
{job.description[:3000]}

## CURRENT RESUME

**Professional Summary:**
{resume.summary or "No summary provided"}

**Experience:**
{experiences_text}

**Skills:**
{skills_text}

## ATS ANALYSIS

**Current Score Breakdown:**
- Keyword Match: {ats_score.breakdown.keyword_match}/100
- Semantic Similarity: {ats_score.breakdown.semantic_similarity}/100
- Skills Match: {ats_score.breakdown.skills_match}/100
- Experience Relevance: {ats_score.breakdown.experience_relevance}/100
- Formatting: {ats_score.breakdown.formatting_quality}/100

**Keywords Already Matched:** {matched_keywords}
**Missing Keywords to Add:** {missing_keywords}
**Missing Skills to Add (if applicable):** {missing_skills}

## INSTRUCTIONS

1. Rewrite the professional summary to target this specific role
2. Optimize each experience's bullet points to:
   - Include missing keywords where truthful
   - Highlight relevant achievements
   - Use strong action verbs
   - Add metrics/numbers where reasonable
3. Reorder and supplement the skills list to prioritize job-relevant skills
4. Identify 2-3 key highlights that make this candidate stand out for this role
5. Document all changes made

Remember: Only enhance what exists - never fabricate new experiences or skills.
"""
    
    def _parse_optimized_experiences(
        self,
        optimized_exps: List[Dict],
        original_exps: List[Experience]
    ) -> List[Dict[str, Any]]:
        """
        Merge optimized content with original experience metadata
        """
        result = []
        
        for i, opt_exp in enumerate(optimized_exps):
            # Get corresponding original experience if exists
            original = original_exps[i] if i < len(original_exps) else None
            
            result.append({
                "title": opt_exp.get("title", original.title if original else ""),
                "company": opt_exp.get("company", original.company if original else ""),
                "start_date": original.start_date if original else "",
                "end_date": original.end_date if original else "",
                "bullets": opt_exp.get("bullets", []),
                "original_bullets": original.bullets if original else []
            })
        
        return result
    
    async def generate_cover_letter(
        self,
        resume: ParsedResume,
        job: JobListing,
        tone: str = "professional"
    ) -> str:
        """
        Generate a tailored cover letter for the job
        """
        skills_text = ", ".join([s.name for s in resume.skills[:15]])
        
        recent_experience = ""
        if resume.experiences:
            exp = resume.experiences[0]
            recent_experience = f"{exp.title} at {exp.company}"
        
        prompt = f"""
Write a compelling cover letter for this job application.

**Candidate Info:**
- Name: {resume.contact_info.name or "Candidate"}
- Most Recent Role: {recent_experience}
- Key Skills: {skills_text}
- Summary: {resume.summary or "Experienced professional"}

**Job Details:**
- Title: {job.title}
- Company: {job.company}
- Description: {job.description[:2000]}

**Tone:** {tone}

Write a 3-4 paragraph cover letter that:
1. Opens with enthusiasm for the specific role and company
2. Highlights 2-3 relevant achievements/skills that match the job
3. Shows understanding of the company's needs
4. Closes with a confident call to action

Keep it under 350 words. Be genuine and specific, not generic.
"""
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert cover letter writer. Write compelling, personalized cover letters that get interviews."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.8,
                max_tokens=1000
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            logger.error(f"Cover letter generation error: {e}")
            raise


class ResumeRewriter:
    """
    Handles specific rewriting tasks for resume sections
    """
    
    def __init__(self):
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = "gpt-4o-mini"
    
    async def rewrite_bullet_point(
        self,
        original_bullet: str,
        job_keywords: List[str],
        context: str = ""
    ) -> str:
        """
        Rewrite a single bullet point to be more impactful
        """
        keywords_text = ", ".join(job_keywords[:10])
        
        prompt = f"""
Rewrite this resume bullet point to be more impactful and ATS-friendly.

Original: "{original_bullet}"

Target keywords to include (if relevant): {keywords_text}

Context: {context}

Rules:
- Start with a strong action verb
- Include metrics/numbers if possible (estimate reasonably)
- Keep it concise (under 25 words ideally)
- Incorporate relevant keywords naturally
- Don't fabricate - only enhance what's there

Return only the rewritten bullet point, nothing else.
"""
        
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=100
        )
        
        return response.choices[0].message.content.strip()
    
    async def rewrite_summary(
        self,
        original_summary: str,
        job_title: str,
        job_description: str,
        years_experience: int = None
    ) -> str:
        """
        Rewrite professional summary for specific job
        """
        prompt = f"""
Rewrite this professional summary for a {job_title} position.

Original Summary: "{original_summary or 'No summary provided'}"

Job Description Excerpt: "{job_description[:1000]}"

Years of Experience: {years_experience or 'Not specified'}

Rules:
- Keep it to 2-3 sentences
- Highlight most relevant skills for this role
- Include years of experience if known
- Use industry terminology from the job description
- Be confident but not arrogant

Return only the rewritten summary.
"""
        
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=200
        )
        
        return response.choices[0].message.content.strip()
    
    async def suggest_skills_to_add(
        self,
        current_skills: List[str],
        job_description: str,
        resume_text: str
    ) -> List[Dict[str, Any]]:
        """
        Suggest skills to add based on job and resume content
        """
        current_skills_text = ", ".join(current_skills[:20])
        
        prompt = f"""
Analyze this job description and resume to suggest skills the candidate might have but hasn't listed.

**Current Listed Skills:** {current_skills_text}

**Job Description:** {job_description[:1500]}

**Resume Content:** {resume_text[:2000]}

Identify skills that:
1. Are mentioned in the job description
2. The candidate likely has based on their experience (but didn't list)
3. Would improve their ATS score

Return as JSON array:
[
    {{"skill": "Skill Name", "confidence": "high/medium/low", "reason": "Why they likely have this"}}
]

Only suggest skills they likely actually have. Max 5 suggestions.
"""
        
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.5,
            max_tokens=500,
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        return result.get("suggestions", result) if isinstance(result, dict) else result