"""
Unit tests for GraphService (Neo4j Skill Graph).

Tests skill normalization & alias mapping, idempotent schema creation & ontology
seeding, strict transactional HAS_SKILL replacement, single-query graph scoring
(depth 0/1/2 without duplicate inflation), and graceful degradation on errors.
"""

from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import pytest

from app.services.graph_service import GraphService


def _make_mock_driver(session):
    driver = MagicMock()

    @contextmanager
    def _session_ctx():
        yield session

    driver.session.side_effect = _session_ctx
    return driver


@pytest.fixture
def graph_svc():
    return GraphService()


def test_normalize_skill_aliases_and_deduplication(graph_svc):
    assert graph_svc.normalize_skill("  ReactJS ") == "react"
    assert graph_svc.normalize_skill("K8S") == "kubernetes"
    assert graph_svc.normalize_skill("Postgres") == "postgresql"
    assert graph_svc.normalize_skill("REST API") == "rest"
    assert graph_svc.normalize_skill("   ") == ""

    normalized = graph_svc.normalize_skills(["ReactJS", "react.js", "Python", "python", "k8s", ""])
    assert normalized == ["react", "python", "kubernetes"]


def test_disabled_by_default_never_touches_driver(graph_svc):
    with patch("app.services.graph_service.settings") as mock_settings, \
         patch("app.services.graph_service.get_neo4j_driver") as mock_driver_fn:
        mock_settings.NEO4J_ENABLED = False

        assert graph_svc.is_enabled() is False
        assert graph_svc.is_available() is False
        assert graph_svc.ensure_schema() is False
        assert graph_svc.upsert_candidate("c1", ["python"]) is False
        assert graph_svc.delete_candidate("c1") is False
        assert graph_svc.upsert_job("j1", ["python"]) is False
        assert graph_svc.graph_scores(["python"], ["c1"]) is None
        mock_driver_fn.assert_not_called()


def test_ensure_schema_creates_constraints_and_seeds_when_empty(graph_svc):
    session = MagicMock()
    session.run.return_value.single.return_value = {"cnt": 0}
    tx = MagicMock()
    session.execute_write.side_effect = lambda fn: fn(tx)
    driver = _make_mock_driver(session)

    with patch("app.services.graph_service.settings") as mock_settings, \
         patch("app.services.graph_service.get_neo4j_driver", return_value=driver):
        mock_settings.NEO4J_ENABLED = True

        assert graph_svc.ensure_schema() is True

        executed_cypher = [call.args[0] for call in session.run.call_args_list]
        for constraint_stmt in GraphService.CONSTRAINTS_CYPHER:
            assert constraint_stmt in executed_cypher

        assert tx.run.call_count == 1
        assert tx.run.call_args.args[0] == GraphService.SEED_ONTOLOGY_CYPHER
        seeded_edges = tx.run.call_args.kwargs["edges"]
        assert len(seeded_edges) > 20
        assert any(e["source"] == "react" and e["target"] == "vue.js" and e["weight"] == 0.6 for e in seeded_edges)


def test_ensure_schema_is_idempotent_and_deduplicates_reverse_edges(tmp_path):
    ontology_file = tmp_path / "ontology.json"
    ontology_file.write_text(
        """
        {
          "aliases": {"reactjs": "react", "vuejs": "vue.js"},
          "relations": [
            {"source": "ReactJS", "target": "VueJS", "weight": 0.5},
            {"source": "vue.js", "target": "react", "weight": 0.6}
          ]
        }
        """,
        encoding="utf-8",
    )
    svc = GraphService(ontology_path=ontology_file)

    session = MagicMock()
    tx = MagicMock()
    session.execute_write.side_effect = lambda fn: fn(tx)
    driver = _make_mock_driver(session)

    with patch("app.services.graph_service.settings") as mock_settings, \
         patch("app.services.graph_service.get_neo4j_driver", return_value=driver):
        mock_settings.NEO4J_ENABLED = True

        # Calling ensure_schema twice uses MERGE idempotently and deduplicates reverse edges
        assert svc.ensure_schema() is True
        assert svc.ensure_schema() is True
        assert tx.run.call_count == 2
        edges = tx.run.call_args.kwargs["edges"]
        assert edges == [{"source": "react", "target": "vue.js", "weight": 0.6}]


def test_upsert_candidate_strictly_replaces_skills_in_one_transaction(graph_svc):
    session = MagicMock()
    tx = MagicMock()
    session.execute_write.side_effect = lambda fn: fn(tx)
    driver = _make_mock_driver(session)

    with patch("app.services.graph_service.settings") as mock_settings, \
         patch("app.services.graph_service.get_neo4j_driver", return_value=driver):
        mock_settings.NEO4J_ENABLED = True

        ok = graph_svc.upsert_candidate(
            "cand_123",
            ["ReactJS", "Docker", "react"],
            roles=[{"position": "Backend Engineer", "years": 2.5}],
        )
        assert ok is True
        assert session.execute_write.call_count == 1
        assert tx.run.call_count == 2

        # First statement deletes old HAS_SKILL and merges deduplicated normalized skills
        skill_call = tx.run.call_args_list[0]
        assert "DELETE old_s" in skill_call.args[0]
        assert skill_call.kwargs["candidate_id"] == "cand_123"
        assert skill_call.kwargs["skills"] == ["react", "docker"]

        # Second statement updates WORKED_AS roles
        role_call = tx.run.call_args_list[1]
        assert role_call.kwargs["roles"] == [{"name": "backend engineer", "years": 2.5}]


def test_upsert_candidate_empty_skills_clears_old_relations(graph_svc):
    session = MagicMock()
    tx = MagicMock()
    session.execute_write.side_effect = lambda fn: fn(tx)
    driver = _make_mock_driver(session)

    with patch("app.services.graph_service.settings") as mock_settings, \
         patch("app.services.graph_service.get_neo4j_driver", return_value=driver):
        mock_settings.NEO4J_ENABLED = True

        assert graph_svc.upsert_candidate("cand_123", []) is True
        assert tx.run.call_args.args[0] == GraphService.UPSERT_CANDIDATE_EMPTY_SKILLS_CYPHER


def test_graph_scores_single_query_depth_0_1_2_and_no_inflation(graph_svc):
    session = MagicMock()
    # One Cypher query returns rows for both c1 and c2 across required skills ["react", "docker", "aws"]
    session.run.return_value = [
        # c1: direct react (1.0), depth-1 docker via kubernetes w=0.6 (0.36), depth-2 aws via gcp (0.3)
        {"cid": "c1", "req": "react", "is_direct": True, "d1_matches": [], "d2_matches": []},
        {
            "cid": "c1",
            "req": "docker",
            "is_direct": False,
            # Multiple depth-1 matches must NOT stack: max weight 0.6 is chosen
            "d1_matches": [{"via": "microservices", "weight": 0.55}, {"via": "kubernetes", "weight": 0.6}],
            "d2_matches": [],
        },
        {"cid": "c1", "req": "aws", "is_direct": False, "d1_matches": [], "d2_matches": [{"via": "gcp"}]},
        # c2: depth-1 react via vue.js w=0.6 (0.36), missing docker (0.0), missing aws (0.0)
        {
            "cid": "c2",
            "req": "react",
            "is_direct": False,
            "d1_matches": [{"via": "vue.js", "weight": 0.6}],
            "d2_matches": [],
        },
        {"cid": "c2", "req": "docker", "is_direct": False, "d1_matches": [], "d2_matches": []},
        {"cid": "c2", "req": "aws", "is_direct": False, "d1_matches": [], "d2_matches": []},
    ]
    driver = _make_mock_driver(session)

    with patch("app.services.graph_service.settings") as mock_settings, \
         patch("app.services.graph_service.get_neo4j_driver", return_value=driver):
        mock_settings.NEO4J_ENABLED = True

        # Duplicate required skill ("ReactJS") and duplicate candidate ID must be deduplicated
        scores = graph_svc.graph_scores(["React", "ReactJS", "Docker", "AWS"], ["c1", "c2", "c1"])

        # Only ONE Cypher query executed for all candidates
        assert session.run.call_count == 1
        assert set(scores.keys()) == {"c1", "c2"}

        # c1: (1.0 + 0.36 + 0.3) / 3 = 0.5533 -> 55.33%
        assert scores["c1"]["score"] == pytest.approx(0.5533, abs=1e-4)
        assert scores["c1"]["score_pct"] == pytest.approx(55.33, abs=0.01)
        assert scores["c1"]["direct"] == ["react"]
        assert scores["c1"]["missing"] == []
        assert len(scores["c1"]["related"]) == 2
        assert scores["c1"]["related"][0] == {
            "required": "docker",
            "via": "kubernetes",
            "depth": 1,
            "weight": 0.6,
            "credit": 0.36,
        }

        # c2: (0.36 + 0.0 + 0.0) / 3 = 0.12 -> 12.0%
        assert scores["c2"]["score"] == pytest.approx(0.12, abs=1e-4)
        assert 0.0 <= scores["c2"]["score_pct"] <= 100.0
        assert scores["c2"]["related"] == [
            {"required": "react", "via": "vue.js", "depth": 1, "weight": 0.6, "credit": 0.36}
        ]
        assert scores["c2"]["missing"] == ["docker", "aws"]


def test_direct_match_overrides_d1_d2_and_cycles_cannot_inflate_score(graph_svc):
    """Direct match = 1.0 (ignores d1/d2); multiple depth-2 paths stay 0.3; unknown/missing = 0.0."""
    session = MagicMock()
    session.run.return_value = [
        # c1: direct react WITH also d1 & d2 matches -> must score 1.0 only, not > 1.0
        {
            "cid": "c1",
            "req": "react",
            "is_direct": True,
            "d1_matches": [{"via": "vue.js", "weight": 0.6}],
            "d2_matches": [{"via": "angular"}],
        },
        # c1: multiple depth-2 paths for docker -> must score exactly 0.3
        {
            "cid": "c1",
            "req": "docker",
            "is_direct": False,
            "d1_matches": [],
            "d2_matches": [{"via": "helm"}, {"via": "ci/cd"}, {"via": "terraform"}],
        },
        # c1: unknown skill not in ontology
        {"cid": "c1", "req": "obscure_skill", "is_direct": False, "d1_matches": [], "d2_matches": []},
        # missing_cand: not in Neo4j at all -> 0.0 across all skills
        {"cid": "missing_cand", "req": "react", "is_direct": False, "d1_matches": [], "d2_matches": []},
        {"cid": "missing_cand", "req": "docker", "is_direct": False, "d1_matches": [], "d2_matches": []},
        {"cid": "missing_cand", "req": "obscure_skill", "is_direct": False, "d1_matches": [], "d2_matches": []},
    ]
    driver = _make_mock_driver(session)

    with patch("app.services.graph_service.settings") as mock_settings, \
         patch("app.services.graph_service.get_neo4j_driver", return_value=driver):
        mock_settings.NEO4J_ENABLED = True

        scores = graph_svc.graph_scores(["React", "Docker", "Obscure_Skill"], ["c1", "missing_cand"])

        # c1: (1.0 + 0.3 + 0.0) / 3 = 0.4333 -> 43.33%
        assert scores["c1"]["score"] == pytest.approx(0.4333, abs=1e-4)
        assert scores["c1"]["score_pct"] == pytest.approx(43.33, abs=0.01)
        assert scores["c1"]["direct"] == ["react"]
        assert scores["c1"]["related"] == [{"required": "docker", "via": "ci/cd", "depth": 2, "credit": 0.3}]
        assert scores["c1"]["missing"] == ["obscure_skill"]

        # missing_cand: 0.0 / 0.0%
        assert scores["missing_cand"]["score"] == 0.0
        assert scores["missing_cand"]["score_pct"] == 0.0
        assert scores["missing_cand"]["missing"] == ["react", "docker", "obscure_skill"]


def test_graph_scores_empty_or_invalid_required_skills_returns_none(graph_svc):
    session = MagicMock()
    driver = _make_mock_driver(session)

    with patch("app.services.graph_service.settings") as mock_settings, \
         patch("app.services.graph_service.get_neo4j_driver", return_value=driver):
        mock_settings.NEO4J_ENABLED = True

        assert graph_svc.graph_scores([], ["c1"]) is None
        assert graph_svc.graph_scores(None, ["c1"]) is None
        assert graph_svc.graph_scores(["   ", "\n\t"], ["c1"]) is None
        session.run.assert_not_called()


def test_graceful_degradation_when_driver_raises(graph_svc):
    session = MagicMock()
    session.run.side_effect = RuntimeError("Neo4j connection lost")
    session.execute_write.side_effect = RuntimeError("Neo4j connection lost")
    driver = _make_mock_driver(session)

    with patch("app.services.graph_service.settings") as mock_settings, \
         patch("app.services.graph_service.get_neo4j_driver", return_value=driver):
        mock_settings.NEO4J_ENABLED = True

        assert graph_svc.ensure_schema() is False
        assert graph_svc.upsert_candidate("c1", ["python"]) is False
        assert graph_svc.delete_candidate("c1") is False
        assert graph_svc.upsert_job("j1", ["python"]) is False
        assert graph_svc.graph_scores(["python"], ["c1"]) is None
