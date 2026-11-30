"""
Unit tests for EmbeddingService.

Tests text embedding, CV embedding, Job embedding, empty input handling,
dimension consistency, and model reuse.
"""

from unittest.mock import MagicMock, patch

import pytest

from app.services.embedding_service import EmbeddingService, EmbeddingServiceError


@pytest.fixture
def embedding_svc():
    return EmbeddingService(model_name="sentence-transformers/all-MiniLM-L6-v2", expected_dimension=384)


def test_generate_embedding_dimension(embedding_svc):
    """Test that generate_embedding returns a vector with expected 384 dimensions."""
    text = "Senior Python Developer with expertise in FastAPI, MongoDB, and Redis."
    vector = embedding_svc.generate_embedding(text)

    assert isinstance(vector, list)
    assert len(vector) == 384
    assert all(isinstance(val, float) for val in vector)


def test_generate_embedding_empty_text(embedding_svc):
    """Test that empty or blank text returns a 384-dimensional zero vector."""
    zero_vec = embedding_svc.generate_embedding("")
    assert len(zero_vec) == 384
    assert all(val == 0.0 for val in zero_vec)

    zero_vec_spaces = embedding_svc.generate_embedding("   \n\t  ")
    assert len(zero_vec_spaces) == 384
    assert all(val == 0.0 for val in zero_vec_spaces)


def test_generate_cv_embedding_from_dict(embedding_svc):
    """Test generating embedding from structured CV dictionary."""
    cv_data = {
        "summary": "Experienced Full-Stack Engineer",
        "skills": ["Python", "FastAPI", "React", "Docker"],
        "experience": [
            {"position": "Backend Engineer", "company": "TechCorp", "description": "Built APIs", "years": 3.0}
        ],
        "education": [
            {"degree": "Master CS", "institution": "University"}
        ],
    }
    vector = embedding_svc.generate_cv_embedding(cv_data)

    assert len(vector) == 384
    assert any(val != 0.0 for val in vector)


def test_generate_job_embedding_from_dict(embedding_svc):
    """Test generating embedding from structured Job Offer dictionary."""
    job_data = {
        "title": "Lead Backend Engineer",
        "description": "We are seeking a Lead Backend Engineer proficient in Python microservices and high-throughput databases.",
        "required_skills": ["Python", "FastAPI", "Redis", "Docker"],
        "min_experience": 4,
        "location": "Casablanca",
    }
    vector = embedding_svc.generate_job_embedding(job_data)

    assert len(vector) == 384
    assert any(val != 0.0 for val in vector)


def test_semantic_similarity_concept(embedding_svc):
    """Test that related texts have higher cosine similarity than unrelated texts."""
    import numpy as np

    v_python_dev = np.array(embedding_svc.generate_embedding("Python Backend Developer FastAPI Docker"))
    v_fastapi_job = np.array(embedding_svc.generate_embedding("Hiring Python Engineer with FastAPI and container experience"))
    v_culinary_job = np.array(embedding_svc.generate_embedding("Executive Pastry Chef specializing in French pastries and baking"))

    # Cosine similarity
    sim_related = np.dot(v_python_dev, v_fastapi_job) / (np.linalg.norm(v_python_dev) * np.linalg.norm(v_fastapi_job))
    sim_unrelated = np.dot(v_python_dev, v_culinary_job) / (np.linalg.norm(v_python_dev) * np.linalg.norm(v_culinary_job))

    assert sim_related > sim_unrelated
    assert sim_related > 0.5


def test_model_reuse_singleton(embedding_svc):
    """Test that multiple calls reuse the same model instance."""
    m1 = embedding_svc._get_model()
    m2 = embedding_svc._get_model()
    assert m1 is m2
