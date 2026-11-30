"""
Embedding Service for SmartRecruit.

Converts CV candidate profiles and recruiter job descriptions into 384-dimensional
dense vector representations using Sentence Transformers for Qdrant semantic search.
"""

import logging
import threading
from typing import Any, Mapping

from app.core.config import settings

logger = logging.getLogger(__name__)


class EmbeddingServiceError(Exception):
    """Base exception for all embedding generation errors."""
    pass


class EmbeddingService:
    """Service providing vector embedding generation for CVs and job offers."""

    def __init__(
        self,
        model_name: str | None = None,
        expected_dimension: int | None = None,
    ):
        self.model_name = model_name or getattr(
            settings, "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
        )
        self.expected_dimension = expected_dimension or getattr(
            settings, "EMBEDDING_DIMENSION", 384
        )
        self._model = None
        self._lock = threading.Lock()

    def _get_model(self):
        """Thread-safe lazy loading of SentenceTransformer model."""
        if self._model is None:
            with self._lock:
                if self._model is None:
                    try:
                        from sentence_transformers import SentenceTransformer
                        logger.info("Loading SentenceTransformer model '%s'...", self.model_name)
                        self._model = SentenceTransformer(self.model_name)
                        logger.info("SentenceTransformer model '%s' loaded successfully.", self.model_name)
                    except ImportError as exc:
                        raise EmbeddingServiceError(
                            "The 'sentence-transformers' package is required for embedding generation. "
                            "Please install it via requirements.txt."
                        ) from exc
                    except Exception as exc:
                        logger.error("Failed to load SentenceTransformer model '%s': %s", self.model_name, exc)
                        raise EmbeddingServiceError(
                            f"Failed to load embedding model '{self.model_name}': {exc}"
                        ) from exc
        return self._model

    def generate_embedding(self, text: str) -> list[float]:
        """
        Generate a normalized dense vector embedding for arbitrary text.

        :param text: Raw or preprocessed input text.
        :return: List of floats of length expected_dimension (e.g. 384).
        """
        if not text or not text.strip():
            logger.warning("Empty or blank text passed to generate_embedding; returning zero vector.")
            return [0.0] * self.expected_dimension

        # Truncate overly long text (e.g. 8000 chars) to prevent token overflow
        cleaned_text = " ".join(text.strip().split())[:8000]

        try:
            model = self._get_model()
            embedding = model.encode(
                cleaned_text,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            vector = embedding.tolist()

            if len(vector) != self.expected_dimension:
                logger.warning(
                    "Embedding dimension mismatch: expected %d, got %d",
                    self.expected_dimension,
                    len(vector),
                )
            return vector
        except EmbeddingServiceError:
            raise
        except Exception as exc:
            logger.error("Error during embedding inference: %s", exc)
            raise EmbeddingServiceError(f"Embedding inference failed: {exc}") from exc

    def generate_cv_embedding(self, cv_data: str | Mapping[str, Any]) -> list[float]:
        """
        Generate embedding for a candidate CV from structured data or raw text.

        :param cv_data: Can be raw CV text string or parsed dictionary with
                        'skills', 'experience', 'education', 'summary', etc.
        :return: 384-dimensional vector representation.
        """
        if isinstance(cv_data, str):
            text_payload = cv_data
        elif isinstance(cv_data, Mapping):
            parts: list[str] = []

            # 1. Summary
            summary = cv_data.get("summary")
            if summary:
                parts.append(f"Professional Summary: {summary}")

            # 2. Skills
            skills = cv_data.get("skills", [])
            if skills:
                skills_str = ", ".join(skills) if isinstance(skills, list) else str(skills)
                parts.append(f"Technical & Core Skills: {skills_str}")

            # 3. Experience
            experience = cv_data.get("experience", [])
            if experience and isinstance(experience, list):
                exp_strs = []
                for exp in experience:
                    if isinstance(exp, Mapping):
                        pos = exp.get("position", "")
                        comp = exp.get("company", "")
                        desc = exp.get("description", "")
                        exp_strs.append(f"{pos} at {comp}. {desc or ''}".strip())
                    else:
                        exp_strs.append(str(exp))
                parts.append(f"Work Experience: {' | '.join(exp_strs)}")

            # 4. Education
            education = cv_data.get("education", [])
            if education and isinstance(education, list):
                edu_strs = []
                for edu in education:
                    if isinstance(edu, Mapping):
                        deg = edu.get("degree", "")
                        inst = edu.get("institution", "")
                        edu_strs.append(f"{deg} from {inst}".strip())
                    else:
                        edu_strs.append(str(edu))
                parts.append(f"Education: {' | '.join(edu_strs)}")

            # Fallback to raw_text if parts is empty
            if not parts and "raw_text" in cv_data:
                parts.append(str(cv_data["raw_text"]))

            text_payload = "\n\n".join(parts)
        else:
            text_payload = str(cv_data)

        return self.generate_embedding(text_payload)

    def generate_job_embedding(self, job_data: str | Mapping[str, Any]) -> list[float]:
        """
        Generate embedding for a job offer from structured data or raw text.

        :param job_data: Can be job description string or dictionary containing
                        'title', 'description', 'required_skills', 'location', etc.
        :return: 384-dimensional vector representation.
        """
        if isinstance(job_data, str):
            text_payload = job_data
        elif isinstance(job_data, Mapping):
            parts: list[str] = []

            # 1. Job Title
            title = job_data.get("title")
            if title:
                parts.append(f"Job Title: {title}")

            # 2. Required Skills
            skills = job_data.get("required_skills", [])
            if skills:
                skills_str = ", ".join(skills) if isinstance(skills, list) else str(skills)
                parts.append(f"Required Skills & Technologies: {skills_str}")

            # 3. Minimum Experience
            min_exp = job_data.get("min_experience")
            if min_exp is not None:
                parts.append(f"Required Experience: {min_exp} years")

            # 4. Location
            location = job_data.get("location")
            if location:
                parts.append(f"Location: {location}")

            # 5. Full Description
            description = job_data.get("description", "")
            if description:
                parts.append(f"Description: {description}")

            text_payload = "\n\n".join(parts)
        else:
            text_payload = str(job_data)

        return self.generate_embedding(text_payload)


# Singleton instance
embedding_service = EmbeddingService()
