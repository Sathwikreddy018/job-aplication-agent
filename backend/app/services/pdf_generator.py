# app/services/pdf_generator.py

from typing import Optional, Dict, Any, List
from io import BytesIO

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    HRFlowable,
)
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from loguru import logger

from app.models.schemas import ParsedResume, OptimizedResume, ContactInfo


class PDFGenerator:
    """
    Generates professional PDF resumes from structured data
    """

    def __init__(self):
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()

    # ---------------------------------------------------------------------
    # STYLES
    # ---------------------------------------------------------------------
    def _setup_custom_styles(self):
        """Define custom paragraph styles"""

        # Name/Header style
        self.styles.add(
            ParagraphStyle(
                name="Name",
                parent=self.styles["Heading1"],
                fontSize=18,
                spaceAfter=6,
                textColor=HexColor("#1a1a1a"),
                alignment=TA_CENTER,
            )
        )

        # Contact info style
        self.styles.add(
            ParagraphStyle(
                name="Contact",
                parent=self.styles["Normal"],
                fontSize=10,
                textColor=HexColor("#666666"),
                alignment=TA_CENTER,
                spaceAfter=12,
            )
        )

        # Section header style
        self.styles.add(
            ParagraphStyle(
                name="SectionHeader",
                parent=self.styles["Heading2"],
                fontSize=12,
                spaceBefore=12,
                spaceAfter=6,
                textColor=HexColor("#2563eb"),
                borderPadding=(0, 0, 3, 0),
            )
        )

        # Job / project title style
        self.styles.add(
            ParagraphStyle(
                name="JobTitle",
                parent=self.styles["Normal"],
                fontSize=11,
                fontName="Helvetica-Bold",
                spaceAfter=2,
            )
        )

        # Company / dates style
        self.styles.add(
            ParagraphStyle(
                name="CompanyDate",
                parent=self.styles["Normal"],
                fontSize=10,
                textColor=HexColor("#444444"),
                spaceAfter=4,
            )
        )

        # Bullet style
        self.styles.add(
            ParagraphStyle(
                name="ResumeBullet",
                parent=self.styles["Normal"],
                fontSize=10,
                leftIndent=15,
                spaceAfter=3,
                alignment=TA_JUSTIFY,
            )
        )

        # Summary style
        self.styles.add(
            ParagraphStyle(
                name="Summary",
                parent=self.styles["Normal"],
                fontSize=10,
                alignment=TA_JUSTIFY,
                spaceAfter=6,
            )
        )

        # Skills style
        self.styles.add(
            ParagraphStyle(
                name="Skills",
                parent=self.styles["Normal"],
                fontSize=10,
                spaceAfter=6,
            )
        )

        # Education title style
        self.styles.add(
            ParagraphStyle(
                name="EduTitle",
                parent=self.styles["Normal"],
                fontSize=11,
                fontName="Helvetica-Bold",
                spaceAfter=2,
            )
        )

        # Education details style
        self.styles.add(
            ParagraphStyle(
                name="EduDetails",
                parent=self.styles["Normal"],
                fontSize=10,
                textColor=HexColor("#444444"),
                spaceAfter=6,
            )
        )

    # ---------------------------------------------------------------------
    # PUBLIC ENTRYPOINTS
    # ---------------------------------------------------------------------
    def generate(
        self,
        resume: ParsedResume,
        optimized: Optional[OptimizedResume] = None,
        template: str = "professional",
    ) -> bytes:
        """
        Generate PDF from resume data
        """
        buffer = BytesIO()

        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            rightMargin=0.5 * inch,
            leftMargin=0.5 * inch,
            topMargin=0.5 * inch,
            bottomMargin=0.5 * inch,
        )

        story: List[Any] = []

        # Header (Name + Contact)
        story.extend(self._build_header(resume.contact_info))

        # Professional Summary
        summary = optimized.summary if optimized else resume.summary
        if summary:
            story.extend(self._build_summary(summary))

        # Experience
        experiences = optimized.experiences if optimized else resume.experiences
        if experiences:
            story.extend(self._build_experience(experiences, bool(optimized)))

        # Projects (new)
        story.extend(self._maybe_build_projects(resume))

        # Skills
        skills = optimized.skills if optimized else [s.name for s in resume.skills]
        if skills:
            story.extend(self._build_skills(skills))

        # Education
        if resume.education:
            story.extend(self._build_education(resume.education))

        # Achievements / Awards (from sections)
        if resume.sections.get("achievements"):
            story.extend(
                self._build_free_text_section(
                    "ACHIEVEMENTS",
                    resume.sections["achievements"],
                )
            )

        # Certifications (from sections)
        if resume.sections.get("certifications"):
            story.extend(
                self._build_free_text_section(
                    "CERTIFICATIONS",
                    resume.sections["certifications"],
                )
            )

        # Hobbies / Interests (from sections)
        if resume.sections.get("hobbies"):
            story.extend(
                self._build_free_text_section(
                    "HOBBIES & INTERESTS",
                    resume.sections["hobbies"],
                )
            )

        # Build PDF
        try:
            doc.build(story)
            pdf_bytes = buffer.getvalue()
            buffer.close()
            return pdf_bytes
        except Exception as e:
            logger.error(f"PDF generation error: {e}")
            raise

    def generate_with_template(
        self,
        resume: ParsedResume,
        optimized: Optional[OptimizedResume] = None,
        template: str = "professional",
    ) -> bytes:
        """
        Generate PDF with specific template style
        """
        if template == "modern":
            self._apply_modern_theme()
        elif template == "minimal":
            self._apply_minimal_theme()
        else:
            self._apply_professional_theme()

        return self.generate(resume, optimized, template)

    # ---------------------------------------------------------------------
    # SECTION BUILDERS
    # ---------------------------------------------------------------------
    def _build_header(self, contact: ContactInfo) -> List[Any]:
        """Build header section with name and contact info"""
        elements: List[Any] = []

        name = contact.name or "Your Name"
        elements.append(Paragraph(self._escape_text(name), self.styles["Name"]))

        parts = []
        if contact.email:
            parts.append(contact.email)
        if contact.phone:
            parts.append(contact.phone)
        if contact.location:
            parts.append(contact.location)
        if contact.linkedin:
            parts.append(f"linkedin.com/in/{contact.linkedin}")
        if contact.github:
            parts.append(f"github.com/{contact.github}")

        if parts:
            line = " • ".join(parts)
            elements.append(Paragraph(self._escape_text(line), self.styles["Contact"]))

        elements.append(
            HRFlowable(
                width="100%",
                thickness=1,
                color=HexColor("#e5e7eb"),
                spaceBefore=6,
                spaceAfter=12,
            )
        )

        return elements

    def _build_summary(self, summary: str) -> List[Any]:
        elements: List[Any] = []
        elements.append(
            Paragraph("PROFESSIONAL SUMMARY", self.styles["SectionHeader"])
        )
        elements.append(
            Paragraph(self._escape_text(summary), self.styles["Summary"])
        )
        return elements

    def _build_experience(self, experiences: list, is_optimized: bool) -> List[Any]:
        elements: List[Any] = []

        elements.append(Paragraph("EXPERIENCE", self.styles["SectionHeader"]))

        for exp in experiences[:5]:
            if isinstance(exp, dict):
                title = exp.get("title", "")
                company = exp.get("company", "")
                start_date = exp.get("start_date", "")
                end_date = exp.get("end_date", "")
                bullets = exp.get("bullets", []) or []
            else:
                title = getattr(exp, "title", "") or ""
                company = getattr(exp, "company", "") or ""
                start_date = getattr(exp, "start_date", "") or ""
                end_date = getattr(exp, "end_date", "") or ""
                bullets = getattr(exp, "bullets", []) or []

            # Title
            if title:
                elements.append(
                    Paragraph(self._escape_text(title), self.styles["JobTitle"])
                )

            # Company + dates
            date_range = f"{start_date} - {end_date}" if start_date else ""
            company_line = (
                f"{company} | {date_range}" if company and date_range else company or date_range
            )
            if company_line:
                elements.append(
                    Paragraph(
                        self._escape_text(company_line),
                        self.styles["CompanyDate"],
                    )
                )

            # Bullets
            for bullet in bullets[:6]:
                text = f"• {self._escape_text(bullet)}"
                elements.append(Paragraph(text, self.styles["ResumeBullet"]))

            elements.append(Spacer(1, 8))

        return elements

    def _maybe_build_projects(self, resume: ParsedResume) -> List[Any]:
        """
        Build a Projects section if possible:
        - Prefer structured resume.projects (list of dicts)
        - Fallback to raw text from resume.sections["projects"]
        """
        elements: List[Any] = []

        projects = getattr(resume, "projects", None)

        # Case 1: structured projects array
        if isinstance(projects, list) and len(projects) > 0:
            elements.append(Paragraph("PROJECTS", self.styles["SectionHeader"]))

            for proj in projects[:5]:
                if isinstance(proj, dict):
                    title = proj.get("title") or proj.get("name") or "Project"
                    description = proj.get("description") or ""
                    technologies = proj.get("technologies") or []
                    bullets = proj.get("bullets") or []
                else:
                    # If someone later adds a Project model class
                    title = getattr(proj, "title", None) or getattr(
                        proj, "name", "Project"
                    )
                    description = getattr(proj, "description", "") or ""
                    technologies = getattr(proj, "technologies", []) or []
                    bullets = getattr(proj, "bullets", []) or []

                # Title
                elements.append(
                    Paragraph(self._escape_text(title), self.styles["JobTitle"])
                )

                # Tech stack line
                tech_line = ""
                if isinstance(technologies, list) and technologies:
                    tech_line = "Tech: " + ", ".join(
                        [str(t).strip() for t in technologies if str(t).strip()]
                    )
                elif isinstance(technologies, str) and technologies.strip():
                    tech_line = "Tech: " + technologies.strip()

                if tech_line:
                    elements.append(
                        Paragraph(
                            self._escape_text(tech_line),
                            self.styles["CompanyDate"],
                        )
                    )

                # Description as first bullet (optional)
                if description:
                    elements.append(
                        Paragraph(
                            "• " + self._escape_text(description),
                            self.styles["ResumeBullet"],
                        )
                    )

                # Bullets
                for bullet in bullets[:6]:
                    elements.append(
                        Paragraph(
                            "• " + self._escape_text(bullet),
                            self.styles["ResumeBullet"],
                        )
                    )

                elements.append(Spacer(1, 8))

            return elements

        # Case 2: only raw "projects" text in sections
        raw_projects = resume.sections.get("projects")
        if raw_projects and raw_projects.strip():
            elements.extend(
                self._build_free_text_section(
                    "PROJECTS",
                    raw_projects,
                )
            )

        return elements

    def _build_skills(self, skills: list) -> List[Any]:
        elements: List[Any] = []

        elements.append(Paragraph("SKILLS", self.styles["SectionHeader"]))

        escaped = [self._escape_text(s) for s in skills[:25]]
        skills_text = " • ".join(escaped)
        elements.append(Paragraph(skills_text, self.styles["Skills"]))

        return elements

    def _build_education(self, education: list) -> List[Any]:
        elements: List[Any] = []

        elements.append(Paragraph("EDUCATION", self.styles["SectionHeader"]))

        for edu in education[:3]:
            if isinstance(edu, dict):
                degree = edu.get("degree", "") or ""
                institution = edu.get("institution", "") or ""
                graduation_year = edu.get("graduation_year", "") or ""
                gpa = edu.get("gpa", "") or ""
                field = edu.get("field_of_study", "") or ""
            else:
                degree = getattr(edu, "degree", "") or ""
                institution = getattr(edu, "institution", "") or ""
                graduation_year = getattr(edu, "graduation_year", "") or ""
                gpa = getattr(edu, "gpa", "") or ""
                field = getattr(edu, "field_of_study", "") or ""

            degree_text = degree
            if field and field not in degree_text:
                degree_text = f"{degree} in {field}"

            elements.append(
                Paragraph(self._escape_text(degree_text), self.styles["EduTitle"])
            )

            details_parts = []
            if institution:
                details_parts.append(institution)
            if graduation_year:
                details_parts.append(str(graduation_year))
            if gpa:
                details_parts.append(f"GPA: {gpa}")

            if details_parts:
                details_line = " | ".join(details_parts)
                elements.append(
                    Paragraph(
                        self._escape_text(details_line),
                        self.styles["EduDetails"],
                    )
                )

            elements.append(Spacer(1, 4))

        return elements

    def _build_free_text_section(self, title: str, raw_text: str) -> List[Any]:
        """
        Generic section builder for achievements, hobbies, certifications, or
        raw projects text if we don't have structured data.
        """
        elements: List[Any] = []

        if not raw_text or not raw_text.strip():
            return elements

        elements.append(Paragraph(title.upper(), self.styles["SectionHeader"]))

        lines = [l.strip() for l in raw_text.split("\n") if l.strip()]

        for line in lines:
            # If already bullet in source, strip bullet char
            if line.startswith(("•", "-", "*", "·", "►")):
                content = line.lstrip("•-*·► ").strip()
            else:
                content = line
            bullet_text = "• " + self._escape_text(content)
            elements.append(Paragraph(bullet_text, self.styles["ResumeBullet"]))

        return elements

    # ---------------------------------------------------------------------
    # UTILS & THEMES
    # ---------------------------------------------------------------------
    def _escape_text(self, text: str) -> str:
        """
        Escape special characters for ReportLab
        """
        if not text:
            return ""

        text = str(text)
        text = text.replace("&", "&amp;")
        text = text.replace("<", "&lt;")
        text = text.replace(">", "&gt;")
        text = text.replace('"', "&quot;")
        text = text.replace("\x00", "")
        text = text.replace("\r\n", " ")
        text = text.replace("\n", " ")
        text = text.replace("\r", " ")

        return text

    def _apply_professional_theme(self):
        self.styles["SectionHeader"].textColor = HexColor("#2563eb")
        self.styles["Name"].textColor = HexColor("#1a1a1a")
        self.styles["Contact"].textColor = HexColor("#666666")

    def _apply_modern_theme(self):
        self.styles["SectionHeader"].textColor = HexColor("#059669")
        self.styles["Name"].textColor = HexColor("#111827")
        self.styles["Contact"].textColor = HexColor("#059669")

    def _apply_minimal_theme(self):
        self.styles["SectionHeader"].textColor = HexColor("#374151")
        self.styles["Name"].textColor = HexColor("#111827")
        self.styles["Contact"].textColor = HexColor("#6b7280")


class ResumeTemplateManager:
    """
    Manages different resume templates
    """

    TEMPLATES = {
        "professional": {
            "name": "Professional",
            "description": "Clean, traditional format suitable for most industries",
            "primary_color": "#2563eb",
            "font_family": "Helvetica",
        },
        "modern": {
            "name": "Modern",
            "description": "Contemporary design with accent colors",
            "primary_color": "#059669",
            "font_family": "Helvetica",
        },
        "minimal": {
            "name": "Minimal",
            "description": "Simple, no-frills design focusing on content",
            "primary_color": "#374151",
            "font_family": "Helvetica",
        },
    }

    @classmethod
    def get_available_templates(cls) -> List[Dict[str, str]]:
        return [{"id": key, **value} for key, value in cls.TEMPLATES.items()]

    @classmethod
    def get_template(cls, template_id: str) -> Optional[Dict[str, Any]]:
        return cls.TEMPLATES.get(template_id)
