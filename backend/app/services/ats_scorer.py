# app/services/ats_scorer.py

import re
from typing import List, Dict, Tuple, Set
from dataclasses import dataclass
from loguru import logger

from app.models.schemas import ParsedResume, JobListing, ATSScore, ATSBreakdown, Skill


@dataclass
class ScoringWeights:
    """Configurable weights for ATS scoring components"""
    keyword_match: float = 0.35
    semantic_similarity: float = 0.15   # now a simple token overlap, not embeddings
    skills_match: float = 0.25
    experience_relevance: float = 0.15
    formatting_quality: float = 0.10


class ATSScorer:
    """
    Lightweight ATS-style scoring engine that evaluates resume–job fit
    without external ML models.
    """

    def __init__(self):
        self.weights = ScoringWeights()

        # Common stop words to ignore in keyword extraction / similarity
        self.stop_words: Set[str] = {
            "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
            "of", "with", "by", "from", "as", "is", "was", "are", "were", "been",
            "be", "have", "has", "had", "do", "does", "did", "will", "would",
            "could", "should", "may", "might", "must", "shall", "can", "need",
            "we", "you", "they", "he", "she", "it", "i", "our", "your", "their",
            "this", "that", "these", "those", "what", "which", "who", "whom",
            "about", "into", "through", "during", "before", "after", "above",
            "below", "between", "under", "again", "further", "then", "once",
            "here", "there", "when", "where", "why", "how", "all", "each",
            "few", "more", "most", "other", "some", "such", "no", "nor", "not",
            "only", "own", "same", "so", "than", "too", "very", "just", "also"
        }

    # -------------------------------------------------------------------------
    # Public entrypoint
    # -------------------------------------------------------------------------

    def score(
        self,
        resume: ParsedResume,
        job: JobListing,
    ) -> ATSScore:
        """
        Calculate comprehensive ATS score for resume against job.
        This implementation is dependency-light and should not crash
        due to ML model issues.
        """
        job_desc = job.description or ""
        job_tags = job.tags or []

        # 1) Extract job requirements
        job_keywords = self._extract_keywords(job_desc)
        job_skills = self._extract_required_skills(job_desc, job_tags)

        # 2) Individual components
        keyword_score, keyword_details = self._score_keywords(resume, job_keywords)
        semantic_score = self._score_semantic_similarity(resume.raw_text, job_desc)
        skills_score, skills_details = self._score_skills(resume.skills, job_skills)
        experience_score, exp_details = self._score_experience(resume.experiences, job_desc)
        formatting_score, format_details = self._score_formatting(resume)

        # 3) Weighted total score
        total_score = (
            keyword_score * self.weights.keyword_match +
            semantic_score * self.weights.semantic_similarity +
            skills_score * self.weights.skills_match +
            experience_score * self.weights.experience_relevance +
            formatting_score * self.weights.formatting_quality
        )

        breakdown = ATSBreakdown(
            keyword_match=round(keyword_score, 2),
            semantic_similarity=round(semantic_score, 2),
            skills_match=round(skills_score, 2),
            experience_relevance=round(experience_score, 2),
            formatting_quality=round(formatting_score, 2),
        )

        # 4) Missing keywords/skills
        resume_text_lower = (resume.raw_text or "").lower()
        missing_keywords = [
            kw for kw in job_keywords
            if kw.lower() not in resume_text_lower
        ][:10]

        resume_skill_names = {s.name.lower() for s in resume.skills}
        missing_skills = [
            skill for skill in job_skills
            if skill.lower() not in resume_skill_names
        ][:10]

        recommendations = self._generate_recommendations(
            total_score, breakdown, missing_keywords, missing_skills
        )

        return ATSScore(
            total_score=round(total_score, 2),
            breakdown=breakdown,
            missing_keywords=missing_keywords,
            missing_skills=missing_skills,
            matched_keywords=keyword_details.get("matched", []),
            matched_skills=skills_details.get("matched", []),
            recommendations=recommendations,
        )

    # -------------------------------------------------------------------------
    # Internal helpers
    # -------------------------------------------------------------------------

    def _clean_and_tokenize(self, text: str) -> List[str]:
        if not text:
            return []
        text = re.sub(r"[^\w\s]", " ", text.lower())
        tokens = [w for w in text.split() if w and w not in self.stop_words]
        return tokens

    def _extract_keywords(self, job_description: str) -> List[str]:
        """
        Extract important keywords from job description using simple
        frequency + length heuristics.
        """
        tokens = self._clean_and_tokenize(job_description)
        freq: Dict[str, int] = {}
        for t in tokens:
            if len(t) < 3:
                continue
            freq[t] = freq.get(t, 0) + 1

        # Sort by frequency desc, then alphabetically; limit to ~40
        sorted_tokens = sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))
        return [t for t, _ in sorted_tokens[:40]]

    def _extract_required_skills(self, job_description: str, tags: List[str]) -> List[str]:
        """
        Collect likely skills from tags plus simple regex patterns in the JD.
        """
        skills: Set[str] = set()

        # Add job tags as skills
        for tag in tags:
            if isinstance(tag, str) and tag.strip():
                skills.add(tag.strip())

        # Patterns for tech skills
        skill_patterns = [
            # Programming languages
            r"\b(Python|Java|JavaScript|TypeScript|C\+\+|C#|Go|Golang|Rust|Ruby|PHP|Swift|Kotlin|Scala|R)\b",
            # Frameworks
            r"\b(React|Angular|Vue|Django|Flask|FastAPI|Spring|Node\.?js|Express|Rails|Laravel|\.NET)\b",
            # Cloud/DevOps
            r"\b(AWS|Azure|GCP|Google Cloud|Docker|Kubernetes|K8s|Terraform|Ansible|Jenkins|CI/CD)\b",
            # Databases
            r"\b(SQL|PostgreSQL|MySQL|MongoDB|Redis|Elasticsearch|Cassandra|DynamoDB|Oracle)\b",
            # ML/AI
            r"\b(Machine Learning|Deep Learning|NLP|TensorFlow|PyTorch|Scikit-learn|Keras|MLOps)\b",
            # Tools / process
            r"\b(Git|GitHub|GitLab|Jira|Confluence|Slack|Linux|Unix|Agile|Scrum)\b",
            # Data
            r"\b(Pandas|NumPy|Spark|Hadoop|Airflow|Kafka|ETL|Data Pipeline)\b",
        ]

        text = job_description or ""
        for pattern in skill_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                if isinstance(match, (list, tuple)):
                    skills.add(match[0])
                else:
                    skills.add(match)

        return list(skills)

    def _score_keywords(
        self,
        resume: ParsedResume,
        job_keywords: List[str],
    ) -> Tuple[float, Dict]:
        if not job_keywords:
            return 100.0, {"matched": [], "missing": []}

        resume_text = (resume.raw_text or "").lower()
        matched: List[str] = []
        missing: List[str] = []

        for keyword in job_keywords:
            if keyword.lower() in resume_text:
                matched.append(keyword)
            else:
                missing.append(keyword)

        score = (len(matched) / len(job_keywords)) * 100 if job_keywords else 100.0
        return score, {"matched": matched, "missing": missing}

    def _score_semantic_similarity(
        self,
        resume_text: str,
        job_description: str,
    ) -> float:
        """
        Cheap semantic-ish score: Jaccard overlap of content words.
        """
        if not resume_text or not job_description:
            return 0.0

        resume_tokens = set(self._clean_and_tokenize(resume_text))
        job_tokens = set(self._clean_and_tokenize(job_description))

        if not resume_tokens or not job_tokens:
            return 0.0

        intersection = len(resume_tokens & job_tokens)
        union = len(resume_tokens | job_tokens)

        if union == 0:
            return 0.0

        jaccard = intersection / union  # between 0 and 1
        # Scale to 0–100, with slight boost
        score = min(100.0, max(0.0, jaccard * 140.0))
        return score

    def _score_skills(
        self,
        resume_skills: List[Skill],
        job_skills: List[str],
    ) -> Tuple[float, Dict]:
        if not job_skills:
            return 100.0, {"matched": [], "missing": []}

        resume_skill_names = {s.name.lower() for s in resume_skills if s.name}
        skill_variations: Set[str] = set()
        for skill in resume_skill_names:
            skill_variations.add(skill)
            skill_variations.add(skill.replace(".", ""))
            skill_variations.add(skill.replace("-", ""))
            skill_variations.add(skill.replace(" ", ""))

        matched: List[str] = []
        missing: List[str] = []

        for job_skill in job_skills:
            job_skill_lower = job_skill.lower()
            job_variants = {
                job_skill_lower,
                job_skill_lower.replace(".", ""),
                job_skill_lower.replace("-", ""),
                job_skill_lower.replace(" ", ""),
            }
            if job_variants & skill_variations:
                matched.append(job_skill)
            else:
                missing.append(job_skill)

        score = (len(matched) / len(job_skills)) * 100 if job_skills else 100.0
        return score, {"matched": matched, "missing": missing}

    def _score_experience(
        self,
        experiences: List,
        job_description: str,
    ) -> Tuple[float, Dict]:
        if not experiences:
            return 50.0, {"message": "No experience section found"}

        if not job_description:
            return 75.0, {"message": "No job description to compare"}

        # Concatenate all experience texts
        experience_text = " ".join(
            f"{exp.title or ''} {exp.company or ''} {exp.description or ''} "
            f"{' '.join(exp.bullets or [])}"
            for exp in experiences
        )

        if not experience_text.strip():
            return 50.0, {"message": "Experience section empty"}

        exp_tokens = set(self._clean_and_tokenize(experience_text))
        job_tokens = set(self._clean_and_tokenize(job_description))

        if not job_tokens:
            return 75.0, {"message": "No tokens in job description"}

        overlap = len(exp_tokens & job_tokens)
        coverage = overlap / len(job_tokens)

        # Map 0–1 coverage into 40–100 range
        score = 40.0 + coverage * 60.0
        score = max(0.0, min(100.0, score))

        return score, {
            "experiences_found": len(experiences),
            "token_overlap": overlap,
        }

    def _score_formatting(self, resume: ParsedResume) -> Tuple[float, Dict]:
        score = 100.0
        issues: List[str] = []

        contact = resume.contact_info

        if not contact.email:
            score -= 15
            issues.append("Missing email address")
        if not contact.phone:
            score -= 10
            issues.append("Missing phone number")
        if not contact.name:
            score -= 10
            issues.append("Name not clearly identified")

        if not resume.experiences:
            score -= 20
            issues.append("No experience section found")
        if not resume.skills:
            score -= 15
            issues.append("No skills section found")
        if not resume.education:
            score -= 10
            issues.append("No education section found")

        # Word count heuristic
        word_count = len((resume.raw_text or "").split())
        if word_count < 150:
            score -= 15
            issues.append("Resume too short (less than 150 words)")
        elif word_count > 1500:
            score -= 10
            issues.append("Resume too long (over 1500 words)")

        has_bullets = any(exp.bullets and len(exp.bullets) > 0 for exp in resume.experiences)
        if resume.experiences and not has_bullets:
            score -= 10
            issues.append("Experience lacks bullet points")

        return max(0.0, score), {"issues": issues, "word_count": word_count}

    def _generate_recommendations(
        self,
        total_score: float,
        breakdown: ATSBreakdown,
        missing_keywords: List[str],
        missing_skills: List[str],
    ) -> List[str]:
        recommendations: List[str] = []

        if total_score < 50:
            recommendations.append(
                "Your resume needs significant optimization for this role. "
                "Tailor it more closely to the job description."
            )
        elif total_score < 75:
            recommendations.append(
                "Your resume is a partial match. Adding missing keywords and skills could "
                "noticeably improve your chances."
            )

        if breakdown.keyword_match < 60 and missing_keywords:
            recommendations.append(
                "Add these keywords (where relevant) to your resume: "
                + ", ".join(missing_keywords[:5])
            )

        if breakdown.skills_match < 60 and missing_skills:
            recommendations.append(
                "Consider adding these skills if you have them: "
                + ", ".join(missing_skills[:5])
            )

        if breakdown.experience_relevance < 50:
            recommendations.append(
                "Rewrite your experience bullets to better highlight achievements that match "
                "the job requirements."
            )

        if breakdown.formatting_quality < 70:
            recommendations.append(
                "Improve resume structure: make sure sections for contact info, experience, "
                "skills, and education are clearly separated."
            )

        if breakdown.semantic_similarity < 50:
            recommendations.append(
                "Use some of the same terminology as the job description so ATS systems "
                "can see a stronger match."
            )

        if not recommendations:
            recommendations.append("Great match! Your resume aligns well with this position.")

        return recommendations
