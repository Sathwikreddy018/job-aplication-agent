# app/services/resume_parser.py

import re
from typing import Optional, List, Dict, Any
from io import BytesIO

import pdfplumber
from loguru import logger
from docx import Document

from app.models.schemas import (
    ParsedResume,
    ContactInfo,
    Experience,
    Education,
    Skill,
)


class ResumeParser:
    """
    Parses PDF/DOCX resumes into structured data
    """

    def __init__(self):
        # Common section headers (matched with re.match on stripped line text)
        self.section_patterns = {
            "summary": r"(?i)(summary|profile|objective|about\s*me|professional\s*summary)",
            "experience": r"(?i)(work\s*experience|experience|employment|work\s*history|professional\s*experience)",
            "education": r"(?i)(education|academic|qualifications|degrees)",
            "skills": r"(?i)(skills|technical\s*skills|core\s*competencies|technologies|proficiencies)",
            "projects": r"(?i)(projects|personal\s*projects|portfolio)",
            "achievements": r"(?i)(achievements?|accomplishments?|awards|honou?rs?)",
            "hobbies": r"(?i)(hobbies|interests|extracurriculars?|activities)",
            "certifications": r"(?i)(certifications|certificates|licenses)",
        }

        # Regex patterns for contact info
        self.email_pattern = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"
        self.phone_pattern = r"(?:\+?1[-.\s]?)?[0-9]{3}[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}"
        self.linkedin_pattern = r"(?:linkedin\.com/in/|linkedin:?\s*)([a-zA-Z0-9-]+)"
        self.github_pattern = r"(?:github\.com/|github:?\s*)([a-zA-Z0-9-]+)"

    async def parse(self, file_content: bytes, filename: str) -> ParsedResume:
        """
        Main entry point - parse resume file into structured data
        """
        # Extract text based on file type
        if filename.lower().endswith(".pdf"):
            raw_text = self._extract_pdf_text(file_content)
        elif filename.lower().endswith((".docx", ".doc")):
            raw_text = self._extract_docx_text(file_content)
        else:
            raise ValueError(f"Unsupported file format: {filename}")

        if not raw_text or len(raw_text.strip()) < 50:
            raise ValueError("Could not extract sufficient text from resume")

        # Parse into structured sections
        contact_info = self._extract_contact_info(raw_text)
        sections = self._split_into_sections(raw_text)

        # Extract structured data from each section
        experiences = self._extract_experiences(sections.get("experience", ""))
        education = self._extract_education(sections.get("education", ""))
        skills = self._extract_skills(sections.get("skills", ""), raw_text)
        projects = self._extract_projects(sections.get("projects", ""))
        summary = sections.get("summary", "").strip()

        # Certifications as simple lines (optional)
        certs_text = sections.get("certifications", "").strip()
        certifications: List[str] = []
        if certs_text:
            for line in certs_text.split("\n"):
                l = line.strip(" •-\t")
                if l:
                    certifications.append(l)

        # Achievements / hobbies stay as raw text inside sections:
        # sections["achievements"], sections["hobbies"]

        return ParsedResume(
            raw_text=raw_text,
            contact_info=contact_info,
            summary=summary,
            experiences=experiences,
            education=education,
            skills=skills,
            certifications=certifications,
            projects=projects,   # List[Dict[str, Any]]
            sections=sections,   # raw text for all sections
        )

    # -------------------------------------------------------------------------
    # Text extraction
    # -------------------------------------------------------------------------
    def _extract_pdf_text(self, content: bytes) -> str:
        """Extract text from PDF using pdfplumber"""
        text_parts: List[str] = []

        try:
            with pdfplumber.open(BytesIO(content)) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
        except Exception as e:
            logger.error(f"PDF extraction error: {e}")
            raise ValueError(f"Could not parse PDF: {e}")

        return "\n".join(text_parts)

    def _extract_docx_text(self, content: bytes) -> str:
        """Extract text from DOCX"""
        text_parts: List[str] = []

        try:
            doc = Document(BytesIO(content))
            for para in doc.paragraphs:
                if para.text.strip():
                    text_parts.append(para.text)

            # Also extract from tables
            for table in doc.tables:
                for row in table.rows:
                    row_text = " | ".join(
                        cell.text.strip() for cell in row.cells if cell.text.strip()
                    )
                    if row_text:
                        text_parts.append(row_text)

        except Exception as e:
            logger.error(f"DOCX extraction error: {e}")
            raise ValueError(f"Could not parse DOCX: {e}")

        return "\n".join(text_parts)

    # -------------------------------------------------------------------------
    # Contact info
    # -------------------------------------------------------------------------
    def _extract_contact_info(self, text: str) -> ContactInfo:
        """Extract contact information using regex only"""
        first_section = "\n".join(text.split("\n")[:15])

        # Name: first non-empty line that is not email/phone
        name = None
        for line in text.split("\n"):
            line = line.strip()
            if (
                line
                and not re.search(self.email_pattern, line)
                and not re.search(self.phone_pattern, line)
            ):
                name = line
                break

        email_match = re.search(self.email_pattern, text)
        phone_match = re.search(self.phone_pattern, text)
        linkedin_match = re.search(self.linkedin_pattern, text, re.IGNORECASE)
        github_match = re.search(self.github_pattern, text, re.IGNORECASE)

        # Simple location heuristic
        location = None
        location_pattern = r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*,?\s*[A-Z]{2})\b"
        location_match = re.search(location_pattern, first_section)
        if location_match:
            location = location_match.group(1)

        return ContactInfo(
            name=name,
            email=email_match.group(0) if email_match else None,
            phone=phone_match.group(0) if phone_match else None,
            linkedin=linkedin_match.group(1) if linkedin_match else None,
            github=github_match.group(1) if github_match else None,
            location=location,
        )

    def _extract_location(self, text: str) -> Optional[str]:
        """Kept only for compatibility, not used by parse()"""
        location_pattern = r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*,?\s*[A-Z]{2})\b"
        match = re.search(location_pattern, text)
        return match.group(1) if match else None

    # -------------------------------------------------------------------------
    # Section splitting
    # -------------------------------------------------------------------------
    def _split_into_sections(self, text: str) -> Dict[str, str]:
        """Split resume into logical sections using section header patterns"""
        sections: Dict[str, str] = {}
        lines = text.split("\n")

        current_section = "header"
        current_content: List[str] = []

        for line in lines:
            line_stripped = line.strip()
            if not line_stripped:
                current_content.append(line)
                continue

            found_section = None
            for section_name, pattern in self.section_patterns.items():
                if re.match(pattern, line_stripped):
                    found_section = section_name
                    break

            if found_section:
                # Save previous section
                if current_content:
                    sections[current_section] = "\n".join(current_content).strip()
                current_section = found_section
                current_content = []
            else:
                current_content.append(line)

        # Save last section
        if current_content:
            sections[current_section] = "\n".join(current_content).strip()

        return sections

    # -------------------------------------------------------------------------
    # Experience
    # -------------------------------------------------------------------------
    def _extract_experiences(self, experience_text: str) -> List[Experience]:
        """Extract work experiences"""
        experiences: List[Experience] = []

        if not experience_text.strip():
            return experiences

        date_pattern = (
            r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s*\d{4}|"
            r"(?:19|20)\d{2})\s*[-–—to]+\s*"
            r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s*\d{4}|"
            r"(?:19|20)\d{2}|[Pp]resent|[Cc]urrent)"
        )

        lines = experience_text.split("\n")
        current_exp: Optional[Dict[str, Any]] = None

        for line in lines:
            line = line.strip()
            if not line:
                continue

            date_match = re.search(date_pattern, line, re.IGNORECASE)

            if date_match:
                # Save previous experience
                if current_exp and current_exp.get("title"):
                    experiences.append(Experience(**current_exp))

                current_exp = {
                    "title": "",
                    "company": "",
                    "start_date": date_match.group(1),
                    "end_date": date_match.group(2),
                    "location": None,
                    "description": "",
                    "bullets": [],
                }

                before_date = line[: date_match.start()].strip()
                if before_date:
                    if " at " in before_date.lower():
                        parts = before_date.split(" at ", 1)
                        current_exp["title"] = parts[0].strip()
                        current_exp["company"] = parts[1].strip() if len(parts) > 1 else ""
                    elif ", " in before_date:
                        parts = before_date.split(", ", 1)
                        current_exp["title"] = parts[0].strip()
                        current_exp["company"] = parts[1].strip() if len(parts) > 1 else ""
                    else:
                        current_exp["title"] = before_date

            elif current_exp:
                # Add as bullet point or description
                if line.startswith(("•", "-", "*", "·", "►")):
                    bullet = line.lstrip("•-*·► ").strip()
                    if bullet:
                        current_exp["bullets"].append(bullet)
                elif not current_exp["title"]:
                    current_exp["title"] = line
                elif not current_exp["company"]:
                    current_exp["company"] = line
                else:
                    current_exp["bullets"].append(line)

        if current_exp and current_exp.get("title"):
            experiences.append(Experience(**current_exp))
            # This was missing: if the last experience is added, its description
            # was not being set from its bullets.
            if current_exp.get("bullets"):
                current_exp["description"] = "\n".join(current_exp["bullets"])

        return experiences

    # -------------------------------------------------------------------------
    # Education
    # -------------------------------------------------------------------------
    def _extract_education(self, education_text: str) -> List[Education]:
        """Extract education entries"""
        education: List[Education] = []

        if not education_text.strip():
            return education

        degree_patterns = [
            r"(?i)(Ph\.?D\.?|Doctor(?:ate)?)",
            r"(?i)(M\.?S\.?|Master(?:'?s)?|MBA|M\.?A\.?)",
            r"(?i)(B\.?S\.?|Bachelor(?:'?s)?|B\.?A\.?|B\.?E\.?)",
            r"(?i)(Associate(?:'?s)?|A\.?S\.?|A\.?A\.?)",
        ]

        lines = education_text.split("\n")
        current_edu: Optional[Dict[str, Any]] = None

        for line in lines:
            line = line.strip()
            if not line:
                continue

            has_degree = any(re.search(pattern, line) for pattern in degree_patterns)
            year_match = re.search(r"(19|20)\d{2}", line)

            if has_degree:
                if current_edu:
                    education.append(Education(**current_edu))

                current_edu = {
                    "degree": line,
                    "institution": None,
                    "graduation_year": year_match.group(0) if year_match else None,
                    "gpa": None,
                    "field_of_study": None,
                    "honors": None,
                }
            elif current_edu:
                gpa_match = re.search(r"(?i)GPA:?\s*([\d.]+)", line)
                if gpa_match:
                    current_edu["gpa"] = gpa_match.group(1)
                elif not current_edu["institution"]:
                    current_edu["institution"] = line

        if current_edu:
            # Add the last parsed education entry if it exists
            education.append(Education(**current_edu))

        return education

    # -------------------------------------------------------------------------
    # Skills
    # -------------------------------------------------------------------------
    def _extract_skills(self, skills_text: str, full_text: str) -> List[Skill]:
        """Extract skills from dedicated section and full text"""
        skills: List[Skill] = []
        found_skills = set()

        tech_skills = [
            "Python",
            "Java",
            "JavaScript",
            "TypeScript",
            "C++",
            "C#",
            "Go",
            "Rust",
            "React",
            "Angular",
            "Vue",
            "Node.js",
            "Django",
            "Flask",
            "FastAPI",
            "AWS",
            "Azure",
            "GCP",
            "Docker",
            "Kubernetes",
            "Terraform",
            "PostgreSQL",
            "MySQL",
            "MongoDB",
            "Redis",
            "Elasticsearch",
            "Machine Learning",
            "Deep Learning",
            "NLP",
            "Computer Vision",
            "TensorFlow",
            "PyTorch",
            "Scikit-learn",
            "Pandas",
            "NumPy",
            "Git",
            "CI/CD",
            "Jenkins",
            "GitHub Actions",
            "REST API",
            "GraphQL",
            "Microservices",
            "Agile",
            "Scrum",
            "Linux",
            "SQL",
            "NoSQL",
            "HTML",
            "CSS",
            "SASS",
        ]

        text_to_search = skills_text if skills_text else full_text

        for skill in tech_skills:
            if re.search(rf"\b{re.escape(skill)}\b", text_to_search, re.IGNORECASE):
                if skill.lower() not in found_skills:
                    found_skills.add(skill.lower())
                    skills.append(
                        Skill(
                            name=skill,
                            category=self._categorize_skill(skill),
                            proficiency=None,
                            years_experience=None,
                        )
                    )

        if skills_text:
            potential_skills = re.split(r"[,•\-\|]|\n", skills_text)
            for item in potential_skills:
                item = item.strip()
                if item and 2 < len(item) < 50:
                    if item.lower() not in found_skills:
                        found_skills.add(item.lower())
                        skills.append(
                            Skill(name=item, category="Other", proficiency=None)
                        )

        return skills[:50]

    def _categorize_skill(self, skill: str) -> str:
        """Categorize a skill"""
        categories = {
            "Programming Languages": [
                "python",
                "java",
                "javascript",
                "typescript",
                "c++",
                "c#",
                "go",
                "rust",
                "ruby",
                "php",
            ],
            "Frameworks": [
                "react",
                "angular",
                "vue",
                "django",
                "flask",
                "fastapi",
                "node.js",
                "spring",
                "express",
            ],
            "Cloud & DevOps": [
                "aws",
                "azure",
                "gcp",
                "docker",
                "kubernetes",
                "terraform",
                "jenkins",
                "ci/cd",
            ],
            "Databases": [
                "postgresql",
                "mysql",
                "mongodb",
                "redis",
                "elasticsearch",
                "sql",
                "nosql",
            ],
            "ML/AI": [
                "machine learning",
                "deep learning",
                "nlp",
                "tensorflow",
                "pytorch",
                "scikit-learn",
            ],
            "Tools": ["git", "linux", "agile", "scrum", "jira"],
        }

        skill_lower = skill.lower()
        for category, skills_list in categories.items():
            if skill_lower in skills_list:
                return category

        return "Other"

    # -------------------------------------------------------------------------
    # Projects  -> List[Dict[str, Any]] for ParsedResume.projects
    # -------------------------------------------------------------------------
    def _extract_projects(self, projects_text: str) -> List[Dict[str, Any]]:
        """
        Extract projects from the 'projects' section.

        Heuristic:
        - Any non-empty, non-bullet line starts a new project (title).
        - Bullet / numbered lines are treated as bullets.
        - Lines mentioning 'Tech', 'Stack', 'Tools', 'Technologies' are parsed into technologies.
        """
        projects: List[Dict[str, Any]] = []

        if not projects_text.strip():
            return projects

        lines = projects_text.split("\n")
        current: Optional[Dict[str, Any]] = None

        def finalize_current():
            if not current:
                return

            # Deduplicate technologies
            tech_unique: List[str] = []
            seen = set()
            for t in current["technologies"]:
                t_norm = t.strip()
                if t_norm and t_norm.lower() not in seen and len(t_norm) < 50:
                    seen.add(t_norm.lower())
                    tech_unique.append(t_norm)

            projects.append(
                {
                    "title": current["title"],
                    "description": "\n".join(current["description_lines"]).strip(),
                    "technologies": tech_unique,
                    "bullets": current["bullets"],
                }
            )

        for raw_line in lines:
            line = raw_line.strip()
            if not line:
                continue

            is_bullet = line.startswith(("•", "-", "*", "·", "►")) or re.match(
                r"^\d+\.", line
            )

            # New project title
            if not is_bullet:
                if current:
                    finalize_current()
                current = {
                    "title": line,
                    "technologies": [],
                    "description_lines": [],
                    "bullets": [],
                }
                continue

            # Bullet / numbered line
            if current:
                content = re.sub(r"^[•\-\*·►\s\d\.]+", "", line).strip()
                if not content:
                    continue

                # Lines like "Tech stack: React, Node.js, MongoDB"
                if re.search(r"(?i)(tech|stack|technolog|tools|skills)", content):
                    content_no_label = re.sub(
                        r"(?i)^(tech(\s*stack)?|technologies|tools|skills)\s*[:\-]?\s*",
                        "",
                        content,
                    )
                    tech_parts = re.split(r"[,\|/]| and ", content_no_label)
                    for t in tech_parts:
                        t_clean = t.strip()
                        if t_clean:
                            current["technologies"].append(t_clean)
                else:
                    current["bullets"].append(content)

        if current:
            finalize_current()

        return projects