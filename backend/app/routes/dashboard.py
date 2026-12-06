
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status

from app.database.connection import (
    users_collection,
    candidates_collection,
    recruiters_collection,
    companies_collection,
    company_members_collection,
    job_offers_collection,
    applications_collection
)
from app.core.dependencies import get_current_user


router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"]
)


# ==========================================
# CANDIDATE DASHBOARD
# ==========================================

def get_candidate_dashboard(user_id: str):

    candidate = candidates_collection.find_one({
        "user_id": user_id
    })

    if not candidate:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Candidate profile not found"
        )

    candidate_id = str(candidate["_id"])

    total_applications = applications_collection.count_documents({
        "candidate_id": candidate_id
    })

    pending_applications = applications_collection.count_documents({
        "candidate_id": candidate_id,
        "status": "pending"
    })

    reviewing_applications = applications_collection.count_documents({
        "candidate_id": candidate_id,
        "status": {"$in": ["reviewing", "under_review"]}
    })

    accepted_applications = applications_collection.count_documents({
        "candidate_id": candidate_id,
        "status": "accepted"
    })

    rejected_applications = applications_collection.count_documents({
        "candidate_id": candidate_id,
        "status": {"$in": ["rejected", "declined"]}
    })

    recent_applications = list(
        applications_collection.find({
            "candidate_id": candidate_id
        }).sort("applied_at", -1).limit(6)
    )

    # Hydrate job titles and companies
    job_oids = []
    for app in recent_applications:
        jid = app.get("job_offer_id")
        if jid:
            try:
                job_oids.append(ObjectId(jid))
            except Exception:
                pass

    jobs_map = {}
    comp_oids = []
    if job_oids:
        jobs = list(job_offers_collection.find({"_id": {"$in": job_oids}}))
        for j in jobs:
            jobs_map[str(j["_id"])] = j
            cid = j.get("company_id")
            if cid:
                try:
                    comp_oids.append(ObjectId(cid))
                except Exception:
                    pass

    comps_map = {}
    if comp_oids:
        comps = list(companies_collection.find({"_id": {"$in": comp_oids}}))
        comps_map = {str(c["_id"]): c.get("name", "Company") for c in comps}

    hydrated_apps = []
    for app in recent_applications:
        jid = str(app.get("job_offer_id"))
        job = jobs_map.get(jid, {})
        cid = str(job.get("company_id") or "")
        hydrated_apps.append({
            "id": str(app["_id"]),
            "job_offer_id": jid,
            "job_title": job.get("title") or f"Job #{jid[-6:]}",
            "company_name": comps_map.get(cid) or "SmartRecruit Partner",
            "location": job.get("location") or "Remote",
            "status": app.get("status"),
            "applied_at": app.get("applied_at")
        })

    # Recommended jobs based on candidate skills
    cand_skills = [s.lower() for s in candidate.get("skills", [])]
    recommended_jobs = []
    if cand_skills:
        all_open_jobs = list(job_offers_collection.find({"status": "open"}).limit(10))
        for j in all_open_jobs:
            j_skills = [s.lower() for s in (j.get("required_skills") or [])]
            overlap = set(cand_skills).intersection(j_skills)
            if overlap:
                cid = str(j.get("company_id") or "")
                recommended_jobs.append({
                    "id": str(j["_id"]),
                    "title": j.get("title"),
                    "location": j.get("location"),
                    "min_experience": j.get("min_experience", 0),
                    "matched_skills_count": len(overlap),
                    "required_skills": j.get("required_skills", []),
                })
        recommended_jobs.sort(key=lambda x: x["matched_skills_count"], reverse=True)
        recommended_jobs = recommended_jobs[:4]

    # Profile completion score
    checks = [
        bool(candidate.get("full_name")),
        bool(candidate.get("phone")),
        bool(candidate.get("location")),
        len(candidate.get("skills", [])) > 0,
        len(candidate.get("experience", [])) > 0,
        len(candidate.get("education", [])) > 0,
        bool(candidate.get("cv_filename")),
    ]
    completion_rate = round((sum(1 for c in checks if c) / len(checks)) * 100)

    return {
        "role": "candidate",
        "profile": {
            "full_name": candidate.get("full_name"),
            "location": candidate.get("location"),
            "skills": candidate.get("skills", []),
            "cv_filename": candidate.get("cv_filename"),
            "completion_rate": completion_rate,
        },
        "statistics": {
            "total_applications": total_applications,
            "pending": pending_applications,
            "reviewing": reviewing_applications,
            "accepted": accepted_applications,
            "rejected": rejected_applications
        },
        "recent_applications": hydrated_apps,
        "recommended_jobs": recommended_jobs,
    }


# ==========================================
# RECRUITER DASHBOARD
# ==========================================

def get_recruiter_dashboard(user_id: str):

    recruiter = recruiters_collection.find_one({
        "user_id": user_id
    })

    if not recruiter:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recruiter profile not found"
        )

    # Find companies where this recruiter is a member
    memberships = list(
        company_members_collection.find({
            "recruiter_id": user_id
        })
    )

    company_ids = [
        membership["company_id"]
        for membership in memberships
    ]

    # Find jobs created by this recruiter OR belonging to their companies
    jobs_query = {
        "$or": [
            {"created_by": user_id},
            {"company_id": {"$in": company_ids}}
        ]
    }

    # If recruiter has no specific jobs yet, fall back to global view or all active jobs
    total_jobs_for_rec = job_offers_collection.count_documents(jobs_query)
    effective_query = jobs_query if total_jobs_for_rec > 0 else {}

    total_jobs = job_offers_collection.count_documents(effective_query)
    open_jobs = job_offers_collection.count_documents({**effective_query, "status": "open"})
    closed_jobs = job_offers_collection.count_documents({**effective_query, "status": "closed"})

    job_ids = [
        str(job["_id"])
        for job in job_offers_collection.find(effective_query, {"_id": 1})
    ]

    total_applications = applications_collection.count_documents({
        "job_offer_id": {"$in": job_ids}
    })

    pending_applications = applications_collection.count_documents({
        "job_offer_id": {"$in": job_ids},
        "status": "pending"
    })

    reviewing_applications = applications_collection.count_documents({
        "job_offer_id": {"$in": job_ids},
        "status": {"$in": ["reviewing", "under_review"]}
    })

    accepted_applications = applications_collection.count_documents({
        "job_offer_id": {"$in": job_ids},
        "status": "accepted"
    })

    rejected_applications = applications_collection.count_documents({
        "job_offer_id": {"$in": job_ids},
        "status": {"$in": ["rejected", "declined"]}
    })

    recent_jobs_raw = list(
        job_offers_collection.find(
            effective_query
        ).sort("created_at", -1).limit(5)
    )

    recent_jobs = []
    for job in recent_jobs_raw:
        jid = str(job["_id"])
        app_count = applications_collection.count_documents({"job_offer_id": jid})
        recent_jobs.append({
            "id": jid,
            "title": job.get("title"),
            "status": job.get("status"),
            "location": job.get("location"),
            "required_skills": job.get("required_skills", []),
            "applications_count": app_count,
            "created_at": job.get("created_at")
        })

    # Recent applications received
    recent_apps_raw = list(
        applications_collection.find(
            {"job_offer_id": {"$in": job_ids}} if job_ids else {}
        ).sort("applied_at", -1).limit(6)
    )

    # Hydrate recent apps
    cand_oids = []
    job_oids = []
    for a in recent_apps_raw:
        if a.get("candidate_id"):
            try:
                cand_oids.append(ObjectId(a["candidate_id"]))
            except Exception:
                pass
        if a.get("job_offer_id"):
            try:
                job_oids.append(ObjectId(a["job_offer_id"]))
            except Exception:
                pass

    cand_map = {}
    user_oids = []
    if cand_oids:
        cands = list(candidates_collection.find({"_id": {"$in": cand_oids}}))
        for c in cands:
            cand_map[str(c["_id"])] = c
            if c.get("user_id"):
                try:
                    user_oids.append(ObjectId(c["user_id"]))
                except Exception:
                    pass

    user_map = {}
    if user_oids:
        users = list(users_collection.find({"_id": {"$in": user_oids}}))
        user_map = {str(u["_id"]): u.get("email") for u in users}

    job_title_map = {}
    if job_oids:
        js = list(job_offers_collection.find({"_id": {"$in": job_oids}}))
        job_title_map = {str(j["_id"]): j.get("title") for j in js}

    recent_applications = []
    for a in recent_apps_raw:
        cid = str(a.get("candidate_id") or "")
        jid = str(a.get("job_offer_id") or "")
        cand = cand_map.get(cid, {})
        uid = str(cand.get("user_id") or "")
        recent_applications.append({
            "id": str(a["_id"]),
            "candidate_id": cid,
            "candidate_name": cand.get("full_name") or f"Applicant #{cid[-4:]}",
            "candidate_email": user_map.get(uid) or cand.get("email") or "",
            "job_title": job_title_map.get(jid) or f"Job #{jid[-4:]}",
            "status": a.get("status"),
            "applied_at": a.get("applied_at"),
            "cv_filename": a.get("cv_filename") or cand.get("cv_filename"),
        })

    total_candidates_pool = candidates_collection.count_documents({})
    indexed_vectors_count = candidates_collection.count_documents({"embedding_id": {"$ne": None}})

    return {
        "role": "recruiter",
        "profile": {
            "full_name": recruiter.get("full_name"),
            "job_title": recruiter.get("job_title") or "Talent Acquisition"
        },
        "statistics": {
            "total_jobs": total_jobs,
            "open_jobs": open_jobs,
            "closed_jobs": closed_jobs,
            "total_applications": total_applications,
            "pending_applications": pending_applications,
            "reviewing_applications": reviewing_applications,
            "accepted_applications": accepted_applications,
            "rejected_applications": rejected_applications,
            "total_candidates_pool": total_candidates_pool,
            "indexed_vectors_count": indexed_vectors_count,
        },
        "recent_jobs": recent_jobs,
        "recent_applications": recent_applications,
    }


# ==========================================
# ADMIN DASHBOARD
# ==========================================

def get_admin_dashboard():

    total_users = users_collection.count_documents({})
    active_users = users_collection.count_documents({
        "is_active": True
    })

    total_candidates = candidates_collection.count_documents({})
    total_recruiters = recruiters_collection.count_documents({})

    total_companies = companies_collection.count_documents({})
    total_jobs = job_offers_collection.count_documents({})

    open_jobs = job_offers_collection.count_documents({
        "status": "open"
    })

    total_applications = applications_collection.count_documents({})

    pending_applications = applications_collection.count_documents({
        "status": "pending"
    })

    accepted_applications = applications_collection.count_documents({
        "status": "accepted"
    })

    rejected_applications = applications_collection.count_documents({
        "status": {"$in": ["rejected", "declined"]}
    })

    recent_users = list(
        users_collection.find(
            {},
            {"hashed_password": 0}
        ).sort("created_at", -1).limit(6)
    )

    indexed_candidates = candidates_collection.count_documents({"embedding_id": {"$ne": None}})

    from app.services.graph_service import graph_service
    neo4j_stats = graph_service.get_stats()

    return {
        "role": "admin",
        "neo4j": neo4j_stats,
        "statistics": {
            "total_users": total_users,
            "active_users": active_users,
            "total_candidates": total_candidates,
            "total_recruiters": total_recruiters,
            "total_companies": total_companies,
            "total_jobs": total_jobs,
            "open_jobs": open_jobs,
            "total_applications": total_applications,
            "pending_applications": pending_applications,
            "accepted_applications": accepted_applications,
            "rejected_applications": rejected_applications,
            "indexed_vectors": indexed_candidates,
        },
        "recent_users": [
            {
                "id": str(user["_id"]),
                "name": user.get("full_name") or user.get("email", "").split("@")[0],
                "email": user.get("email"),
                "role": user.get("role"),
                "is_verified": user.get("is_verified", False),
                "created_at": user.get("created_at")
            }
            for user in recent_users
        ]
    }


# ==========================================
# MAIN DASHBOARD ENDPOINT
# ==========================================

@router.get("/")
def get_dashboard(
    current_user: dict = Depends(get_current_user)
):

    user_id = current_user["id"]
    role = current_user["role"]

    if role == "candidate":
        return get_candidate_dashboard(user_id)

    elif role == "recruiter":
        return get_recruiter_dashboard(user_id)

    elif role == "admin":
        return get_admin_dashboard()

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Unsupported user role"
    )
