# SmartRecruit — Architecture Documentation Portal

Welcome to the technical architecture and systems engineering repository for **SmartRecruit**.

This directory provides senior-level software architecture blueprints, Mermaid workflow diagrams, polyglot database specifications, security implementations, and an interactive presentation suite.

---

## Architecture Navigation & Deliverables

| Deliverable | Format | Description |
| :--- | :---: | :--- |
| [**Interactive Architecture Presentation**](index.html) | `HTML` / `JS` | **Full-screen interactive web presentation** featuring live Mermaid diagrams, deep-dive tabs, formula explorer, and Docker topology. Runs locally without backend. |
| [**System Architecture Report**](architecture-report.md) | `Markdown` | Comprehensive 4,000+ word engineering specification detailing every component, design decision, scoring formula, and benchmark. |
| [**High-Level Architecture**](system-architecture.mmd) | `Mermaid` | Multi-layer system diagram connecting User, Presentation, API, Service, Data, and Infrastructure tiers. |
| [**CV Processing Pipeline**](cv-processing.mmd) | `Mermaid` | Sequence diagram tracing the end-to-end lifecycle of a candidate CV from multi-format upload to Qdrant vector indexing. |
| [**Semantic Matching Engine**](matching-engine.mmd) | `Mermaid` | Detailed algorithmic workflow illustrating the 50/30/20 multi-criteria composite ranking formula and Redis cache integration. |
| [**Polyglot Database Architecture**](database-architecture.mmd) | `Mermaid` | Entity-Relationship and data dictionary for MongoDB, Qdrant vector collection, Redis caching keys, and planned Neo4j graph nodes. |
| [**Authentication & RBAC Flow**](authentication-flow.mmd) | `Mermaid` | Sequence diagram detailing user registration, 6-digit email OTP verification, password hashing, JWT generation, and role checks. |
| [**Docker Infrastructure Topology**](docker-infrastructure.mmd) | `Mermaid` | Container topology diagram detailing ports, networks, volumes, environment variables, and internal hostnames vs. external access. |

---

## Architecture At A Glance

```
┌────────────────────────────────────────────────────────────────────────┐
│                        User & Presentation Layer                       │
│  Candidate UI  │  Recruiter UI  │  Admin Console  (React 18 + Vite)    │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ HTTP / JSON / JWT
┌───────────────────────────────────▼────────────────────────────────────┐
│                       FastAPI Application Layer                        │
│  /auth  │  /candidates  │  /job-offers  │  /matching  │  /applications │
│  CVService  │  Extraction  │  Parsing  │  Embedding  │  MatchingService│
└───────────┬───────────────────────┼───────────────────────┬────────────┘
            │                       │                       │
┌───────────▼───────────┐ ┌─────────▼─────────┐ ┌───────────▼────────────┐
│      MongoDB 8.0      │ │   Qdrant 1.15.3   │ │       Redis 7.0        │
│ Relational Documents  │ │ 384-d Dense Index │ │ In-Memory Result Cache │
└───────────────────────┘ └───────────────────┘ └────────────────────────┘
```

### Core Technologies

- **Frontend**: React 18, Vite, Tailwind CSS, Recharts, Lucide Icons
- **Backend API**: FastAPI, Uvicorn (ASGI), Pydantic v2
- **Document Extraction**: PyMuPDF (`fitz`), `python-docx`
- **NLP & Embeddings**: SentenceTransformers (`sentence-transformers/all-MiniLM-L6-v2`, 384 dimensions)
- **Primary Database**: MongoDB 8.0 (Replica-ready document store)
- **Vector Database**: Qdrant 1.15.3 (Cosine metric, sub-millisecond ANN search)
- **Caching Layer**: Redis 7.0 Alpine (`matching:job:*` with 1-hour TTL)
- **Security**: Argon2 password hashing (`pwdlib`), signed JWT tokens (`PyJWT`), 6-digit OTP codes via SMTP/Mailpit
- **Infrastructure**: Docker Compose, isolated bridge network, named persistent volumes

---

## How To View & Present

### Option 1: Standalone Interactive HTML Presentation (Recommended)
Double-click or open [`index.html`](index.html) directly in any modern web browser (Google Chrome, Firefox, Microsoft Edge, Safari).
- **No web server or backend needed**: All styles, icons, and diagrams are self-contained and run completely offline or via standard browser engine.
- Includes interactive navigation, diagram pan/zoom, dynamic tabs, formula breakdown, and system inspector.

### Option 2: In Visual Studio Code / IDE
Install the **Mermaid Preview** or **Markdown Preview Enhanced** extension in VS Code to render any `.mmd` diagram file side-by-side with source code.

### Option 3: GitHub Web UI
GitHub natively parses and renders fenced ````mermaid code blocks contained in [`architecture-report.md`](architecture-report.md) or standalone `.mmd` files.
