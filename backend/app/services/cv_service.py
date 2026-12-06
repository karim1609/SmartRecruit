"""
CV Orchestration Service for SmartRecruit.

Coordinates the end-to-end CV processing pipeline:
1. Extraction (DocumentExtractionService)
2. Parsing (CVParsingService)
3. Embedding (EmbeddingService)
4. Persistence (MongoDB candidates_collection)
5. Vector Storage (Qdrant candidates collection)
6. Cache Invalidation (CacheService)
"""

import logging
import os
import shutil
import uuid
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from qdrant_client.http import models as qmodels

from app.core.config import settings
from app.database.connection import candidates_collection
from app.database.neo4j_client import run_neo4j
from app.database.qdrant import get_qdrant_client, initialize_qdrant_collection
from app.services.cache_service import cache_service
from app.services.cv_extraction_service import (
    CVExtractionService,
    DocumentExtractionError,
    cv_extraction_service,
)
from app.services.cv_parsing_service import CVParsingService, cv_parsing_service
from app.services.embedding_service import EmbeddingService, embedding_service
from app.services.graph_service import graph_service

logger = logging.getLogger(__name__)

# Default CV storage directory
CV_UPLOAD_DIR = os.path.join(os.getcwd(), "uploads", "cvs")


class CVServiceError(Exception):
    """Base exception for CV processing errors."""
    pass


class CandidateNotFoundError(CVServiceError):
    """Raised when candidate profile is not found."""
    pass


class CVService:
    """Service orchestrating document extraction, parsing, vector embedding, and persistence."""

    def __init__(
        self,
        extraction_svc: CVExtractionService | None = None,
        parsing_svc: CVParsingService | None = None,
        embedding_svc: EmbeddingService | None = None,
        upload_dir: str | None = None,
    ):
        self.extraction_service = extraction_svc or cv_extraction_service
        self.parsing_service = parsing_svc or cv_parsing_service
        self.embedding_service = embedding_svc or embedding_service
        self.upload_dir = upload_dir or CV_UPLOAD_DIR

    @staticmethod
    def _candidate_uuid(candidate_id: str | ObjectId) -> str:
        """Generate a deterministic RFC 4122 UUID from a MongoDB ObjectId string."""
        return str(uuid.uuid5(uuid.NAMESPACE_OID, str(candidate_id)))

    async def process_and_save_candidate_cv(
        self,
        candidate_id: str | ObjectId,
        file: Any,
        original_filename: str | None = None,
    ) -> dict[str, Any]:
        """
        Execute full CV processing workflow for a candidate:
        1. Verify candidate exists in MongoDB.
        2. Extract raw text from uploaded document.
        3. Parse text into structured resume fields.
        4. Save original file to disk (replaces old file).
        5. Generate semantic embedding vector.
        6. Upsert vector to Qdrant.
        7. Update MongoDB candidate record with file info and parsed fields.
        8. Invalidate matching cache.
        """
        # 1. Fetch candidate
        oid = ObjectId(candidate_id) if isinstance(candidate_id, str) else candidate_id
        candidate = candidates_collection.find_one({"_id": oid})
        if not candidate:
            raise CandidateNotFoundError(f"Candidate '{candidate_id}' not found.")

        # 2. Extract text and metadata
        extraction_result = self.extraction_service.extract(file)
        raw_text = extraction_result["text"]
        doc_meta = extraction_result["metadata"]
        filename = original_filename or doc_meta.get("filename", "cv.pdf")

        # 3. Parse into structured data
        parsed_data = self.parsing_service.parse(raw_text, filename=filename)

        # 4. Save file to permanent storage
        os.makedirs(self.upload_dir, exist_ok=True)
        file_uuid = uuid.uuid4().hex
        safe_name = "".join(c for c in filename if c.isalnum() or c in "._- ")
        saved_filename = f"profile_{str(oid)}_{file_uuid}_{safe_name}"
        saved_path = os.path.join(self.upload_dir, saved_filename)

        # Read bytes from file representation
        if hasattr(file, "file"):
            file.file.seek(0)
            with open(saved_path, "wb") as f_out:
                shutil.copyfileobj(file.file, f_out)
        elif hasattr(file, "read"):
            if hasattr(file, "seek"):
                file.seek(0)
            content = file.read()
            if isinstance(content, str):
                content = content.encode("utf-8")
            with open(saved_path, "wb") as f_out:
                f_out.write(content)
        elif isinstance(file, (str, bytes)):
            if isinstance(file, str) and os.path.isfile(file):
                shutil.copyfile(file, saved_path)
            else:
                data = file.encode("utf-8") if isinstance(file, str) else file
                with open(saved_path, "wb") as f_out:
                    f_out.write(data)
        elif isinstance(file, tuple) and len(file) == 2:
            with open(saved_path, "wb") as f_out:
                f_out.write(bytes(file[1]))

        # Remove previous CV file if it existed
        old_path = candidate.get("cv_path")
        if old_path and os.path.isfile(old_path) and old_path != saved_path:
            try:
                os.remove(old_path)
            except OSError as err:
                logger.warning("Could not remove old CV file '%s': %s", old_path, err)

        # 5. Generate vector embedding
        vector = self.embedding_service.generate_cv_embedding(parsed_data)
        point_id = self._candidate_uuid(oid)

        # 6. Upsert into Qdrant
        qdrant_success = False
        try:
            initialize_qdrant_collection()
            qdrant = get_qdrant_client()
            collection_name = getattr(settings, "QDRANT_COLLECTION", "candidates")

            payload = {
                "candidate_id": str(oid),
                "user_id": str(candidate.get("user_id")),
                "full_name": candidate.get("full_name") or parsed_data["personal_info"].get("full_name"),
                "skills": parsed_data.get("skills", []),
                "location": candidate.get("location") or parsed_data["personal_info"].get("location"),
                "years_of_experience": parsed_data.get("years_of_experience", 0.0),
                "has_cv": True,
                "cv_filename": filename,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }

            qdrant.upsert(
                collection_name=collection_name,
                points=[
                    qmodels.PointStruct(
                        id=point_id,
                        vector=vector,
                        payload=payload,
                    )
                ],
            )
            qdrant_success = True
            logger.info("Upserted vector point %s to Qdrant collection '%s'.", point_id, collection_name)
        except Exception as exc:
            logger.error("Failed to upsert vector to Qdrant for candidate %s: %s", oid, exc)
            # We continue so candidate document is not lost in MongoDB

        # 7. Update MongoDB candidate record
        now = datetime.now(timezone.utc)
        update_fields: dict[str, Any] = {
            "cv_filename": filename,
            "cv_path": saved_path,
            "cv_text": raw_text,
            "embedding_id": point_id if qdrant_success else None,
            "updated_at": now,
        }

        # Update skills to strictly match the newly uploaded CV
        parsed_skills = sorted(list(set(parsed_data.get("skills") or [])))
        update_fields["skills"] = parsed_skills

        # Update contact info if missing on profile
        if not candidate.get("phone") and parsed_data["personal_info"].get("phone"):
            update_fields["phone"] = parsed_data["personal_info"]["phone"]
        if not candidate.get("location") and parsed_data["personal_info"].get("location"):
            update_fields["location"] = parsed_data["personal_info"]["location"]

        # If candidate has no experience or education yet, update with parsed ones
        if not candidate.get("experience") and parsed_data.get("experience"):
            update_fields["experience"] = parsed_data["experience"]
        if not candidate.get("education") and parsed_data.get("education"):
            update_fields["education"] = parsed_data["education"]

        candidates_collection.update_one(
            {"_id": oid},
            {"$set": update_fields},
        )

        # 7b. Sync optional Neo4j skill graph (non-blocking on failure)
        try:
            await run_neo4j(
                graph_service.upsert_candidate,
                str(oid),
                parsed_skills,
                roles=update_fields.get("experience", candidate.get("experience") or []),
            )
        except Exception as exc:
            logger.warning("Non-blocking Neo4j upsert failed for candidate %s: %s", oid, exc)

        # 8. Invalidate matching cache
        cache_service.invalidate_all_matching()

        return {
            "candidate_id": str(oid),
            "cv_filename": filename,
            "cv_path": saved_path,
            "extracted_character_count": doc_meta.get("character_count", len(raw_text)),
            "extracted_word_count": doc_meta.get("word_count", len(raw_text.split())),
            "parsed_skills_count": len(parsed_data.get("skills", [])),
            "parsed_skills": parsed_data.get("skills", []),
            "years_of_experience": parsed_data.get("years_of_experience", 0.0),
            "qdrant_indexed": qdrant_success,
            "point_id": point_id,
        }

    async def delete_candidate_cv(self, candidate_id: str | ObjectId) -> bool:
        """
        Delete candidate CV document, remove Qdrant vector, and clear fields.
        """
        oid = ObjectId(candidate_id) if isinstance(candidate_id, str) else candidate_id
        candidate = candidates_collection.find_one({"_id": oid})
        if not candidate:
            raise CandidateNotFoundError(f"Candidate '{candidate_id}' not found.")

        # 1. Remove file
        cv_path = candidate.get("cv_path")
        if cv_path and os.path.isfile(cv_path):
            try:
                os.remove(cv_path)
            except OSError as err:
                logger.warning("Could not delete file '%s': %s", cv_path, err)

        # 2. Delete point from Qdrant
        point_id = self._candidate_uuid(oid)
        try:
            qdrant = get_qdrant_client()
            collection_name = getattr(settings, "QDRANT_COLLECTION", "candidates")
            qdrant.delete(
                collection_name=collection_name,
                points_selector=qmodels.PointIdsList(points=[point_id]),
            )
            logger.info("Deleted point %s from Qdrant collection '%s'.", point_id, collection_name)
        except Exception as exc:
            logger.warning("Could not delete point %s from Qdrant: %s", point_id, exc)

        # 3. Update MongoDB
        now = datetime.now(timezone.utc)
        candidates_collection.update_one(
            {"_id": oid},
            {"$set": {
                "cv_filename": None,
                "cv_path": None,
                "cv_text": None,
                "skills": [],
                "embedding_id": None,
                "updated_at": now,
            }},
        )

        # 4. Remove from optional Neo4j skill graph (non-blocking)
        try:
            await run_neo4j(graph_service.delete_candidate, str(oid))
        except Exception as exc:
            logger.warning("Non-blocking Neo4j delete failed for candidate %s: %s", oid, exc)

        # 5. Invalidate matching cache
        cache_service.invalidate_all_matching()
        return True

    def sync_and_index_all_candidates(self) -> int:
        """
        Synchronize and index all candidates from MongoDB into Qdrant.
        Ensures existing candidates without embeddings are vectorized and searchable.
        """
        initialize_qdrant_collection()
        qdrant = get_qdrant_client()
        collection_name = getattr(settings, "QDRANT_COLLECTION", "candidates")

        points = []
        indexed_count = 0

        for cand in candidates_collection.find():
            cand_id = cand["_id"]
            point_id = self._candidate_uuid(cand_id)

            cv_path = cand.get("cv_path")
            cv_text = cand.get("cv_text")

            # Extract from disk if available
            if cv_path and os.path.isfile(cv_path) and not cv_text:
                try:
                    ext_res = self.extraction_service.extract(cv_path)
                    cv_text = ext_res.get("text")
                    parsed = self.parsing_service.parse(cv_text, filename=cand.get("cv_filename"))
                    update_data = {"cv_text": cv_text}
                    if not cand.get("skills") and parsed.get("skills"):
                        update_data["skills"] = parsed["skills"]
                        cand["skills"] = parsed["skills"]
                    candidates_collection.update_one({"_id": cand_id}, {"$set": update_data})
                except Exception as e:
                    logger.warning("Could not extract CV for candidate %s: %s", cand_id, e)

            # Generate embedding
            embed_payload = {
                "summary": cand.get("full_name"),
                "skills": cand.get("skills", []),
                "experience": cand.get("experience", []),
                "education": cand.get("education", []),
                "raw_text": cv_text or "",
            }
            vector = self.embedding_service.generate_cv_embedding(embed_payload)

            exp_years = sum(float(e.get("years", 0)) for e in cand.get("experience", []) if isinstance(e, dict))

            payload = {
                "candidate_id": str(cand_id),
                "user_id": str(cand.get("user_id")),
                "full_name": cand.get("full_name"),
                "skills": cand.get("skills", []),
                "location": cand.get("location"),
                "years_of_experience": exp_years,
                "has_cv": bool(cand.get("cv_filename")),
            }

            points.append(qmodels.PointStruct(id=point_id, vector=vector, payload=payload))
            candidates_collection.update_one({"_id": cand_id}, {"$set": {"embedding_id": point_id}})
            indexed_count += 1

        if points:
            qdrant.upsert(collection_name=collection_name, points=points)
            cache_service.invalidate_all_matching()
            logger.info("Successfully indexed %d candidates into Qdrant collection '%s'.", len(points), collection_name)

        if graph_service.is_enabled():
            try:
                graph_service.sync_all_from_mongo()
            except Exception as exc:
                logger.warning("Non-blocking Neo4j sync_all_from_mongo failed: %s", exc)

        return indexed_count


# Singleton instance
cv_service = CVService()
