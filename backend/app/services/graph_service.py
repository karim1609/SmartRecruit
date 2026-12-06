"""
Neo4j Skill Graph Service for SmartRecruit.

Maintains an optional, idempotent graph representation of Candidates, Skills,
JobOffers, and Roles in Neo4j, enabling ontology-aware skill matching with
partial credit for related skills at depth 1 and depth 2.

All Neo4j operations degrade gracefully when NEO4J_ENABLED is False or when
the database is unavailable.
"""

import json
import logging
from pathlib import Path
from typing import Any, Mapping

from app.core.config import settings
from app.database.connection import candidates_collection, job_offers_collection
from app.database.neo4j_client import get_neo4j_driver, ping

logger = logging.getLogger(__name__)

ONTOLOGY_PATH = Path(__file__).resolve().parent.parent / "data" / "skill_ontology.json"


class GraphService:
    """Service managing Neo4j skill ontology, candidate/job sync, and graph scoring."""

    CONSTRAINTS_CYPHER = (
        "CREATE CONSTRAINT candidate_id_unique IF NOT EXISTS FOR (c:Candidate) REQUIRE c.id IS UNIQUE",
        "CREATE CONSTRAINT skill_name_unique IF NOT EXISTS FOR (s:Skill) REQUIRE s.name IS UNIQUE",
        "CREATE CONSTRAINT job_offer_id_unique IF NOT EXISTS FOR (j:JobOffer) REQUIRE j.id IS UNIQUE",
        "CREATE CONSTRAINT role_name_unique IF NOT EXISTS FOR (r:Role) REQUIRE r.name IS UNIQUE",
    )

    SEED_ONTOLOGY_CYPHER = """
    UNWIND $edges AS edge
    MERGE (a:Skill {name: edge.source})
    MERGE (b:Skill {name: edge.target})
    MERGE (a)-[r:RELATED_TO]->(b)
    SET r.weight = toFloat(edge.weight)
    """

    UPSERT_CANDIDATE_SKILLS_CYPHER = """
    MERGE (c:Candidate {id: $candidate_id})
    WITH c
    OPTIONAL MATCH (c)-[old_s:HAS_SKILL]->(:Skill)
    DELETE old_s
    WITH c
    UNWIND $skills AS skill_name
    MERGE (s:Skill {name: skill_name})
    MERGE (c)-[:HAS_SKILL]->(s)
    """

    UPSERT_CANDIDATE_EMPTY_SKILLS_CYPHER = """
    MERGE (c:Candidate {id: $candidate_id})
    WITH c
    OPTIONAL MATCH (c)-[old_s:HAS_SKILL]->(:Skill)
    DELETE old_s
    """

    UPSERT_CANDIDATE_ROLES_CYPHER = """
    MATCH (c:Candidate {id: $candidate_id})
    OPTIONAL MATCH (c)-[old_r:WORKED_AS]->(:Role)
    DELETE old_r
    WITH c
    UNWIND $roles AS role
    MERGE (r:Role {name: role.name})
    MERGE (c)-[rel:WORKED_AS]->(r)
    SET rel.years = toFloat(role.years)
    """

    UPSERT_CANDIDATE_EMPTY_ROLES_CYPHER = """
    MATCH (c:Candidate {id: $candidate_id})
    OPTIONAL MATCH (c)-[old_r:WORKED_AS]->(:Role)
    DELETE old_r
    """

    DELETE_CANDIDATE_CYPHER = """
    MATCH (c:Candidate {id: $candidate_id})
    DETACH DELETE c
    """

    UPSERT_JOB_CYPHER = """
    MERGE (j:JobOffer {id: $job_id})
    WITH j
    OPTIONAL MATCH (j)-[old_r:REQUIRES]->(:Skill)
    DELETE old_r
    WITH j
    UNWIND $skills AS skill_name
    MERGE (s:Skill {name: skill_name})
    MERGE (j)-[:REQUIRES]->(s)
    """

    UPSERT_JOB_EMPTY_CYPHER = """
    MERGE (j:JobOffer {id: $job_id})
    WITH j
    OPTIONAL MATCH (j)-[old_r:REQUIRES]->(:Skill)
    DELETE old_r
    """

    DELETE_JOB_CYPHER = """
    MATCH (j:JobOffer {id: $job_id})
    DETACH DELETE j
    """

    GRAPH_SCORES_CYPHER = """
    UNWIND $candidate_ids AS cid
    OPTIONAL MATCH (c:Candidate {id: cid})
    OPTIONAL MATCH (c)-[:HAS_SKILL]->(cs:Skill)
    WITH cid, collect(DISTINCT cs.name) AS cand_skills
    UNWIND $required_skills AS req
    OPTIONAL MATCH (rs:Skill {name: req})
    OPTIONAL MATCH (rs)-[r1:RELATED_TO]-(s1:Skill)
      WHERE s1.name IN cand_skills AND s1.name <> req
    OPTIONAL MATCH (rs)-[:RELATED_TO]-(:Skill)-[:RELATED_TO]-(s2:Skill)
      WHERE s2.name IN cand_skills AND s2.name <> req AND NOT (rs)-[:RELATED_TO]-(s2)
    WITH cid, req, cand_skills,
         collect(DISTINCT CASE WHEN s1 IS NOT NULL THEN {via: s1.name, weight: coalesce(r1.weight, 1.0)} END) AS d1_raw,
         collect(DISTINCT CASE WHEN s2 IS NOT NULL THEN {via: s2.name} END) AS d2_raw
    RETURN cid,
           req,
           (req IN cand_skills) AS is_direct,
           [m IN d1_raw WHERE m IS NOT NULL] AS d1_matches,
           [m IN d2_raw WHERE m IS NOT NULL] AS d2_matches
    """

    def __init__(self, ontology_path: Path | None = None):
        self.ontology_path = ontology_path or ONTOLOGY_PATH
        self._aliases: dict[str, str] | None = None
        self._relations: list[dict[str, Any]] | None = None

    def _load_ontology(self) -> tuple[dict[str, str], list[dict[str, Any]]]:
        """Load aliases and related-skill edges from skill_ontology.json."""
        if self._aliases is not None and self._relations is not None:
            return self._aliases, self._relations

        aliases: dict[str, str] = {}
        relations: list[dict[str, Any]] = []
        try:
            if self.ontology_path.is_file():
                raw = json.loads(self.ontology_path.read_text(encoding="utf-8"))
                for k, v in (raw.get("aliases") or {}).items():
                    nk = " ".join(str(k).strip().lower().split())
                    nv = " ".join(str(v).strip().lower().split())
                    if nk and nv:
                        aliases[nk] = nv
                seen_edges: dict[tuple[str, str], float] = {}
                for edge in raw.get("relations") or []:
                    src = self._normalize_with_aliases(str(edge.get("source", "")), aliases)
                    tgt = self._normalize_with_aliases(str(edge.get("target", "")), aliases)
                    weight = float(edge.get("weight", 0.5))
                    weight = max(0.0, min(1.0, weight))
                    if src and tgt and src != tgt:
                        # Canonical undirected pair ordering prevents reverse-duplicate edges
                        pair = (src, tgt) if src < tgt else (tgt, src)
                        seen_edges[pair] = max(seen_edges.get(pair, 0.0), weight)
                relations = [
                    {"source": s, "target": t, "weight": w}
                    for (s, t), w in seen_edges.items()
                ]
        except Exception as exc:
            logger.warning("Failed to load skill ontology from %s: %s", self.ontology_path, exc)

        self._aliases = aliases
        self._relations = relations
        return aliases, relations

    @staticmethod
    def _normalize_with_aliases(name: str, aliases: Mapping[str, str]) -> str:
        cleaned = " ".join(str(name or "").strip().lower().split())
        if not cleaned:
            return ""
        return aliases.get(cleaned, cleaned)

    def normalize_skill(self, name: str) -> str:
        """Normalize a skill name (lowercase, trimmed, alias-mapped)."""
        aliases, _ = self._load_ontology()
        return self._normalize_with_aliases(name, aliases)

    def normalize_skills(self, skills: list[str] | None) -> list[str]:
        """Normalize and deduplicate a list of skill names preserving order."""
        seen: dict[str, None] = {}
        for s in skills or []:
            norm = self.normalize_skill(s)
            if norm and norm not in seen:
                seen[norm] = None
        return list(seen.keys())

    @staticmethod
    def _normalize_roles(roles: list[Any] | None) -> list[dict[str, Any]]:
        """Normalize and deduplicate role entries from candidate experience."""
        agg: dict[str, float] = {}
        for item in roles or []:
            if isinstance(item, Mapping):
                raw_name = item.get("name") or item.get("position") or ""
                years = float(item.get("years") or 0.0)
            else:
                raw_name = str(item or "")
                years = 0.0
            norm_name = " ".join(raw_name.strip().lower().split())
            if not norm_name:
                continue
            agg[norm_name] = round(agg.get(norm_name, 0.0) + max(0.0, years), 2)
        return [{"name": k, "years": v} for k, v in agg.items()]

    def is_enabled(self) -> bool:
        """Return True if Neo4j skill graph integration is enabled in settings."""
        try:
            return bool(getattr(settings, "NEO4J_ENABLED", False))
        except Exception:
            return False

    def is_available(self) -> bool:
        """Return True if Neo4j is enabled and reachable."""
        if not self.is_enabled():
            return False
        try:
            return ping()
        except Exception:
            return False

    def _get_driver(self):
        if not self.is_enabled():
            return None
        return get_neo4j_driver()

    def ensure_schema(self) -> bool:
        """Create uniqueness constraints idempotently and seed ontology if Skill graph is empty."""
        driver = self._get_driver()
        if driver is None:
            return False

        try:
            _, relations = self._load_ontology()
            with driver.session() as session:
                for stmt in self.CONSTRAINTS_CYPHER:
                    session.run(stmt)

                if relations:
                    # Idempotent MERGE adds any new ontology edges without duplicating existing ones
                    session.execute_write(
                        lambda tx: tx.run(self.SEED_ONTOLOGY_CYPHER, edges=relations)
                    )
                    logger.info("Synchronized %d Neo4j skill ontology edges.", len(relations))
            return True
        except Exception as exc:
            logger.warning("Neo4j ensure_schema failed: %s", exc)
            return False

    def upsert_candidate(
        self,
        candidate_id: str,
        skills: list[str] | None,
        roles: list[Any] | None = None,
    ) -> bool:
        """
        Idempotently upsert a Candidate node and strictly replace its HAS_SKILL
        (and optionally WORKED_AS) relationships in a single transaction.
        """
        driver = self._get_driver()
        if driver is None or not candidate_id:
            return False

        norm_skills = self.normalize_skills(skills)
        norm_roles = self._normalize_roles(roles) if roles is not None else None

        def _tx_fn(tx):
            if norm_skills:
                tx.run(
                    self.UPSERT_CANDIDATE_SKILLS_CYPHER,
                    candidate_id=str(candidate_id),
                    skills=norm_skills,
                )
            else:
                tx.run(
                    self.UPSERT_CANDIDATE_EMPTY_SKILLS_CYPHER,
                    candidate_id=str(candidate_id),
                )

            if norm_roles is not None:
                if norm_roles:
                    tx.run(
                        self.UPSERT_CANDIDATE_ROLES_CYPHER,
                        candidate_id=str(candidate_id),
                        roles=norm_roles,
                    )
                else:
                    tx.run(
                        self.UPSERT_CANDIDATE_EMPTY_ROLES_CYPHER,
                        candidate_id=str(candidate_id),
                    )

        try:
            with driver.session() as session:
                session.execute_write(_tx_fn)
            return True
        except Exception as exc:
            logger.warning("Neo4j upsert_candidate failed for %s: %s", candidate_id, exc)
            return False

    def delete_candidate(self, candidate_id: str) -> bool:
        """Delete a Candidate node and its relationships from Neo4j."""
        driver = self._get_driver()
        if driver is None or not candidate_id:
            return False

        try:
            with driver.session() as session:
                session.execute_write(
                    lambda tx: tx.run(self.DELETE_CANDIDATE_CYPHER, candidate_id=str(candidate_id))
                )
            return True
        except Exception as exc:
            logger.warning("Neo4j delete_candidate failed for %s: %s", candidate_id, exc)
            return False

    def upsert_job(self, job_id: str, required_skills: list[str] | None) -> bool:
        """Idempotently upsert a JobOffer node and strictly replace its REQUIRES skills."""
        driver = self._get_driver()
        if driver is None or not job_id:
            return False

        norm_skills = self.normalize_skills(required_skills)

        def _tx_fn(tx):
            if norm_skills:
                tx.run(self.UPSERT_JOB_CYPHER, job_id=str(job_id), skills=norm_skills)
            else:
                tx.run(self.UPSERT_JOB_EMPTY_CYPHER, job_id=str(job_id))

        try:
            with driver.session() as session:
                session.execute_write(_tx_fn)
            return True
        except Exception as exc:
            logger.warning("Neo4j upsert_job failed for %s: %s", job_id, exc)
            return False

    def delete_job(self, job_id: str) -> bool:
        """Delete a JobOffer node and its relationships from Neo4j."""
        driver = self._get_driver()
        if driver is None or not job_id:
            return False

        try:
            with driver.session() as session:
                session.execute_write(
                    lambda tx: tx.run(self.DELETE_JOB_CYPHER, job_id=str(job_id))
                )
            return True
        except Exception as exc:
            logger.warning("Neo4j delete_job failed for %s: %s", job_id, exc)
            return False

    def graph_scores(
        self,
        job_required_skills: list[str] | None,
        candidate_ids: list[str],
    ) -> dict[str, dict[str, Any]] | None:
        """
        Compute ontology-aware graph scores for all candidate_ids in ONE Cypher query.

        Returns None if Neo4j is disabled or unavailable.
        For each candidate_id:
            {
                "score": float in [0.0, 1.0],
                "score_pct": float in [0.0, 100.0],
                "direct": list[str],
                "related": list[{"required": str, "via": str, "depth": int, "credit": float}],
                "missing": list[str],
            }
        """
        driver = self._get_driver()
        if driver is None:
            return None

        unique_cids = list(dict.fromkeys(str(cid) for cid in candidate_ids if cid))
        if not unique_cids:
            return {}

        req_skills = self.normalize_skills(job_required_skills)
        if not req_skills:
            return {
                cid: {
                    "score": 1.0,
                    "score_pct": 100.0,
                    "direct": [],
                    "related": [],
                    "missing": [],
                }
                for cid in unique_cids
            }

        try:
            with driver.session() as session:
                rows = list(
                    session.run(
                        self.GRAPH_SCORES_CYPHER,
                        candidate_ids=unique_cids,
                        required_skills=req_skills,
                    )
                )

            per_cand: dict[str, dict[str, Any]] = {
                cid: {"credits": {}, "direct": [], "related": [], "missing": []}
                for cid in unique_cids
            }

            for row in rows:
                cid = str(row["cid"])
                req = str(row["req"])
                if cid not in per_cand or req in per_cand[cid]["credits"]:
                    continue

                is_direct = bool(row["is_direct"])
                d1_matches = row["d1_matches"] or []
                d2_matches = row["d2_matches"] or []

                if is_direct:
                    per_cand[cid]["credits"][req] = 1.0
                    per_cand[cid]["direct"].append(req)
                elif d1_matches:
                    # Pick the single highest-weighted depth-1 relation (no duplicate inflation)
                    best = max(
                        d1_matches,
                        key=lambda m: (float(m.get("weight", 1.0)), str(m.get("via", ""))),
                    )
                    weight = max(0.0, min(1.0, float(best.get("weight", 1.0))))
                    credit = round(0.6 * weight, 4)
                    per_cand[cid]["credits"][req] = credit
                    per_cand[cid]["related"].append(
                        {
                            "required": req,
                            "via": str(best.get("via", "")),
                            "depth": 1,
                            "weight": round(weight, 4),
                            "credit": credit,
                        }
                    )
                elif d2_matches:
                    best_d2 = min(str(m.get("via", "")) for m in d2_matches)
                    credit = 0.3
                    per_cand[cid]["credits"][req] = credit
                    per_cand[cid]["related"].append(
                        {
                            "required": req,
                            "via": best_d2,
                            "depth": 2,
                            "credit": credit,
                        }
                    )
                else:
                    per_cand[cid]["credits"][req] = 0.0
                    per_cand[cid]["missing"].append(req)

            results: dict[str, dict[str, Any]] = {}
            total_reqs = len(req_skills)
            for cid, data in per_cand.items():
                total_credit = sum(data["credits"].values())
                score = round(max(0.0, min(1.0, total_credit / total_reqs)), 4)
                results[cid] = {
                    "score": score,
                    "score_pct": round(score * 100.0, 2),
                    "direct": data["direct"],
                    "related": data["related"],
                    "missing": data["missing"],
                }
            return results
        except Exception as exc:
            logger.warning("Neo4j graph_scores failed: %s", exc)
            return None

    def sync_all_from_mongo(self) -> dict[str, int] | None:
        """Batch synchronize all candidates and job offers from MongoDB into Neo4j."""
        if not self.ensure_schema():
            return None

        cand_count = 0
        job_count = 0
        try:
            for cand in candidates_collection.find():
                cid = str(cand["_id"])
                if self.upsert_candidate(cid, cand.get("skills") or [], roles=cand.get("experience") or []):
                    cand_count += 1

            for job in job_offers_collection.find():
                jid = str(job["_id"])
                if self.upsert_job(jid, job.get("required_skills") or []):
                    job_count += 1

            logger.info("Synced %d candidates and %d job offers to Neo4j.", cand_count, job_count)
            return {"candidates": cand_count, "jobs": job_count}
        except Exception as exc:
            logger.warning("Neo4j sync_all_from_mongo failed: %s", exc)
            return None

    def get_stats(self) -> dict[str, Any]:
        """Return Neo4j health and node/relationship counts without raising."""
        enabled = self.is_enabled()
        if not enabled:
            return {"enabled": False, "reachable": False}

        driver = self._get_driver()
        if driver is None:
            return {"enabled": True, "reachable": False}

        try:
            driver.verify_connectivity()
            with driver.session() as session:
                rec = session.run(
                    """
                    RETURN
                      count { (:Candidate) } AS candidates,
                      count { (:Skill) } AS skills,
                      count { (:JobOffer) } AS jobs,
                      count { ()-[:HAS_SKILL]->() } AS has_skill_edges,
                      count { ()-[:RELATED_TO]->() } AS related_to_edges
                    """
                ).single()
                return {
                    "enabled": True,
                    "reachable": True,
                    "candidates": int(rec["candidates"]) if rec else 0,
                    "skills": int(rec["skills"]) if rec else 0,
                    "jobs": int(rec["jobs"]) if rec else 0,
                    "has_skill_edges": int(rec["has_skill_edges"]) if rec else 0,
                    "related_to_edges": int(rec["related_to_edges"]) if rec else 0,
                }
        except Exception as exc:
            logger.warning("Neo4j get_stats failed: %s", exc)
            return {"enabled": True, "reachable": False}


graph_service = GraphService()
