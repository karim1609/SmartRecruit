# 🚀 SmartRecruit — Enterprise AI-Powered Talent Acquisition Platform

<div align="center">

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-19-61DAFB.svg?style=for-the-badge&logo=react&logoColor=black)](https://react.dev)
[![TailwindCSS](https://img.shields.io/badge/Tailwind_CSS-3.4-38B2AC.svg?style=for-the-badge&logo=tailwind-css&logoColor=white)](https://tailwindcss.com)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED.svg?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com)
[![Qdrant](https://img.shields.io/badge/Qdrant-Vector_DB-DC2626.svg?style=for-the-badge&logo=qdrant&logoColor=white)](https://qdrant.tech)
[![MongoDB](https://img.shields.io/badge/MongoDB-8.0-47A248.svg?style=for-the-badge&logo=mongodb&logoColor=white)](https://www.mongodb.com)
[![Redis](https://img.shields.io/badge/Redis-7.0-DC382D.svg?style=for-the-badge&logo=redis&logoColor=white)](https://redis.io)
[![Pytest](https://img.shields.io/badge/Pytest-56_Passed-0A9EDC.svg?style=for-the-badge&logo=pytest&logoColor=white)](https://docs.pytest.org)

**SmartRecruit** is an enterprise-grade applicant tracking and intelligent matching platform designed to streamline the end-to-end hiring cycle. Combining multi-tenant recruitment management with modern semantic search vectors, it automatically extracts, parses, embeds, and ranks candidates against job requirements with sub-second latency.

[Key Features](#-key-features) • [System Architecture](#-system-architecture) • [AI Matching Engine](#-ai-matching-engine) • [Quickstart (Docker)](#-quickstart-with-docker) • [API Documentation](#-api-documentation) • [Testing](#-testing--quality-assurance)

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

> 📘 **Dedicated Architecture Portal & Interactive Presentation**: Explore the complete [Architecture Engineering Report](docs/architecture/architecture-report.md), standalone [Interactive HTML Architecture Presentation](docs/architecture/index.html), and [Mermaid Blueprint Directory](docs/architecture/README.md).

```mermaid
flowchart TD
    Client["Client Browser\n(Desktop & Mobile)"] -->|Port 3000| Nginx["Nginx Reverse Proxy\n(React SPA + Static Cache)"]
    
    subgraph Frontend["Frontend Client (React 19 + Vite)"]
        UI["Tailwind CSS UI\nB2B Enterprise Design System"]
        Axios["Axios Interceptor\nJWT Auth & Error Handling"]
    end
    
    Nginx -->|/api/* Requests| Backend["FastAPI Backend Service\n(Python 3.12 Uvicorn)"]
    Nginx -->|Client Routes| UI
    
    subgraph Storage & Intelligence["Data & AI Infrastructure"]
        MongoDB[("MongoDB 8.0\nPrimary Datastore")]
        Qdrant[("Qdrant Vector DB\n384-d Cosine Embeddings")]
        Redis[("Redis 7.0\nCache & Session Store")]
        Mailpit[("Mailpit / SMTP\nEmail Verification")]
    end
    
    Backend -->|CRUD & Relations| MongoDB
    Backend -->|Vector Search & Upsert| Qdrant
    Backend -->|Result Caching & Token TTL| Redis
    Backend -->|Transactional Notifications| Mailpit
```

---

## ⚡ The AI Matching Engine

The core matching service evaluates candidates through a multi-dimensional ranking function designed to balance pure semantic comprehension with strict qualification requirements:

$$\text{Overall Score} = \left( w_{\text{semantic}} \cdot S_{\text{cosine}} \right) + \left( w_{\text{skills}} \cdot S_{\text{skills}} \right) + \left( w_{\text{experience}} \cdot S_{\text{experience}} \right)$$

Where:
- **$w_{\text{semantic}} = 0.50$**: Normalized cosine similarity between job vector and candidate CV vector retrieved from Qdrant.
- **$w_{\text{skills}} = 0.30$**: Jaccard-weighted overlap ratio between job required skills and candidate parsed skills.
- **$w_{\text{experience}} = 0.20$**: Linear piecewise ratio comparing candidate experience years against the required minimum.

```text
[ Uploaded CV (PDF/DOCX) ]
           │
           ▼
[ CVExtractionService ] ────────► Normalized Clean Text
           │
           ▼
[ CVParsingService ]   ────────► Skills, Years Exp, Education, Contact
           │
           ▼
[ EmbeddingService ]   ────────► 384-dimensional Dense Vector
           │
           ▼
[ Qdrant Collection ]  ────────► Upsert Point (ID: UUIDv5)
           │
           ▼
[ MatchingService ]    ────────► Fast Cosine Search + Skills & Seniority Re-ranking
```

> **High-Availability Fallback:** If Qdrant is temporarily offline or undergoing re-indexing, the engine automatically degrades gracefully to direct MongoDB keyword and skill compatibility scoring without interrupting recruiter workflows.

---

## 🛠 Technology Stack

| Layer | Technologies | Key Highlights |
|---|---|---|
| **Backend API** | Python 3.12, FastAPI, Pydantic v2 | High-throughput asynchronous endpoints, strict typing |
| **Frontend SPA** | React 19, Vite 6, Tailwind CSS | Information-dense B2B SaaS interface, Lucide React, Recharts |
| **Vector Store** | Qdrant v1.15.3 | High-dimensional similarity search, Cosine distance indexing |
| **Embeddings** | Hugging Face Sentence Transformers | `sentence-transformers/all-MiniLM-L6-v2` (384 dimensions) |
| **Primary Database**| MongoDB 8.0 (Motor / PyMongo) | Document storage for users, candidates, jobs, applications |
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
| **AI Matching** | `/matching/job/{id}` | Recruiter, Admin | Query top-K matched candidates with affinity scores |
| | `/matching/health` | Recruiter, Admin | Inspect status of Qdrant and Redis connections |
| **Candidates** | `/candidates/me` | Candidate | Retrieve/update candidate profile & skills |
| | `/candidates/me/cv` | Candidate | Upload, preview, or delete candidate CV document |
| | `/candidates/{id}/cv` | Recruiter, Admin | Download candidate's resume directly from matching |
| **Job Offers** | `/job-offers/` | Public / Auth | List active openings, search by location & skill |
| | `/job-offers/` | Recruiter | Post new job offers with skill requirements |
| **Applications** | `/applications/` | Candidate | Submit application with profile or custom CV |
| | `/applications/received` | Recruiter | Review all submissions for company vacancies |
| | `/applications/{id}/status`| Recruiter | Update stage (*pending*, *reviewing*, *accepted*, *rejected*) |
| **Dashboard** | `/dashboard/` | Authenticated | Role-adaptive metrics, pipelines, and recommendations |

---

## 📂 Project Structure

```text
SmartRecruit/
├── .github/                       # CI/CD Workflows & GitHub actions
├── backend/
│   ├── app/
│   │   ├── core/                  # Security, JWT, Redis client, Config
│   │   ├── database/              # MongoDB & Qdrant vector store connections
│   │   ├── models/                # Pydantic schemas (User, Candidate, Job, Application)
│   │   ├── routes/                # FastAPI router endpoints
│   │   └── services/              # Business logic & AI pipelines
│   │       ├── cv_extraction_service.py   # Document text extractor (PDF, DOCX, TXT)
│   │       ├── cv_parsing_service.py      # Bilingual deterministic CV parser
│   │       ├── embedding_service.py       # SentenceTransformers 384-d dense embeddings
│   │       ├── cv_service.py              # Orchestration & Qdrant candidate indexer
│   │       ├── matching_service.py        # Composite AI ranking & fallback engine
│   │       ├── cache_service.py           # Redis JSON caching & invalidator
│   │       ├── email_service.py           # aiosmtplib HTML email dispatcher
│   │       └── verification_service.py    # 2FA 6-digit code lifecycle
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
- **Relative Proxy Isolation:** Frontend JavaScript interacts solely with relative endpoints (`/api/...`), preventing exposure of internal Docker service hostnames to the client browser.
- **Document Sanitation:** All uploaded CV files are validated by magic byte signatures and file extension constraints, sanitized against path traversal attacks, and isolated within dedicated volume mounts.

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).

---

<div align="center">
Developed by <b>Karim Erradi</b> • Built with FastAPI, React, Qdrant, and Docker.
</div>
