# 🚀 SmartRecruit — Enterprise AI-Powered Talent Acquisition Platform

<div align="center">

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18-61DAFB.svg?style=for-the-badge&logo=react&logoColor=black)](https://react.dev)
[![TailwindCSS](https://img.shields.io/badge/Tailwind_CSS-3.4-38B2AC.svg?style=for-the-badge&logo=tailwind-css&logoColor=white)](https://tailwindcss.com)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED.svg?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com)
[![Qdrant](https://img.shields.io/badge/Qdrant-Vector_DB-DC2626.svg?style=for-the-badge&logo=qdrant&logoColor=white)](https://qdrant.tech)
[![MongoDB](https://img.shields.io/badge/MongoDB-8.0-47A248.svg?style=for-the-badge&logo=mongodb&logoColor=white)](https://www.mongodb.com)
[![Redis](https://img.shields.io/badge/Redis-7.0-DC382D.svg?style=for-the-badge&logo=redis&logoColor=white)](https://redis.io)
[![Neo4j](https://img.shields.io/badge/Neo4j-5_Optional-008CC1.svg?style=for-the-badge&logo=neo4j&logoColor=white)](https://neo4j.com)
[![Pytest](https://img.shields.io/badge/Pytest-72_Passed-0A9EDC.svg?style=for-the-badge&logo=pytest&logoColor=white)](https://docs.pytest.org)

**SmartRecruit** is an enterprise-grade applicant tracking and intelligent matching platform designed to streamline the end-to-end hiring cycle. Combining multi-tenant recruitment management with modern semantic search vectors, it automatically extracts, parses, embeds, and ranks candidates against job requirements with sub-second latency.

[Key Features](#-key-features) • [System Architecture](#-system-architecture) • [Backend Services Architecture](#-backend-services-architecture) • [AI Matching Engine](#-ai-matching-engine) • [Quickstart (Docker)](#-quickstart-with-docker) • [API Documentation](#-api-documentation) • [Testing](#-testing--quality-assurance)

</div>

---

## 🌟 Key Features

### 🧠 Semantic AI Candidate Matching
- **Automated CV Processing:** Native document extraction for **PDF, DOCX, TXT, and DOC** files using PyMuPDF and text normalizers.
- **Deterministic Bilingual Parsing:** Extracts contact coordinates, experience years, education history, and a rich taxonomy of 100+ technical skills in English and French without LLM hallucination risk.
- **Dense Vector Retrieval:** Real-time 384-dimensional embeddings generated with `sentence-transformers/all-MiniLM-L6-v2` and indexed into **Qdrant**.
- **Multi-Criteria Ranking Algorithm:** Evaluates semantic similarity (50%), required skills overlap (30%), and seniority relevance (20%) with fallback database compatibility mode.

### 👔 Recruiter Suite
- **Interactive Executive Dashboard:** Funnel analytics, conversion rate graphs, and live applicant feeds.
- **Job Offer Lifecycle:** Publish, edit, filter, and close vacancies with required skills, min experience, and locations.
- **Application Review Center:** Filterable pipeline (*Pending*, *Under Review*, *Accepted*, *Declined*), modal applicant inspection, and 1-click CV download.
- **AI Matching Visualizer:** Candidate affinity rankings, score breakdown bars, matched vs. missing skills matrices, and direct email triggers.

### 👤 Candidate Experience
- **Profile Strength Gauge:** Real-time completion progress tracking (CV, skills, education, experience, contact).
- **Curated Recommendations:** Suggested jobs dynamically matched against candidate profile skills.
- **Application Tracking:** Visual status timelines, cover letter updates, and application withdrawal.
- **CV Management:** Instant file upload, automatic parsing preview, and document replacement.

### 🛡️ Enterprise Administration & Security
- **Multi-Role RBAC:** Granular authorization governing `candidate`, `recruiter`, and `admin` scopes.
- **Security First:** Argon2id password hashing, stateless JWT authentication, and secure email verification codes.
- **Infrastructure Health:** Live monitoring of MongoDB, Redis cache hit rates, Qdrant vector counts, and SMTP delivery.

---

## 🏗 System Architecture

SmartRecruit is built on a decoupled, microservices-oriented architecture orchestrated via Docker Compose:

> 📘 **Dedicated Architecture Portal & Interactive Presentation**: Explore the complete [Architecture Engineering Report](docs/architecture/architecture-report.md), [Neo4j Skill Graph Model](docs/architecture/graph-model.md), standalone [Interactive HTML Architecture Presentation](docs/architecture/index.html), and [Mermaid Blueprint Directory](docs/architecture/README.md).

```mermaid
flowchart TD
    Client["Client Browser\n(Desktop & Mobile)"] -->|Port 3000| Nginx["Nginx Reverse Proxy\n(SPA Routing + Static Cache)"]
    
    subgraph Frontend["Frontend Client (React 18 + Vite 6)"]
        UI["Tailwind CSS UI\nRole-Guarded SPA Routes"]
        Axios["Axios Interceptor\nJWT Bearer & 401 Handling"]
    end
    
    Nginx -->|"/auth, /candidates, /matching,\n/job-offers, /applications, ..."| Backend["FastAPI Backend Service\n(Python 3.12 Uvicorn :8000)"]
    Nginx -->|"SPA Routes (/admin, /candidate,\n/recruiter, /login)"| UI
    
    subgraph Services["Backend Service Layer (backend/app/services/)"]
        AuthFlow["AuthService + VerificationService\n+ EmailService"]
        CVFlow["CVService -> DocumentExtractionService\n-> CVParsingService -> EmbeddingService"]
        MatchFlow["MatchingService -> EmbeddingService\n+ CacheService + GraphService"]
    end
    
    Backend --> Services
    
    subgraph Storage["Data, AI & External Infrastructure"]
        MongoDB[("MongoDB 8.0\nPrimary Datastore")]
        Qdrant[("Qdrant Vector DB\n384-d Cosine Embeddings")]
        Redis[("Redis 7.0\nMatching Cache & OTP Lua")]
        Neo4j[("Neo4j 5 (Optional)\nSkill Ontology Graph")]
        Disk[("Uploads Volume\n/app/uploads/cvs/")]
        Mailpit[("Mailpit / SMTP\nTransactional Emails")]
    end
    
    AuthFlow -->|Users & Profiles| MongoDB
    AuthFlow -->|OTP Hash & Cooldown| Redis
    AuthFlow -->|Verification Email| Mailpit
    CVFlow -->|Profile, Skills & Raw Text| MongoDB
    CVFlow -->|UUIDv5 Vectors| Qdrant
    CVFlow -->|HAS_SKILL Sync| Neo4j
    CVFlow -->|Original CV Files| Disk
    CVFlow -->|Invalidate matching:*| Redis
    MatchFlow -->|Check / Store Top-K| Redis
    MatchFlow -->|Cosine Vector Search| Qdrant
    MatchFlow -->|Related Skill Graph Score| Neo4j
    MatchFlow -->|Hydrate Profiles & Fallback| MongoDB
```

---

## 🧩 Backend Services Architecture

All core business logic resides in [`backend/app/services/`](backend/app/services/) and is cleanly decoupled from FastAPI route controllers. This dependency map serves as a complete reference for system and sequence diagrams:

### 1. Service Inventory & Responsibilities

| Service Module | Primary Class / Singleton | Core Responsibilities | Dependencies & Storage Targets |
|---|---|---|---|
| **`auth_service.py`** | `AuthService` (`auth_service`) | Registers users with rollback on failure, creates empty `candidate`/`recruiter` profiles, enforces `is_active` & `is_verified`, verifies email codes, issues HS256 JWT tokens. | MongoDB (`users`, `candidates`, `recruiters`), `verification_service`, `email_service`, `core.security` (Argon2 + PyJWT) |
| **`verification_service.py`** | `VerificationService` (`verification_service`) | Generates cryptographically secure 6-digit OTP codes, HMAC-SHA256 hashes (`SECRET_KEY` + email), enforces resend cooldowns, executes atomic Redis Lua check (`VERIFY_LUA`) with max attempt limits. | Redis (`verify:code:*`, `verify:attempts:*`, `verify:cooldown:*`) |
| **`email_service.py`** | `EmailService` (`email_service`) | Renders HTML templates via Jinja2 (`verification_code.html`, `application_confirmation.html`, `test_email.html`), embeds inline CID logo, sends async multipart emails. | `aiosmtplib` -> SMTP / Mailpit (`:1025`) |
| **`cv_service.py`** | `CVService` (`cv_service`) | **Central CV orchestrator**: executes `process_and_save_candidate_cv` (extract -> parse -> save to disk -> embed -> Qdrant upsert -> MongoDB update with strict skills replacement -> cache invalidation), `delete_candidate_cv`, and startup batch `sync_and_index_all_candidates`. | `DocumentExtractionService`, `CVParsingService`, `EmbeddingService`, `CacheService`, Local Disk (`/app/uploads/cvs/`), Qdrant, MongoDB (`candidates`) |
| **`document_extraction_service.py`** | `DocumentExtractionService` (`document_extraction_service`) | Validates file size (10 MB max), extensions, and magic bytes; extracts and normalizes text from PDF (`PyMuPDF`), DOCX (`python-docx`), TXT (multi-encoding fallback), and DOC (LibreOffice conversion). | Local/uploaded file streams, `PyMuPDF`, `python-docx` |
| **`cv_extraction_service.py`** | `CVExtractionService` (`cv_extraction_service`) | Standardized interface alias re-exporting `DocumentExtractionService` and extraction exceptions. | `document_extraction_service.py` |
| **`cv_parsing_service.py`** | `CVParsingService` (`cv_parsing_service`) | Deterministic bilingual (EN/FR) parser: segments CV sections, extracts contact info, summary, technical/soft skills taxonomy, work experience, education, certifications, languages, projects, and `years_of_experience`. | Pure Python regex & taxonomy dictionaries (`TECHNICAL_SKILLS_TAXONOMY`, `SOFT_SKILLS_LIST`) |
| **`embedding_service.py`** | `EmbeddingService` (`embedding_service`) | Thread-safely lazy-loads `sentence-transformers/all-MiniLM-L6-v2`; formats CV dictionaries (`generate_cv_embedding`) and job offers (`generate_job_embedding`) into L2-normalized **384-d** vectors (8,000-char cap). | `sentence-transformers` (Hugging Face model inference) |
| **`matching_service.py`** | `MatchingService` (`matching_service`) | Runs `match_candidates_for_job`: checks Redis cache (`:g0`/`:g1`) -> encodes job -> searches Qdrant (`candidates` collection, auto-indexing if empty) -> hydrates MongoDB candidates & user emails -> optionally queries `GraphService` -> computes `composite_4` (`0.40/0.25/0.15/0.20`) or `composite_3` (`0.50/0.30/0.20`) -> caches Top-K. Falls back to MongoDB skill matching if Qdrant fails. | `EmbeddingService`, `CacheService`, `GraphService`, Qdrant, MongoDB (`candidates`, `users`), `CVService` (lazy auto-sync) |
| **`graph_service.py`** | `GraphService` (`graph_service`) | Optional Neo4j skill ontology & graph scoring layer: manages uniqueness constraints, seeds `skill_ontology.json`, strictly replaces `HAS_SKILL` / `REQUIRES` relations transactionally, computes single-Cypher depth-0/1/2 scores, and degrades gracefully if disabled or offline. | Neo4j (`neo4j_client.py`), `skill_ontology.json`, MongoDB (`candidates`, `job_offers`) |
| **`cache_service.py`** | `CacheService` (`cache_service`) | Wraps Redis JSON serialization (`CacheJSONEncoder` for dates/sets) with 3600s default TTL and `SCAN`-based wildcard invalidation (`invalidate_job_matching`, `invalidate_all_matching`). Gracefully degrades if Redis is offline. | Redis (`matching:job:{id}:top:{k}:g{0\|1}`) |

### 2. Route-to-Service Wiring

- **Auth Routes (`/auth/*`)** → `auth_service` → `verification_service` + `email_service` + MongoDB
- **Candidate Routes (`/candidates/me/cv`, `DELETE /candidates/me/cv`)** → `cv_service` → extraction + parsing + disk + embedding + Qdrant + MongoDB + Neo4j (`run_neo4j`) + `cache_service`
- **Candidate Skill Sync (`POST /candidates/me/cv/extract-skills`)** → `cv_extraction_service` + `cv_parsing_service` + `embedding_service` + MongoDB + Qdrant + Neo4j (`run_neo4j`) + `cache_service`
- **Job Offer Routes (`/job-offers/*`)** → MongoDB + `graph_service.upsert_job` / `delete_job` + `cache_service.invalidate_job_matching`
- **Matching Routes (`/matching/job/{id}`, `/matching/health`)** → `cache_service` + `matching_service` + `graph_service` → `embedding_service` + Qdrant + MongoDB + Neo4j
- **Admin Graph Resync (`POST /admin/graph/resync`)** → `graph_service.sync_all_from_mongo` (`run_neo4j`) + `cache_service.invalidate_all_matching`
- **Application Routes (`POST /applications/`)** → MongoDB + `BackgroundTasks` → `email_service.send_application_confirmation`

---

## ⚡ The AI Matching Engine

The core matching service evaluates candidates through a multi-dimensional ranking function with two modes:

* **Default 3-Factor Mode (`composite_3`, when `NEO4J_ENABLED=false` or Neo4j is unavailable):**
  $$\text{Overall Score} = 0.50 \cdot S_{\text{cosine}} + 0.30 \cdot S_{\text{skills}} + 0.20 \cdot S_{\text{experience}}$$
* **Hybrid Graph Mode (`composite_4`, when `NEO4J_ENABLED=true`, Neo4j is reachable, and the job defines required skills):**
  $$\text{Overall Score} = 0.40 \cdot S_{\text{cosine}} + 0.25 \cdot S_{\text{skills}} + 0.15 \cdot S_{\text{experience}} + 0.20 \cdot S_{\text{graph}}$$

Where:
- **$S_{\text{cosine}}$**: Normalized cosine similarity between job vector and candidate CV vector retrieved from Qdrant.
- **$S_{\text{skills}}$**: Required-skill coverage ratio (`|matched_skills| / |required_skills|`, matching exact or substring skill names case-insensitively).
- **$S_{\text{experience}}$**: Linear ratio comparing candidate experience years against the required minimum (`min(1.0, candidate_years / min_experience)`).
- **$S_{\text{graph}}$**: Ontology-aware skill graph score computed in one Cypher query (`1.0` direct, `0.6 * weight` depth-1, `0.3` depth-2, `0.0` missing). See [Neo4j Skill Graph Model](docs/architecture/graph-model.md) for full formulas and examples.

```text
[ Uploaded CV (PDF/DOCX/TXT/DOC) ]
           │
           ▼
[ CVService (Orchestrator) ]
   ├──► [ DocumentExtractionService ] ──► Normalized Clean Text
   ├──► [ CVParsingService ]          ──► Skills, Exp Years, Education, Contact
   ├──► [ Disk Volume ]               ──► /app/uploads/cvs/profile_<id>_<uuid>_<name>
   ├──► [ EmbeddingService ]          ──► 384-dimensional Dense Vector
   ├──► [ Qdrant Collection ]         ──► Upsert Point (ID: UUIDv5)
   ├──► [ MongoDB candidates ]        ──► Replace skills + Save parsed metadata
   └──► [ CacheService ]              ──► Invalidate matching:* keys in Redis
           │
           ▼
[ MatchingService ]
   ├──► 1. Check CacheService (Redis HIT/MISS)
   ├──► 2. Generate Job Embedding + Query Qdrant (auto-sync if empty / DB fallback on error)
   └──► 3. Hydrate MongoDB + Rank (50/30/20 + eligibility notes) ──► Cache Top-K in Redis
```

> **High-Availability Fallback:** If Qdrant is temporarily offline or undergoing re-indexing, the engine automatically degrades gracefully to direct MongoDB keyword and skill compatibility scoring without interrupting recruiter workflows.

---

## 🛠 Technology Stack

| Layer | Technologies | Key Highlights |
|---|---|---|
| **Backend API** | Python 3.12, FastAPI, Pydantic v2 | High-throughput asynchronous endpoints, strict typing |
| **Frontend SPA** | React 18, Vite 6, Tailwind CSS | Information-dense B2B SaaS interface, Lucide React, Recharts |
| **Vector Store** | Qdrant v1.15.3 | High-dimensional similarity search, Cosine distance indexing |
| **Embeddings** | Hugging Face Sentence Transformers | `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions) |
| **Primary Database**| MongoDB 8.0 (PyMongo) | Document storage for users, candidates, jobs, applications |
| **Cache & Sessions**| Redis 7.0 (Alpine) | Invalidation-aware matching cache with 1-hour TTL |
| **Document Parser** | PyMuPDF (fitz), python-docx | High-speed PDF/DOCX byte stream parsing and text extraction |
| **Security** | Argon2id, PyJWT, aiosmtplib | Industry-standard password hashing, stateless tokens, 2FA code |
| **Deployment** | Docker, Docker Compose, Nginx | Multi-stage reproducible builds, zero-downtime reloads |

---

## 🚀 Quickstart with Docker

### Prerequisites
- [Docker Engine](https://docs.docker.com/engine/install/) (v24.0+)
- [Docker Compose](https://docs.docker.com/compose/) (v2.20+)

### 1. Clone the repository
```bash
git clone https://github.com/karim1609/SmartRecruit.git
cd SmartRecruit
```

### 2. Configure Environment Variables
Copy the template configuration:
```bash
cp .env.example .env
```
*(The default values in `.env.example` are pre-configured for instant local execution).*

### 3. Launch the Stack
```bash
docker compose up -d
```

### 4. Verify Services
Once initialized, open your browser:
- 🌐 **Web Application:** [http://localhost:3000](http://localhost:3000)
- 📚 **Interactive Swagger API Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
- 📮 **Mailpit Webmail (Email Testing):** [http://localhost:8025](http://localhost:8025)
- 🔍 **Qdrant Vector Dashboard:** [http://localhost:6333/dashboard](http://localhost:6333/dashboard)

---

## 🧪 Seed Realistic Test Data

To test the AI matching engine and applications pipeline with a rich dataset, run the automated seeding script:

```bash
docker exec smartrecruit-backend python scripts/seed_demo_data.py
```

This script automatically:
1. Generates **41 realistic candidate profiles** across Frontend, Backend, DevOps, Data/AI, Mobile, and Security domains.
2. Creates and saves **native PDF CV documents** to `/app/uploads/cvs/`.
3. Passes every CV through extraction, parsing, embedding, and **indexes all 41 points into Qdrant**.
4. Creates **160+ realistic job applications** with diversified statuses (*Pending*, *Reviewing*, *Accepted*, *Rejected*) and custom cover letters.
5. Flushes the Redis matching cache.

---

## 🧪 Testing & Quality Assurance

SmartRecruit includes a comprehensive test suite of **56 automated unit and integration tests** covering all critical business logic and services:

```bash
docker exec smartrecruit-backend pytest tests -v
```

### Test Coverage Highlights:
- **Authentication & Verification (`test_auth_service.py`, `test_verification_service.py`):** User creation, unverified login protection, 6-digit cooldowns, attempt limits, expiration.
- **Document Extraction (`test_document_extraction_service.py`):** Valid PDF/DOCX/TXT extraction, Latin-1 encoding, empty file handling, corrupted file detection, disguised extensions, password-protected PDFs.
- **Bilingual CV Parsing (`test_cv_parsing_service.py`):** English and French resumes, contact normalization, skills taxonomy extraction without hallucinations.
- **Sentence Embeddings (`test_embedding_service.py`):** Vector dimensions (384-d), empty text guards, CV dictionary serialization, semantic proximity validation.
- **Cache Service (`test_cache_service.py`):** Set/Get/Delete operations, wildcard pattern eviction, graceful degradation when Redis is offline.
- **Vector Matching Engine (`test_matching_service.py`):** End-to-end composite ranking, cache hits, and Qdrant outage database fallback.

---

## 📡 API Documentation

FastAPI provides self-documenting interactive API documentation:
- **Swagger UI:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc:** [http://localhost:8000/redoc](http://localhost:8000/redoc)

### Key Endpoint Groups:
| Route Group | Path | Access | Description |
|---|---|---|---|
| **Authentication** | `/auth/register` | Public | Register candidate or recruiter account |
| | `/auth/login` | Public | Authenticate and obtain JWT bearer token |
| | `/auth/verify-email` | Public | Verify account with 6-digit email code |
| **AI Matching** | `/matching/job/{id}` | Recruiter, Admin | Query top-K matched candidates with affinity scores (`composite_3` / `composite_4`) |
| | `/matching/health` | Recruiter, Admin | Inspect status of Qdrant, Redis, and Neo4j graph telemetry |
| **Admin** | `/admin/graph/resync` | Admin | Rebuild Neo4j skill graph from MongoDB (`POST`) |
| **Candidates** | `/candidates/me` | Candidate | Retrieve/update candidate profile & skills |
| | `/candidates/me/cv` | Candidate | Upload, download, or delete candidate CV document |
| | `/candidates/me/cv/extract-skills` | Candidate | Re-extract skills from attached CV into profile & Qdrant |
| | `/candidates/{id}/cv` | Recruiter, Admin | Download candidate's resume directly from matching |
| **Job Offers** | `/job-offers/` | Public / Auth | List active openings, search by location & skill |
| | `/job-offers/` | Recruiter | Post new job offers with skill requirements |
| **Applications** | `/applications/` | Candidate | Submit application with profile or custom CV |
| | `/applications/received` | Recruiter | Review all submissions for company vacancies |
| | `/applications/{id}` | Recruiter / Candidate | Update stage (*pending*, *reviewing*, *accepted*, *rejected*) or withdraw |
| **Dashboard** | `/dashboard/` | Authenticated | Role-adaptive metrics, pipelines, and recommendations |

---

## 📂 Project Structure

```text
SmartRecruit/
├── .github/                       # CI/CD Workflows & GitHub actions
├── backend/
│   ├── app/
│   │   ├── core/                  # Security, JWT, Redis client, Config
│   │   ├── database/              # MongoDB, Qdrant & optional Neo4j clients
│   │   ├── data/                  # Data-driven skill_ontology.json (aliases & edges)
│   │   ├── models/                # Pydantic schemas (User, Candidate, Job, Application)
│   │   ├── routes/                # FastAPI router endpoints
│   │   └── services/              # Business logic & AI pipelines
│   │       ├── __init__.py                    # Exports all services, singletons & exceptions
│   │       ├── auth_service.py                # Registration, login, verification & JWT issuance
│   │       ├── verification_service.py        # Redis HMAC-SHA256 6-digit OTP & Lua validation
│   │       ├── email_service.py               # Jinja2 templates & aiosmtplib async dispatcher
│   │       ├── cv_service.py                  # Central CV orchestrator, Qdrant & Neo4j sync
│   │       ├── document_extraction_service.py # Core text extractor (PDF, DOCX, DOC, TXT)
│   │       ├── cv_extraction_service.py       # Standardized alias wrapper for extraction service
│   │       ├── cv_parsing_service.py          # Bilingual (EN/FR) deterministic CV parser
│   │       ├── embedding_service.py           # SentenceTransformers 384-d dense embeddings
│   │       ├── graph_service.py               # Optional Neo4j skill graph & depth-1/2 scoring
│   │       ├── matching_service.py            # Composite ranking (3/4-factor) & DB fallback
│   │       └── cache_service.py               # Redis JSON caching & wildcard invalidator
│   ├── scripts/
│   │   └── seed_demo_data.py      # Automated generator of candidates & PDF CVs
│   ├── tests/                     # 56 Pytest unit and integration test suites
│   ├── Dockerfile                 # Python 3.12 non-root production image
│   └── requirements.txt           # Backend dependencies
├── frontend/
│   ├── src/
│   │   ├── api/                   # Axios API callers
│   │   ├── components/            # Reusable UI widgets, Modals, Navbar, Sidebar
│   │   ├── context/               # AuthContext & Session management
│   │   ├── layouts/               # DashboardLayout & AuthLayout
│   │   └── pages/                 # Role-based views (Candidate, Recruiter, Admin)
│   ├── nginx.conf                 # Nginx reverse proxy configuration & cache-control
│   ├── Dockerfile                 # Multi-stage Node 20 to Nginx build
│   └── package.json               # Frontend dependencies & Vite scripts
├── docker-compose.yaml            # Multi-container service definitions
├── .env.example                   # Environment configuration template
└── README.md                      # Project documentation
```

---

## 🔒 Security & Privacy

- **Non-Root Containers:** Backend and frontend images run under restricted unprivileged service accounts (`appuser`).
- **Secret Separation:** Sensitive credentials (database passwords, JWT secret keys, API tokens) are strictly externalized via environment variables.
- **Reverse Proxy Isolation:** Nginx proxies only designated backend route prefixes (`/auth`, `/candidates`, `/matching`, etc.) to the backend service and handles SPA routes directly, preventing exposure of internal Docker service hostnames to the client browser.
- **Document Sanitation:** All uploaded CV files are validated by magic byte signatures and file extension constraints, sanitized against path traversal attacks, and isolated within dedicated volume mounts.

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).

---

<div align="center">
Developed by <b>Karim Erradi</b> • Built with FastAPI, React, Qdrant, and Docker.
</div>
