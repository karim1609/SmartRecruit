
import logging
import os
import shutil
import uuid
from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from app.core.dependencies import require_role
from app.database.connection import candidates_collection
from app.services.cv_extraction_service import (
    CorruptedDocumentError,
    DocumentExtractionError,
    EmptyDocumentError,
    FileSizeExceededError,
    NoExtractableTextError,
    PasswordProtectedError,
    UnsupportedFormatError,
)
from app.services.cv_service import cv_service

logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/candidates",
    tags=["Candidates"]
)


# -------------------------
# Response / Update schemas
# -------------------------

class CandidateUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(
        default=None,
        min_length=2,
        max_length=150
    )

    phone: str | None = None
    location: str | None = None

    skills: list[str] | None = None

    education: list[dict] | None = None

    experience: list[dict] | None = None


# -------------------------
# Get candidate profile
# -------------------------

@router.get("/me")
def get_candidate_profile(
    current_user: dict = Depends(require_role("candidate"))
):

    candidate = candidates_collection.find_one({
        "user_id": current_user["id"]
    })

    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate profile not found"
        )

    return {
        "id": str(candidate["_id"]),
        "user_id": candidate["user_id"],
        "full_name": candidate["full_name"],
        "phone": candidate.get("phone"),
        "location": candidate.get("location"),
        "skills": candidate.get("skills", []),
        "education": candidate.get("education", []),
        "experience": candidate.get("experience", []),
        "cv_filename": candidate.get("cv_filename"),
        "created_at": candidate["created_at"],
        "updated_at": candidate["updated_at"]
    }


# -------------------------
# Update candidate profile
# -------------------------

@router.patch("/me")
def update_candidate_profile(
    data: CandidateUpdate,
    current_user: dict = Depends(require_role("candidate"))
):

    update_data = data.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided for update"
        )

    update_data["updated_at"] = datetime.now(timezone.utc)

    result = candidates_collection.update_one(
        {"user_id": current_user["id"]},
        {"$set": update_data}
    )

    if result.matched_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate profile not found"
        )

    updated_candidate = candidates_collection.find_one({
        "user_id": current_user["id"]
    })

    return {
        "message": "Candidate profile updated successfully",
        "candidate": {
            "id": str(updated_candidate["_id"]),
            "user_id": updated_candidate["user_id"],
            "full_name": updated_candidate["full_name"],
            "phone": updated_candidate.get("phone"),
            "location": updated_candidate.get("location"),
            "skills": updated_candidate.get("skills", []),
            "education": updated_candidate.get("education", []),
            "experience": updated_candidate.get("experience", []),
            "cv_filename": updated_candidate.get("cv_filename"),
            "updated_at": updated_candidate["updated_at"]
        }
    }


# -------------------------
# Candidate CV Management
# -------------------------

CV_UPLOAD_DIR = os.path.join(os.getcwd(), "uploads", "cvs")


@router.post("/me/cv")
async def upload_candidate_cv(
    file: UploadFile = File(...),
    current_user: dict = Depends(require_role("candidate"))
):
    candidate = candidates_collection.find_one({
        "user_id": current_user["id"]
    })

    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate profile not found"
        )

    try:
        result = await cv_service.process_and_save_candidate_cv(
            candidate_id=candidate["_id"],
            file=file,
            original_filename=file.filename,
        )
        return {
            "message": "CV uploaded and processed successfully",
            "cv_filename": result["cv_filename"],
            "parsed_skills": result["parsed_skills"],
            "years_of_experience": result["years_of_experience"],
            "qdrant_indexed": result["qdrant_indexed"],
        }
    except (
        UnsupportedFormatError,
        FileSizeExceededError,
        CorruptedDocumentError,
        EmptyDocumentError,
        PasswordProtectedError,
        NoExtractableTextError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc)
        )
    except Exception as exc:
        logger.error("CV processing error for candidate %s: %s", candidate["_id"], exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process CV: {str(exc)}"
        )


@router.get("/me/cv")
def get_candidate_cv(
    current_user: dict = Depends(require_role("candidate"))
):
    candidate = candidates_collection.find_one({
        "user_id": current_user["id"]
    })

    if not candidate or not candidate.get("cv_path") or not os.path.exists(candidate["cv_path"]):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="CV file not found"
        )

    cv_filename = candidate.get("cv_filename", "resume.pdf")
    media_type = "application/pdf" if cv_filename.lower().endswith(".pdf") else "application/octet-stream"

    return FileResponse(
        path=candidate["cv_path"],
        filename=cv_filename,
        media_type=media_type
    )


@router.get("/{candidate_id}/cv")
def get_candidate_cv_by_id(
    candidate_id: str,
    current_user: dict = Depends(require_role("recruiter", "admin")),
):
    """Allow recruiters and admins to download a candidate's CV from matching or search."""
    try:
        cand_oid = ObjectId(candidate_id)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid candidate ID"
        )

    candidate = candidates_collection.find_one({"_id": cand_oid})
    if not candidate or not candidate.get("cv_path") or not os.path.exists(candidate["cv_path"]):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="CV file not found"
        )

    cv_filename = candidate.get("cv_filename", "resume.pdf")
    media_type = "application/pdf" if cv_filename.lower().endswith(".pdf") else "application/octet-stream"

    return FileResponse(
        path=candidate["cv_path"],
        filename=cv_filename,
        media_type=media_type,
    )


@router.delete("/me/cv", status_code=status.HTTP_204_NO_CONTENT)
async def delete_candidate_cv(
    current_user: dict = Depends(require_role("candidate"))
):
    candidate = candidates_collection.find_one({
        "user_id": current_user["id"]
    })
    if candidate:
        await cv_service.delete_candidate_cv(candidate["_id"])

    return None
