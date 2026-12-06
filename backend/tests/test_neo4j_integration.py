"""
Integration and end-to-end workflow tests for optional Neo4j Skill Graph support.

- Isolated workflow tests run under ordinary `pytest tests` using mocks.
- Live Neo4j database tests are marked `@pytest.mark.integration` and skipped
  automatically unless NEO4J_ENABLED=true and Neo4j is reachable.
"""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

from app.core.dependencies import get_current_user
from app.database.neo4j_client import ping as ping_neo4j
from app.main import app
from app.routes.job_offers import create_job_offer, delete_job_offer, update_job_offer
from app.models.job_offer import JobOfferCreate, JobOfferUpdate
from app.services.cv_service import CVService
from app.services.graph_service import GraphService


# ==============================================================================
# ISOLATED WORKFLOW & API TESTS (RUN ALWAYS)
# ==============================================================================


@pytest.mark.asyncio
async def test_cv_upload_replace_and_delete_sync_to_neo4j(tmp_path):
    """CV upload, replacement, and deletion synchronize skills and node removal to Neo4j."""
    cand_id = ObjectId()
    cand_doc = {
        "_id": cand_id,
        "user_id": "u1",
        "full_name": "Test Candidate",
        "skills": ["old_skill"],
        "experience": [{"position": "Engineer", "years": 2.0}],
    }

    mock_ext = MagicMock()
    mock_ext.extract.return_value = {"text": "Python React Docker", "metadata": {"filename": "cv1.pdf"}}
    mock_parse = MagicMock()
    mock_parse.parse.return_value = {
        "personal_info": {},
        "skills": ["python", "react", "docker"],
        "experience": [],
        "education": [],
        "years_of_experience": 2.0,
    }
    mock_embed = MagicMock()
    mock_embed.generate_cv_embedding.return_value = [0.1] * 384

    svc = CVService(
        extraction_svc=mock_ext,
        parsing_svc=mock_parse,
        embedding_svc=mock_embed,
        upload_dir=str(tmp_path),
    )

    with patch("app.services.cv_service.candidates_collection") as mock_coll, \
         patch("app.services.cv_service.initialize_qdrant_collection"), \
         patch("app.services.cv_service.get_qdrant_client"), \
         patch("app.services.cv_service.cache_service") as mock_cache, \
         patch("app.services.cv_service.graph_service") as mock_graph:

        mock_coll.find_one.return_value = cand_doc
        res = await svc.process_and_save_candidate_cv(cand_id, ("cv1.pdf", b"%PDF-1.4 mock"))

        assert res["parsed_skills"] == ["python", "react", "docker"]
        mock_graph.upsert_candidate.assert_called_once()
        args, kwargs = mock_graph.upsert_candidate.call_args
        assert args[0] == str(cand_id)
        assert sorted(args[1]) == ["docker", "python", "react"]
        mock_cache.invalidate_all_matching.assert_called()

        # Delete CV removes candidate from Neo4j and invalidates cache
        mock_cache.reset_mock()
        deleted = await svc.delete_candidate_cv(cand_id)
        assert deleted is True
        mock_graph.delete_candidate.assert_called_once_with(str(cand_id))
        mock_cache.invalidate_all_matching.assert_called_once()


def test_job_crud_syncs_neo4j_and_invalidates_matching_cache():
    """Job creation, update, and deletion sync Neo4j and invalidate matching cache."""
    job_id = ObjectId()
    comp_id = ObjectId()
    recruiter = {"id": "rec_1", "email": "r@test.com", "role": "recruiter"}

    stored_job = {
        "_id": job_id,
        "title": "Backend Engineer",
        "company_id": str(comp_id),
        "description": "FastAPI & Qdrant",
        "required_skills": ["python", "fastapi"],
        "min_experience": 2,
        "location": "Remote",
        "status": "open",
        "created_by": "rec_1",
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }

    with patch("app.routes.job_offers.get_company_membership"), \
         patch("app.routes.job_offers.check_offer_permission"), \
         patch("app.routes.job_offers.job_offers_collection") as mock_jobs, \
         patch("app.routes.job_offers.graph_service") as mock_graph, \
         patch("app.routes.job_offers.cache_service") as mock_cache:

        mock_jobs.insert_one.return_value = MagicMock(inserted_id=job_id)
        created = create_job_offer(
            JobOfferCreate(
                title="Backend Engineer",
                company_id=str(comp_id),
                description="FastAPI & Qdrant",
                required_skills=["python", "fastapi"],
                min_experience=2,
                location="Remote",
                status="open",
            ),
            current_user=recruiter,
        )
        assert created["id"] == str(job_id)
        mock_graph.upsert_job.assert_called_with(str(job_id), ["python", "fastapi"])

        # Update job skills -> updates Neo4j & invalidates matching cache
        mock_jobs.find_one.return_value = {**stored_job, "required_skills": ["python", "docker"]}
        updated = update_job_offer(
            str(job_id),
            JobOfferUpdate(required_skills=["python", "docker"]),
            current_user=recruiter,
        )
        assert updated["required_skills"] == ["python", "docker"]
        mock_graph.upsert_job.assert_called_with(str(job_id), ["python", "docker"])
        mock_cache.invalidate_job_matching.assert_called_with(str(job_id))

        # Delete job -> deletes from Neo4j & invalidates matching cache
        mock_cache.reset_mock()
        delete_job_offer(str(job_id), current_user=recruiter)
        mock_graph.delete_job.assert_called_with(str(job_id))
        mock_cache.invalidate_job_matching.assert_called_with(str(job_id))


def test_admin_graph_resync_auth_and_execution():
    """Unauthorized users get 401/403; admin triggers sync_all_from_mongo and cache invalidation."""
    client = TestClient(app)

    # 1. Unauthenticated -> 401/403
    unauth_res = client.post("/admin/graph/resync")
    assert unauth_res.status_code in (401, 403)

    # 2. Candidate / Recruiter -> 403 Forbidden
    for role in ("candidate", "recruiter"):
        app.dependency_overrides[get_current_user] = lambda r=role: {"id": "u1", "email": "u@t.com", "role": r}
        try:
            res = client.post("/admin/graph/resync")
            assert res.status_code == 403
        finally:
            app.dependency_overrides.clear()

    # 3. Admin -> 200 OK with sync counts
    app.dependency_overrides[get_current_user] = lambda: {"id": "admin_1", "email": "a@t.com", "role": "admin"}
    try:
        with patch("app.services.graph_service.graph_service") as mock_graph, \
             patch("app.services.cache_service.cache_service") as mock_cache:
            mock_graph.is_enabled.return_value = True
            mock_graph.sync_all_from_mongo.return_value = {"candidates": 10, "jobs": 3}
            mock_graph.get_stats.return_value = {"enabled": True, "reachable": True, "candidates": 10}

            res = client.post("/admin/graph/resync")
            assert res.status_code == 200
            body = res.json()
            assert body["status"] == "success"
            assert body["synced"] == {"candidates": 10, "jobs": 3}
            mock_cache.invalidate_all_matching.assert_called_once()
    finally:
        app.dependency_overrides.clear()


# ==============================================================================
# LIVE NEO4J DATABASE INTEGRATION TESTS (SKIPPED UNLESS NEO4J IS ENABLED & UP)
# ==============================================================================


@pytest.mark.integration
def test_live_neo4j_end_to_end_graph_operations():
    """
    Real Neo4j integration test covering schema seeding, strict HAS_SKILL replacement,
    job upsert/delete, and exact + depth-1 + depth-2 + missing graph scoring.
    """
    if not ping_neo4j():
        pytest.skip("Live Neo4j is disabled or unreachable (set NEO4J_ENABLED=true to run).")

    svc = GraphService()
    assert svc.ensure_schema() is True

    cand_exact = "it_cand_exact"
    cand_d1 = "it_cand_d1"
    cand_d2 = "it_cand_d2"
    cand_missing = "it_cand_missing"
    job_id = "it_job_1"

    try:
        # 1. Upsert candidates & verify strict replacement
        assert svc.upsert_candidate(cand_exact, ["cobol"]) is True
        assert svc.upsert_candidate(cand_exact, ["ReactJS", "Docker"]) is True  # replaces cobol
        assert svc.upsert_candidate(cand_d1, ["vue.js"]) is True  # depth-1 to react (w=0.6)
        assert svc.upsert_candidate(cand_d2, ["helm"]) is True  # helm -> kubernetes -> docker (depth-2)

        assert svc.upsert_job(job_id, ["react", "docker", "obscure_unlisted_skill"]) is True

        scores = svc.graph_scores(
            ["react", "docker", "obscure_unlisted_skill"],
            [cand_exact, cand_d1, cand_d2, cand_missing],
        )
        assert scores is not None

        # Exact candidate: react (1.0) + docker (1.0) + obscure (0.0) = 2.0/3 = 0.6667
        assert scores[cand_exact]["direct"] == ["react", "docker"]
        assert scores[cand_exact]["score"] == pytest.approx(0.6667, abs=1e-3)

        # Depth-1 candidate (vue.js): react via vue.js (0.6*0.6=0.36) + missing docker + missing obscure
        assert scores[cand_d1]["related"][0]["required"] == "react"
        assert scores[cand_d1]["related"][0]["via"] == "vue.js"
        assert scores[cand_d1]["related"][0]["depth"] == 1
        assert scores[cand_d1]["score"] == pytest.approx(0.12, abs=1e-3)

        # Depth-2 candidate (helm): docker via helm (0.3) + missing react + missing obscure
        assert scores[cand_d2]["related"][0]["required"] == "docker"
        assert scores[cand_d2]["related"][0]["via"] == "helm"
        assert scores[cand_d2]["related"][0]["depth"] == 2
        assert scores[cand_d2]["score"] == pytest.approx(0.10, abs=1e-3)

        # Missing candidate: 0.0
        assert scores[cand_missing]["score"] == 0.0
        assert scores[cand_missing]["score_pct"] == 0.0
    finally:
        for cid in (cand_exact, cand_d1, cand_d2):
            svc.delete_candidate(cid)
        svc.delete_job(job_id)
