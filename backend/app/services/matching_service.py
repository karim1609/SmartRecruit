"""
Candidate & Job Matching Service for SmartRecruit.

Performs semantic vector matching using Qdrant and Sentence Transformers,
hydrates candidate profiles from MongoDB, computes multidimensional ranking scores
(semantic similarity, skills overlap, experience relevance), and caches results in Redis.
"""

import logging
from typing import Any, Mapping

from bson import ObjectId
from qdrant_client.http import models as qmodels

from app.core.config import settings
from app.database.connection import candidates_collection, job_offers_collection, users_collection
from app.database.qdrant import get_qdrant_client, initialize_qdrant_collection
from app.services.cache_service import cache_service
from app.services.embedding_service import EmbeddingService, embedding_service
from app.services.graph_service import graph_service

logger = logging.getLogger(__name__)


class MatchingServiceError(Exception):
    """Base exception for matching service errors."""
    pass


class MatchingService:
    """Service finding and ranking candidate profiles for recruiter job offers."""

    def __init__(
        self,
        embed_svc: EmbeddingService | None = None,
        weight_semantic: float | None = None,
        weight_skills: float | None = None,
        weight_experience: float | None = None,
        graph_weight_semantic: float | None = None,
        graph_weight_skills: float | None = None,
        graph_weight_experience: float | None = None,
        graph_weight_graph: float | None = None,
    ):
        self.embedding_service = embed_svc or embedding_service
        self.weight_semantic = weight_semantic if weight_semantic is not None else getattr(settings, "MATCHING_WEIGHT_SEMANTIC", 0.50)
        self.weight_skills = weight_skills if weight_skills is not None else getattr(settings, "MATCHING_WEIGHT_SKILLS", 0.30)
        self.weight_experience = weight_experience if weight_experience is not None else getattr(settings, "MATCHING_WEIGHT_EXPERIENCE", 0.20)

        self.graph_weight_semantic = graph_weight_semantic if graph_weight_semantic is not None else getattr(settings, "GRAPH_WEIGHT_SEMANTIC", 0.40)
        self.graph_weight_skills = graph_weight_skills if graph_weight_skills is not None else getattr(settings, "GRAPH_WEIGHT_SKILLS", 0.25)
        self.graph_weight_experience = graph_weight_experience if graph_weight_experience is not None else getattr(settings, "GRAPH_WEIGHT_EXPERIENCE", 0.15)
        self.graph_weight_graph = graph_weight_graph if graph_weight_graph is not None else getattr(settings, "GRAPH_WEIGHT_GRAPH", 0.20)

        graph_sum = (
            self.graph_weight_semantic
            + self.graph_weight_skills
            + self.graph_weight_experience
            + self.graph_weight_graph
        )
        if abs(graph_sum - 1.0) > 1e-6:
            raise ValueError(f"Graph matching weights must sum to 1.0 (got {graph_sum:.6f}).")

    def match_candidates_for_job(
        self,
        job: Mapping[str, Any],
        top_k: int = 5,
        use_cache: bool = True,
    ) -> list[dict[str, Any]]:
        """
        Find and rank the top matching candidates for a job offer.

        :param job: Job offer dictionary or model dump.
        :param top_k: Maximum number of ranked candidates to return.
        :param use_cache: Whether to read/write through Redis cache.
        :return: List of candidate match objects sorted by overall_score descending.
        """
        job_id = str(job.get("_id") or job.get("id") or "transient")
        graph_flag = 1 if graph_service.is_enabled() else 0
        cache_key = f"matching:job:{job_id}:top:{top_k}:g{graph_flag}"

        # 1. Check Redis cache
        if use_cache and job_id != "transient":
            cached_result = cache_service.get(cache_key)
            if cached_result is not None and isinstance(cached_result, list):
                logger.debug("Returning cached matching results for job %s", job_id)
                return cached_result

        # 2. Generate job embedding vector
        job_vector = self.embedding_service.generate_job_embedding(job)

        # 3. Retrieve similar candidate vectors from Qdrant
        collection_name = getattr(settings, "QDRANT_COLLECTION", "candidates")
        qdrant_points: list[Any] = []
        try:
            initialize_qdrant_collection()
            qdrant = get_qdrant_client()

            # Retrieve extra candidates from Qdrant to allow for eligibility filtering
            search_limit = max(top_k * 3, 20)

            # Query Qdrant
            if hasattr(qdrant, "query_points"):
                response = qdrant.query_points(
                    collection_name=collection_name,
                    query=job_vector,
                    limit=search_limit,
                    with_payload=True,
                )
                qdrant_points = response.points
            else:
                qdrant_points = qdrant.search(
                    collection_name=collection_name,
                    query_vector=job_vector,
                    limit=search_limit,
                    with_payload=True,
                )
        except Exception as exc:
            logger.warning(
                "Qdrant vector search failed (%s); falling back to direct database skill matching.",
                exc,
            )
            return self._fallback_database_matching(job, top_k)

        if not qdrant_points:
            # Check if Qdrant collection is empty and needs auto-indexing
            try:
                coll_info = qdrant.get_collection(collection_name)
                if coll_info.points_count == 0:
                    from app.services.cv_service import cv_service
                    logger.info("Qdrant collection '%s' is empty. Auto-indexing candidates from MongoDB...", collection_name)
                    cv_service.sync_and_index_all_candidates()
                    # Retry search
                    if hasattr(qdrant, "query_points"):
                        response = qdrant.query_points(
                            collection_name=collection_name,
                            query=job_vector,
                            limit=search_limit,
                            with_payload=True,
                        )
                        qdrant_points = response.points
                    else:
                        qdrant_points = qdrant.search(
                            collection_name=collection_name,
                            query_vector=job_vector,
                            limit=search_limit,
                            with_payload=True,
                        )
            except Exception as e:
                logger.warning("Auto-syncing Qdrant collection failed: %s", e)

        if not qdrant_points:
            logger.info("No candidate vectors found in Qdrant; falling back to direct database skill matching.")
            return self._fallback_database_matching(job, top_k)

        # 4. Extract candidate IDs and similarity scores from Qdrant points
        vector_matches: dict[str, float] = {}
        candidate_oids: list[ObjectId] = []

        for pt in qdrant_points:
            payload = getattr(pt, "payload", {}) or {}
            cand_id_str = payload.get("candidate_id")
            if not cand_id_str:
                continue

            # Convert cosine score (-1..1) to normalized 0..1 scale
            raw_score = float(getattr(pt, "score", 0.0))
            normalized_score = max(0.0, min(1.0, (raw_score + 1.0) / 2.0 if raw_score < 0 else raw_score))
            vector_matches[cand_id_str] = round(normalized_score, 4)

            try:
                candidate_oids.append(ObjectId(cand_id_str))
            except Exception:
                continue

        # 5. Hydrate candidate profiles from MongoDB
        db_candidates = list(candidates_collection.find({"_id": {"$in": candidate_oids}}))
        cand_map = {str(c["_id"]): c for c in db_candidates}

        # Hydrate user emails
        user_oids = []
        for c in db_candidates:
            uid = c.get("user_id")
            if uid:
                try:
                    user_oids.append(ObjectId(uid))
                except Exception:
                    pass
        user_map: dict[str, str] = {}
        if user_oids:
            users = list(users_collection.find({"_id": {"$in": user_oids}}))
            user_map = {str(u["_id"]): u.get("email", "") for u in users}

        # 6. Compute scores and eligibility
        results: list[dict[str, Any]] = []
        required_skills = [s.strip().lower() for s in (job.get("required_skills") or []) if s.strip()]
        min_experience = float(job.get("min_experience") or 0.0)
        job_location = (job.get("location") or "").strip().lower()

        # Optional Neo4j skill graph lookup (one Cypher query for all hydrated candidates)
        hydrated_cids = [str(c["_id"]) for c in db_candidates]
        graph_results = (
            graph_service.graph_scores(required_skills, hydrated_cids)
            if graph_service.is_enabled() and required_skills and hydrated_cids
            else None
        )
        use_composite_4 = graph_results is not None
        scoring_mode = "composite_4" if use_composite_4 else "composite_3"

        for cand_id_str, sim_score in vector_matches.items():
            candidate = cand_map.get(cand_id_str)
            if not candidate:
                continue

            cand_skills = [s.strip().lower() for s in (candidate.get("skills") or []) if s.strip()]
            cand_location = (candidate.get("location") or "").strip().lower()

            # Calculate total experience
            cand_exp_years = self._calculate_candidate_experience(candidate)

            # A. Skills compatibility score
            skills_score, matched_skills, missing_skills = self._evaluate_skills(
                cand_skills, required_skills
            )

            # B. Experience relevance score
            exp_score = self._evaluate_experience(cand_exp_years, min_experience)

            # C. Location compatibility
            location_match = (
                not job_location
                or "remote" in job_location
                or "télétravail" in job_location
                or job_location in cand_location
                or cand_location in job_location
            )

            # D. Optional Graph Score & Overall composite score
            cand_graph = graph_results.get(cand_id_str) if use_composite_4 and graph_results else None
            graph_score = cand_graph["score"] if cand_graph is not None else None
            related_skills = cand_graph.get("related", []) if cand_graph is not None else []

            if use_composite_4 and graph_score is not None:
                overall = (
                    (self.graph_weight_semantic * sim_score)
                    + (self.graph_weight_skills * skills_score)
                    + (self.graph_weight_experience * exp_score)
                    + (self.graph_weight_graph * graph_score)
                )
            else:
                overall = (
                    (self.weight_semantic * sim_score)
                    + (self.weight_skills * skills_score)
                    + (self.weight_experience * exp_score)
                )
            overall_score = round(max(0.0, min(1.0, overall)), 4)

            # E. Eligibility evaluation
            is_eligible = True
            eligibility_notes: list[str] = []

            if min_experience > 0 and cand_exp_years < min_experience:
                is_eligible = False
                eligibility_notes.append(
                    f"Requires {min_experience:.0f} yrs experience (candidate has {cand_exp_years:.1f} yrs)"
                )

            if required_skills and len(matched_skills) == 0 and not related_skills:
                is_eligible = False
                eligibility_notes.append("None of the required skills matched")

            # Explanation
            explanation = self._build_explanation(
                overall_score,
                sim_score,
                matched_skills,
                required_skills,
                cand_exp_years,
                min_experience,
                is_eligible,
                related_skills=related_skills,
            )

            cand_user_id = str(candidate.get("user_id") or "")
            cand_email = user_map.get(cand_user_id) or candidate.get("email") or ""
            full_name = candidate.get("full_name") or "Candidate"

            match_item = {
                "candidate_id": str(candidate["_id"]),
                "user_id": cand_user_id,
                "full_name": full_name,
                "candidate_name": full_name,
                "email": cand_email,
                "candidate_email": cand_email,
                "phone": candidate.get("phone"),
                "location": candidate.get("location"),
                "score": overall_score,
                "overall_score": overall_score,
                "semantic_similarity": sim_score,
                "skills_compatibility": skills_score,
                "experience_relevance": exp_score,
                "graph_score": graph_score,
                "related_skills": related_skills,
                "scoring_mode": scoring_mode,
                "matched_skills": [s.title() for s in matched_skills],
                "missing_skills": [s.title() for s in missing_skills],
                "candidate_skills": candidate.get("skills", []),
                "years_of_experience": cand_exp_years,
                "education": candidate.get("education", []),
                "experience": candidate.get("experience", []),
                "location_match": location_match,
                "is_eligible": is_eligible,
                "eligibility_notes": eligibility_notes,
                "explanation": explanation,
                "cv_filename": candidate.get("cv_filename"),
            }
            results.append(match_item)

        # 7. Sort by overall_score descending
        results.sort(key=lambda r: r["overall_score"], reverse=True)
        top_results = results[:top_k]

        # 8. Cache in Redis (skip caching degraded composite_3 under :g1 if Neo4j was temporarily down)
        should_cache = (
            use_cache
            and job_id != "transient"
            and top_results
            and not (graph_flag == 1 and not use_composite_4 and bool(required_skills))
        )
        if should_cache:
            cache_service.set(cache_key, top_results)

        return top_results

    # --------------------------------------------------------------------------
    # SCORING & EVALUATION HELPERS
    # --------------------------------------------------------------------------

    def _evaluate_skills(
        self, candidate_skills: list[str], required_skills: list[str]
    ) -> tuple[float, list[str], list[str]]:
        """Compute skill compatibility score and find matched/missing skills."""
        if not required_skills:
            return 1.0, candidate_skills, []

        cand_set = set(candidate_skills)
        matched: list[str] = []
        missing: list[str] = []

        for req in required_skills:
            # Check exact or substring match
            found = any(req == c or req in c or c in req for c in cand_set)
            if found:
                matched.append(req)
            else:
                missing.append(req)

        score = len(matched) / len(required_skills)
        return round(score, 4), matched, missing

    def _evaluate_experience(self, cand_years: float, required_years: float) -> float:
        """Evaluate candidate experience relevance against job requirements."""
        if required_years <= 0:
            return 1.0
        ratio = cand_years / required_years
        return round(min(1.0, max(0.0, ratio)), 4)

    def _calculate_candidate_experience(self, candidate: Mapping[str, Any]) -> float:
        """Derive total candidate experience in years from experience items."""
        exp_list = candidate.get("experience") or []
        total = 0.0
        for exp in exp_list:
            if isinstance(exp, Mapping):
                total += float(exp.get("years") or 0.0)
        return round(total, 1)

    def _build_explanation(
        self,
        overall: float,
        sem_score: float,
        matched_skills: list[str],
        required_skills: list[str],
        cand_exp: float,
        min_exp: float,
        is_eligible: bool,
        related_skills: list[dict[str, Any]] | None = None,
    ) -> str:
        """Construct a clear, transparent explanation for recruiter evaluation."""
        parts: list[str] = []
        if overall >= 0.80:
            parts.append("High overall match.")
        elif overall >= 0.60:
            parts.append("Moderate overall match.")
        else:
            parts.append("Low overall match.")

        if required_skills:
            parts.append(f"Matched {len(matched_skills)}/{len(required_skills)} required skills.")
        else:
            parts.append("No specific skills required.")

        if related_skills:
            rel_notes = [
                f"{str(rel.get('required', '')).title()} partially covered via {str(rel.get('via', '')).title()}"
                for rel in related_skills[:3]
                if rel.get("required") and rel.get("via")
            ]
            if rel_notes:
                parts.append(f"Skill graph credit: {'; '.join(rel_notes)}.")

        if min_exp > 0:
            parts.append(f"Candidate has {cand_exp:.1f} years of experience vs {min_exp:.0f} required.")

        if not is_eligible:
            parts.append("Candidate does not satisfy all minimum eligibility constraints.")

        return " ".join(parts)

    def _fallback_database_matching(
        self, job: Mapping[str, Any], top_k: int
    ) -> list[dict[str, Any]]:
        """Fallback keyword/skill matching directly from MongoDB if Qdrant is unavailable or unindexed."""
        required = [s.strip().lower() for s in (job.get("required_skills") or []) if s.strip()]
        candidates = list(candidates_collection.find().limit(100))

        # Hydrate user emails
        user_oids = []
        for c in candidates:
            uid = c.get("user_id")
            if uid:
                try:
                    user_oids.append(ObjectId(uid))
                except Exception:
                    pass
        user_map: dict[str, str] = {}
        if user_oids:
            users = list(users_collection.find({"_id": {"$in": user_oids}}))
            user_map = {str(u["_id"]): u.get("email", "") for u in users}

        matches = []
        for cand in candidates:
            cand_skills = [s.strip().lower() for s in (cand.get("skills") or []) if s.strip()]
            score, matched, missing = self._evaluate_skills(cand_skills, required)
            # Only include candidates who have some skills or positive score
            if required and len(matched) == 0:
                continue

            cand_user_id = str(cand.get("user_id") or "")
            cand_email = user_map.get(cand_user_id) or cand.get("email") or ""
            full_name = cand.get("full_name") or "Candidate"

            matches.append({
                "candidate_id": str(cand["_id"]),
                "user_id": cand_user_id,
                "full_name": full_name,
                "candidate_name": full_name,
                "email": cand_email,
                "candidate_email": cand_email,
                "phone": cand.get("phone"),
                "location": cand.get("location"),
                "score": score,
                "overall_score": score,
                "semantic_similarity": score,
                "skills_compatibility": score,
                "experience_relevance": 1.0,
                "graph_score": None,
                "related_skills": [],
                "scoring_mode": "composite_3",
                "matched_skills": [s.title() for s in matched],
                "missing_skills": [s.title() for s in missing],
                "candidate_skills": cand.get("skills", []),
                "years_of_experience": self._calculate_candidate_experience(cand),
                "education": cand.get("education", []),
                "experience": cand.get("experience", []),
                "location_match": True,
                "is_eligible": True,
                "eligibility_notes": [],
                "explanation": f"Matched using database skill compatibility ({len(matched)}/{len(required)} skills matched; fallback mode).",
                "cv_filename": cand.get("cv_filename"),
            })

        matches.sort(key=lambda m: m["overall_score"], reverse=True)
        return matches[:top_k]


# Singleton instance
matching_service = MatchingService()


# Backward-compatible function called by existing route /matching/job/{job_id}
def find_top_candidates_for_job(job: dict, top_k: int = 5) -> list[dict[str, Any]]:
    """Legacy entrypoint forwarding to MatchingService."""
    return matching_service.match_candidates_for_job(job=job, top_k=top_k)
