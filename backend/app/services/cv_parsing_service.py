"""
CV Parsing Service for SmartRecruit.

Transforms raw extracted CV text into structured candidate information:
- Contact and personal details (name, email, phone, location)
- Professional summary
- Technical and soft skills (taxonomy-based and context-extracted)
- Work experience with roles, companies, and durations
- Education history with degrees, institutions, and years
- Certifications, languages, and projects
- Derived total years of experience
"""

import logging
import re
from datetime import datetime, timezone
from typing import Any, Mapping

from app.models.candidate import Education, Experience

logger = logging.getLogger(__name__)


# ==============================================================================
# TAXONOMIES AND PATTERNS
# ==============================================================================

TECHNICAL_SKILLS_TAXONOMY: dict[str, list[str]] = {
    "languages": [
        "python", "javascript", "typescript", "java", "c++", "c#", "c", "golang", "go",
        "rust", "php", "ruby", "kotlin", "swift", "dart", "scala", "r", "julia", "sql",
        "bash", "shell", "powershell", "html", "html5", "css", "css3", "sass", "scss",
    ],
    "frameworks_and_libraries": [
        "fastapi", "django", "flask", "react", "react.js", "next.js", "nextjs", "vue",
        "vue.js", "angular", "node.js", "nodejs", "express", "express.js", "spring",
        "spring boot", ".net", "dotnet", "asp.net", "laravel", "symfony", "rails",
        "ruby on rails", "pytorch", "tensorflow", "keras", "scikit-learn", "sklearn",
        "pandas", "numpy", "scipy", "tailwind", "tailwindcss", "bootstrap", "graphql",
    ],
    "databases": [
        "mongodb", "postgresql", "postgres", "mysql", "redis", "qdrant", "neo4j",
        "elasticsearch", "sqlite", "cassandra", "dynamodb", "mariadb", "oracle",
        "couchdb", "chroma", "pinecone", "weaviate",
    ],
    "devops_and_cloud": [
        "docker", "docker compose", "kubernetes", "k8s", "aws", "amazon web services",
        "azure", "gcp", "google cloud", "ci/cd", "github actions", "gitlab ci", "jenkins",
        "terraform", "ansible", "linux", "ubuntu", "debian", "nginx", "apache", "git",
        "helm", "prometheus", "grafana",
    ],
    "concepts_and_tools": [
        "rest", "restful api", "rest api", "microservices", "kafka", "rabbitmq", "celery",
        "grpc", "jwt", "oauth", "oauth2", "openapi", "swagger", "agile", "scrum", "jira",
        "unit testing", "pytest", "jest", "cypress", "system design",
    ],
}

SOFT_SKILLS_LIST: list[str] = [
    "leadership", "communication", "teamwork", "problem solving", "critical thinking",
    "collaboration", "adaptability", "time management", "project management",
    "conflict resolution", "creativity", "presentation", "mentoring", "negotiation",
    "travail d'équipe", "résolution de problèmes", "gestion du temps", "communication",
    "autonomie", "rigueur", "esprit critique",
]

COMMON_LANGUAGES: list[str] = [
    "english", "french", "arabic", "spanish", "german", "italian", "chinese",
    "anglais", "français", "arabe", "espagnol", "allemand", "italien",
]

# Section Headers for English & French CVs
SECTION_PATTERNS: dict[str, list[str]] = {
    "summary": [
        r"\b(?:summary|professional summary|profile|about me|objective|résumé|profil|a propos)\b",
    ],
    "experience": [
        r"\b(?:work experience|experience|professional experience|employment history|work history|expérience|expériences professionnelles|parcours professionnel)\b",
    ],
    "education": [
        r"\b(?:education|academic background|qualifications|academic history|formation|formations|études|diplômes|cursus académique)\b",
    ],
    "skills": [
        r"\b(?:skills|technical skills|technologies|core competencies|competencies|compétences|competences|compétences techniques|stack)\b",
    ],
    "certifications": [
        r"\b(?:certifications|certificates|accreditations|certificats|certifications professionnelles)\b",
    ],
    "projects": [
        r"\b(?:projects|personal projects|key projects|projets|réalisations|projets personnels)\b",
    ],
    "languages": [
        r"\b(?:languages|spoken languages|language proficiency|langues|langues vivantes)\b",
    ],
}


class CVParsingService:
    """Service responsible for structuring and normalizing raw CV text."""

    def parse(self, raw_text: str, filename: str | None = None) -> dict[str, Any]:
        """
        Parse raw CV text into structured candidate information.

        :param raw_text: Normalized raw text of the CV.
        :param filename: Optional document filename for context.
        :return: Structured dictionary containing personal info, skills, experience,
                 education, certifications, languages, projects, and summary.
        """
        if not raw_text or not raw_text.strip():
            return self._empty_parse_result(raw_text or "")

        sections = self._segment_sections(raw_text)

        # 1. Contact and personal info
        personal_info = self._extract_personal_info(raw_text, sections.get("header", ""))

        # 2. Professional summary
        summary = self._extract_summary(sections.get("summary", ""), raw_text)

        # 3. Skills
        skills_data = self._extract_skills(raw_text, sections.get("skills", ""))

        # 4. Work experience
        experience_items = self._extract_experience(sections.get("experience", ""))

        # 5. Education
        education_items = self._extract_education(sections.get("education", ""))

        # 6. Certifications
        certifications = self._extract_list_items(sections.get("certifications", ""))

        # 7. Languages
        languages = self._extract_languages(raw_text, sections.get("languages", ""))

        # 8. Projects
        projects = self._extract_list_items(sections.get("projects", ""))

        # 9. Derive total years of experience
        years_of_experience = self._derive_years_of_experience(raw_text, experience_items)

        return {
            "personal_info": personal_info,
            "summary": summary,
            "skills": skills_data["all_skills"],
            "technical_skills": skills_data["technical_skills"],
            "soft_skills": skills_data["soft_skills"],
            "experience": experience_items,
            "education": education_items,
            "certifications": certifications,
            "languages": languages,
            "projects": projects,
            "years_of_experience": years_of_experience,
            "raw_text": raw_text,
        }

    # --------------------------------------------------------------------------
    # SECTION SEGMENTATION
    # --------------------------------------------------------------------------

    def _segment_sections(self, text: str) -> dict[str, str]:
        """
        Split CV text into logical sections based on common headings.
        """
        lines = text.split("\n")
        sections: dict[str, list[str]] = {"header": []}
        current_section = "header"

        # Build regex matching any section heading
        heading_map: list[tuple[str, re.Pattern]] = []
        for sec_name, patterns in SECTION_PATTERNS.items():
            for pat in patterns:
                heading_map.append((sec_name, re.compile(f"^{pat}:?$", re.IGNORECASE)))

        for line in lines:
            stripped = line.strip()

            matched_sec = None
            # Only consider relatively short non-empty lines as potential section headings
            if stripped and len(stripped) <= 50:
                for sec_name, regex in heading_map:
                    if regex.match(stripped):
                        matched_sec = sec_name
                        break

            if matched_sec:
                current_section = matched_sec
                if current_section not in sections:
                    sections[current_section] = []
            else:
                if current_section not in sections:
                    sections[current_section] = []
                sections[current_section].append(line)

        return {k: "\n".join(v).strip() for k, v in sections.items()}

    # --------------------------------------------------------------------------
    # CONTACT & PERSONAL INFO
    # --------------------------------------------------------------------------

    def _extract_personal_info(self, full_text: str, header_text: str) -> dict[str, str | None]:
        """Extract email, phone, location, and candidate name."""
        # Email
        email_pattern = r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"
        email_match = re.search(email_pattern, full_text)
        email = email_match.group(0).strip().lower() if email_match else None

        # Phone (International and national formats: +212, 06, +1, etc.)
        phone_pattern = r"(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{2,4}\)?[-.\s]?)?\d{3,4}[-.\s]?\d{3,4}\b"
        phone = None
        for match in re.finditer(phone_pattern, full_text[:1500]):
            candidate_phone = match.group(0).strip()
            # Clean digits count: phone should usually have between 9 and 15 digits
            digits = re.sub(r"\D", "", candidate_phone)
            if 9 <= len(digits) <= 15:
                phone = candidate_phone
                break

        # Location detection
        location = self._extract_location(full_text)

        # Full Name extraction
        full_name = self._extract_full_name(header_text or full_text, email)

        return {
            "full_name": full_name,
            "email": email,
            "phone": phone,
            "location": location,
        }

    def _extract_full_name(self, text_sample: str, email: str | None) -> str | None:
        """Derive full name from top lines of CV or email handle."""
        lines = [line.strip() for line in text_sample.split("\n") if line.strip()]
        for line in lines[:5]:
            # Skip lines containing email, URL, or phone numbers
            if "@" in line or "http" in line or "www" in line or re.search(r"\d{3,}", line):
                continue
            # Check if line looks like a name: 2-4 words, alphabetic
            words = line.split()
            if 2 <= len(words) <= 4:
                if all(w.replace("-", "").isalpha() for w in words):
                    # Check capitalization
                    if any(w[0].isupper() for w in words):
                        return line.title()

        # Fallback from email handle if applicable (e.g. john.doe@example.com)
        if email:
            handle = email.split("@")[0]
            parts = re.split(r"[._-]", handle)
            if len(parts) >= 2 and all(p.isalpha() for p in parts):
                return " ".join(p.capitalize() for p in parts)

        return None

    def _extract_location(self, text: str) -> str | None:
        """Detect Moroccan or major international cities in the text."""
        known_cities = [
            "Casablanca", "Rabat", "Marrakech", "Marrakesh", "Tangier", "Tanger",
            "Fes", "Fez", "Agadir", "Oujda", "Kenitra", "Kénitra", "Tetouan", "Tétouan",
            "Sale", "Salé", "Mohammedia", "El Jadida", "Nador", "Meknes", "Meknès",
            "Paris", "Lyon", "London", "Madrid", "Dubai", "Montreal", "Remote", "Télétravail",
        ]
        text_lower = text.lower()
        for city in known_cities:
            pattern = rf"\b{re.escape(city.lower())}\b"
            if re.search(pattern, text_lower):
                return city
        return None

    # --------------------------------------------------------------------------
    # SKILLS EXTRACTION
    # --------------------------------------------------------------------------

    def _extract_skills(self, full_text: str, skills_section: str) -> dict[str, Any]:
        """Match technical and soft skills against taxonomy with deduplication."""
        text_to_search = (skills_section + "\n" + full_text).lower()
        found_technical: dict[str, list[str]] = {}
        all_skills: set[str] = set()

        for category, terms in TECHNICAL_SKILLS_TAXONOMY.items():
            category_matches: list[str] = []
            for term in terms:
                # Word boundary match (escaped for C++, C#, .NET etc.)
                if term in {"c++", "c#", ".net"}:
                    pattern = re.escape(term)
                else:
                    pattern = rf"\b{re.escape(term)}\b"

                if re.search(pattern, text_to_search):
                    category_matches.append(term)
                    all_skills.add(term)
            if category_matches:
                found_technical[category] = sorted(list(set(category_matches)))

        found_soft: list[str] = []
        for soft_skill in SOFT_SKILLS_LIST:
            pattern = rf"\b{re.escape(soft_skill)}\b"
            if re.search(pattern, text_to_search):
                found_soft.append(soft_skill)
                all_skills.add(soft_skill)

        return {
            "all_skills": sorted(list(all_skills)),
            "technical_skills": found_technical,
            "soft_skills": sorted(list(set(found_soft))),
        }

    # --------------------------------------------------------------------------
    # EXPERIENCE & EDUCATION EXTRACTION
    # --------------------------------------------------------------------------

    def _extract_experience(self, exp_text: str) -> list[dict[str, Any]]:
        """Extract structured experience list compatible with Experience model."""
        if not exp_text:
            return []

        # Split on double newlines
        paragraphs = [p.strip() for p in exp_text.split("\n\n") if p.strip()]

        # If only 1 paragraph was found, split if multiple role headers exist
        if len(paragraphs) <= 1:
            lines = [l.strip() for l in exp_text.split("\n") if l.strip()]
            reconstructed_blocks: list[list[str]] = []
            current_block: list[str] = []

            for line in lines:
                is_new_role = (
                    (" - " in line or " at " in line.lower())
                    and not line.startswith("-")
                    and not line.startswith("•")
                    and len(line) <= 90
                )
                if is_new_role and current_block:
                    reconstructed_blocks.append(current_block)
                    current_block = [line]
                else:
                    current_block.append(line)
            if current_block:
                reconstructed_blocks.append(current_block)

            if len(reconstructed_blocks) > 1:
                paragraphs = ["\n".join(b) for b in reconstructed_blocks]

        entries: list[dict[str, Any]] = []

        for p in paragraphs:
            lines = [l.strip() for l in p.split("\n") if l.strip()]
            if not lines:
                continue

            header_line = lines[0]
            # Try to identify role and company
            role = header_line
            company = "Company"
            if " - " in header_line:
                parts = header_line.split(" - ", 1)
                role = parts[0].strip()
                company = parts[1].strip()
            elif " at " in header_line.lower():
                parts = re.split(r"\s+at\s+", header_line, flags=re.IGNORECASE)
                role = parts[0].strip()
                company = parts[1].strip() if len(parts) > 1 else "Company"

            # Parse years from text if present
            years = self._extract_years_from_snippet(p)

            desc = "\n".join(lines[1:]) if len(lines) > 1 else None

            entries.append({
                "position": role[:120],
                "company": company[:120],
                "description": desc,
                "years": years,
            })

        return entries

    def _extract_education(self, edu_text: str) -> list[dict[str, Any]]:
        """Extract structured education list compatible with Education model."""
        if not edu_text:
            return []

        entries: list[dict[str, Any]] = []
        paragraphs = [p.strip() for p in edu_text.split("\n\n") if p.strip()]

        degree_keywords = [
            "master", "bachelor", "phd", "licence", "doctorat", "engineer",
            "ingénieur", "diplôme", "bsc", "msc", "bac+5", "bac+3",
        ]

        for p in paragraphs:
            lines = [l.strip() for l in p.split("\n") if l.strip()]
            if not lines:
                continue

            header = lines[0]
            # Find year
            year_match = re.search(r"\b(19\d{2}|20\d{2})\b", p)
            grad_year = int(year_match.group(0)) if year_match else None

            degree = header
            institution = lines[1] if len(lines) > 1 else "Institution"

            if " - " in header:
                parts = header.split(" - ", 1)
                degree = parts[0].strip()
                institution = parts[1].strip()

            entries.append({
                "degree": degree[:150],
                "institution": institution[:150],
                "field_of_study": None,
                "graduation_year": grad_year,
            })

        return entries

    # --------------------------------------------------------------------------
    # AUXILIARY EXTRACTORS
    # --------------------------------------------------------------------------

    def _extract_summary(self, summary_section: str, full_text: str) -> str | None:
        """Extract professional summary."""
        if summary_section and len(summary_section) > 20:
            return summary_section[:1000].strip()
        return None

    def _extract_languages(self, full_text: str, languages_section: str) -> list[str]:
        """Extract spoken languages."""
        search_space = (languages_section or full_text).lower()
        found: set[str] = set()
        for lang in COMMON_LANGUAGES:
            pattern = rf"\b{re.escape(lang)}\b"
            if re.search(pattern, search_space):
                found.add(lang.capitalize())
        return sorted(list(found))

    def _extract_list_items(self, section_text: str) -> list[str]:
        """Extract bullet points or lines from section."""
        if not section_text:
            return []
        lines = [l.strip().lstrip("-•* ").strip() for l in section_text.split("\n")]
        return [l for l in lines if len(l) > 2]

    def _derive_years_of_experience(self, text: str, experience_items: list[dict[str, Any]]) -> float:
        """Derive total years of experience from experience items or explicit mention."""
        # 1. Sum up experience items years if populated
        total_from_items = sum(item.get("years", 0) for item in experience_items)
        if total_from_items > 0:
            return round(total_from_items, 1)

        # 2. Check for explicit mention: "5+ years of experience", "3 ans d'expérience"
        explicit_patterns = [
            r"(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\s*(?:of\s*)?experience",
            r"(\d+(?:\.\d+)?)\+?\s*ans?\s*d'expérience",
        ]
        for pat in explicit_patterns:
            match = re.search(pat, text, re.IGNORECASE)
            if match:
                try:
                    return float(match.group(1))
                except ValueError:
                    continue

        return 0.0

    def _extract_years_from_snippet(self, snippet: str) -> float:
        """Parse years duration between two dates e.g. 2018 - 2022 -> 4.0."""
        # Find 4-digit years
        years = [int(y) for y in re.findall(r"\b(19\d{2}|20\d{2})\b", snippet)]
        if len(years) >= 2:
            diff = max(years) - min(years)
            return float(min(diff, 30))
        elif len(years) == 1 and re.search(r"\b(?:present|actuel|aujourd'hui)\b", snippet, re.IGNORECASE):
            current_year = datetime.now(timezone.utc).year
            diff = current_year - years[0]
            return float(max(0, min(diff, 30)))
        return 0.0

    def _empty_parse_result(self, raw_text: str) -> dict[str, Any]:
        """Return standardized empty structure on missing or blank text."""
        return {
            "personal_info": {"full_name": None, "email": None, "phone": None, "location": None},
            "summary": None,
            "skills": [],
            "technical_skills": {},
            "soft_skills": [],
            "experience": [],
            "education": [],
            "certifications": [],
            "languages": [],
            "projects": [],
            "years_of_experience": 0.0,
            "raw_text": raw_text,
        }


# Singleton instance
cv_parsing_service = CVParsingService()
