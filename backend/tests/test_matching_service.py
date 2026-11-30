"""
Unit and integration tests for MatchingService.

Tests semantic scoring, skills compatibility, experience relevance,
eligibility filters, Qdrant vector retrieval, and Redis caching.
"""

from unittest.mock import MagicMock, patch

import pytest
from bson import ObjectId

from app.services.matching_service import MatchingService, find_top_candidates_for_job


@pytest.fixture
def mock_embedder():
    embedder = MagicMock()
    embedder.generate_job_embedding.return_value = [0.05] * 384
    return embedder


@pytest.fixture
def matching_svc(mock_embedder):
    return MatchingService(
        embed_svc=mock_embedder,
        weight_semantic=0.50,
        weight_skills=0.30,
        weight_experience=0.20,
    )


def test_match_candidates_full_workflow(matching_svc):
    """Test full matching workflow with mock Qdrant and MongoDB."""
    cand_id1 = ObjectId()
    cand_id2 = ObjectId()

    job_offer = {
        "_id": ObjectId(),
        "title": "Senior Python Engineer",
        "description": "Looking for a seasoned backend engineer with FastAPI and Docker.",
        "required_skills": ["python", "fastapi", "docker"],
        "min_experience": 3,
        "location": "Casablanca",
    }

    # Mock Qdrant point struct
    pt1 = MagicMock()
    pt1.score = 0.88
    pt1.payload = {"candidate_id": str(cand_id1)}

    pt2 = MagicMock()
    pt2.score = 0.65
    pt2.payload = {"candidate_id": str(cand_id2)}

    # Mock MongoDB candidate profiles
    cand1_db = {
        "_id": cand_id1,
        "user_id": "u1",
        "full_name": "Alice Martin",
        "skills": ["python", "fastapi", "docker", "redis"],
        "experience": [{"position": "Dev", "years": 4.0}],
        "location": "Casablanca",
        "cv_filename": "alice.pdf",
    }
    cand2_db = {
        "_id": cand_id2,
        "user_id": "u2",
        "full_name": "Bob Vance",
        "skills": ["python"],
        "experience": [{"position": "Junior Dev", "years": 1.0}],
        "location": "Rabat",
        "cv_filename": "bob.pdf",
    }

    with patch("app.services.matching_service.get_qdrant_client") as mock_qdrant_fn, \
         patch("app.services.matching_service.initialize_qdrant_collection"), \
         patch("app.services.matching_service.candidates_collection") as mock_coll, \
         patch("app.services.matching_service.cache_service") as mock_cache:

        mock_qdrant = MagicMock()
        mock_qdrant.query_points.return_value = MagicMock(points=[pt1, pt2])
        mock_qdrant_fn.return_value = mock_qdrant
        mock_coll.find.return_value = [cand1_db, cand2_db]
        mock_cache.get.return_value = None

        results = matching_svc.match_candidates_for_job(job_offer, top_k=5)

        assert len(results) == 2

        top_candidate = results[0]
        assert top_candidate["candidate_id"] == str(cand_id1)
        assert top_candidate["full_name"] == "Alice Martin"
        assert top_candidate["is_eligible"] is True
        assert top_candidate["skills_compatibility"] == 1.0  # All 3 skills matched
        assert top_candidate["overall_score"] > results[1]["overall_score"]

        second_candidate = results[1]
        assert second_candidate["candidate_id"] == str(cand_id2)
        assert second_candidate["is_eligible"] is False  # Fails min_experience (1.0 vs 3.0)


def test_matching_cache_hit(matching_svc):
    """Test that if cache has valid matches, it returns cached results immediately."""
    cached_payload = [
        {"candidate_id": "c123", "full_name": "Cached User", "overall_score": 0.92}
    ]
    with patch("app.services.matching_service.cache_service") as mock_cache:
        mock_cache.get.return_value = cached_payload

        results = matching_svc.match_candidates_for_job(
            {"_id": "job_cached_id", "title": "Developer"},
            top_k=5,
            use_cache=True,
        )

        assert results == cached_payload
        assert results[0]["full_name"] == "Cached User"


def test_fallback_database_matching_when_qdrant_fails(matching_svc):
    """Test graceful fallback to direct database skill matching when Qdrant errors out."""
    cand_id = ObjectId()
    job_offer = {
        "_id": ObjectId(),
        "title": "Python Specialist",
        "description": "API Engineer",
        "required_skills": ["python", "fastapi"],
    }

    cand_db = {
        "_id": cand_id,
        "user_id": "u99",
        "full_name": "Fallback Candidate",
        "skills": ["python", "fastapi", "git"],
        "cv_filename": "resume.pdf",
    }

    with patch("app.services.matching_service.get_qdrant_client", side_effect=Exception("Qdrant Down")), \
         patch("app.services.matching_service.candidates_collection") as mock_coll, \
         patch("app.services.matching_service.cache_service") as mock_cache:

        mock_cache.get.return_value = None
        mock_cursor = MagicMock()
        mock_cursor.limit.return_value = [cand_db]
        mock_coll.find.return_value = mock_cursor

        results = matching_svc.match_candidates_for_job(job_offer, top_k=3)

        assert len(results) == 1
        assert results[0]["candidate_id"] == str(cand_id)
        assert "fallback" in results[0]["explanation"].lower()
