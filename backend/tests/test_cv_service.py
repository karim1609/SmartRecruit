"""
Unit and integration tests for CVService (CV Orchestration Layer).

Tests the coordination of extraction, parsing, embedding, MongoDB profile updates,
Qdrant vector upserting, and cache invalidation.
"""

import os
import tempfile
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from bson import ObjectId

from app.services.cv_service import CandidateNotFoundError, CVService


@pytest.fixture
def mock_dependencies():
    mock_extractor = MagicMock()
    mock_extractor.extract.return_value = {
        "text": "John Doe\nPython Developer with 4 years experience in FastAPI and Docker.\nEmail: john@test.com",
        "metadata": {"filename": "john_cv.pdf", "format": "pdf", "character_count": 85, "word_count": 15},
    }

    mock_parser = MagicMock()
    mock_parser.parse.return_value = {
        "personal_info": {"full_name": "John Doe", "email": "john@test.com", "phone": "+212600000000", "location": "Casablanca"},
        "summary": "Python Developer",
        "skills": ["python", "fastapi", "docker", "mongodb"],
        "technical_skills": {"languages": ["python"]},
        "soft_skills": [],
        "experience": [{"position": "Backend Developer", "company": "Tech", "years": 4.0}],
        "education": [{"degree": "Master", "institution": "School"}],
        "years_of_experience": 4.0,
        "raw_text": "Sample raw text",
    }

    mock_embedder = MagicMock()
    mock_embedder.generate_cv_embedding.return_value = [0.1] * 384

    return mock_extractor, mock_parser, mock_embedder


@pytest.mark.asyncio
async def test_process_and_save_candidate_cv_success(mock_dependencies):
    mock_extractor, mock_parser, mock_embedder = mock_dependencies

    with tempfile.TemporaryDirectory() as temp_dir:
        service = CVService(
            extraction_svc=mock_extractor,
            parsing_svc=mock_parser,
            embedding_svc=mock_embedder,
            upload_dir=temp_dir,
        )

        cand_id = ObjectId()
        candidate_doc = {
            "_id": cand_id,
            "user_id": "user_123",
            "full_name": "John Doe",
            "skills": [],
            "cv_filename": None,
            "cv_path": None,
        }

        with patch("app.services.cv_service.candidates_collection") as mock_coll, \
             patch("app.services.cv_service.get_qdrant_client") as mock_qdrant_fn, \
             patch("app.services.cv_service.initialize_qdrant_collection") as mock_init_qdrant, \
             patch("app.services.cv_service.cache_service") as mock_cache:

            mock_coll.find_one.return_value = candidate_doc
            mock_qdrant = MagicMock()
            mock_qdrant_fn.return_value = mock_qdrant

            file_payload = ("john_cv.pdf", b"%PDF-1.4 mock pdf data")
            result = await service.process_and_save_candidate_cv(cand_id, file_payload)

            assert result["candidate_id"] == str(cand_id)
            assert result["cv_filename"] == "john_cv.pdf"
            assert "python" in result["parsed_skills"]
            assert result["years_of_experience"] == 4.0
            assert result["qdrant_indexed"] is True

            # Verify Qdrant upsert called
            assert mock_qdrant.upsert.called
            # Verify MongoDB updated
            assert mock_coll.update_one.called
            # Verify Cache invalidated
            assert mock_cache.invalidate_all_matching.called


@pytest.mark.asyncio
async def test_process_candidate_not_found(mock_dependencies):
    mock_extractor, mock_parser, mock_embedder = mock_dependencies
    service = CVService(
        extraction_svc=mock_extractor,
        parsing_svc=mock_parser,
        embedding_svc=mock_embedder,
    )

    with patch("app.services.cv_service.candidates_collection") as mock_coll:
        mock_coll.find_one.return_value = None

        with pytest.raises(CandidateNotFoundError):
            await service.process_and_save_candidate_cv(ObjectId(), ("file.pdf", b"data"))


@pytest.mark.asyncio
async def test_delete_candidate_cv_success():
    service = CVService()
    cand_id = ObjectId()

    with tempfile.NamedTemporaryFile(delete=False) as tf:
        tf.write(b"cv content")
        temp_cv_path = tf.name

    candidate_doc = {
        "_id": cand_id,
        "cv_path": temp_cv_path,
        "cv_filename": "cv.pdf",
    }

    with patch("app.services.cv_service.candidates_collection") as mock_coll, \
         patch("app.services.cv_service.get_qdrant_client") as mock_qdrant_fn, \
         patch("app.services.cv_service.cache_service") as mock_cache:

        mock_coll.find_one.return_value = candidate_doc
        mock_qdrant = MagicMock()
        mock_qdrant_fn.return_value = mock_qdrant

        success = await service.delete_candidate_cv(cand_id)

        assert success is True
        assert not os.path.exists(temp_cv_path)
        assert mock_qdrant.delete.called
        assert mock_coll.update_one.called
        assert mock_cache.invalidate_all_matching.called
