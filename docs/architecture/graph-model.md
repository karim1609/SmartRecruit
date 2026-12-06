# SmartRecruit — Optional Neo4j Skill Graph Model & Architecture

## 1. Why Neo4j in SmartRecruit?

SmartRecruit uses a **polyglot persistence** architecture where each database handles the workload it is best suited for:

| Engine | Role in SmartRecruit |
|---|---|
| **MongoDB 8.0** | Primary document store for users, candidate profiles, companies, job offers, and applications. |
| **Qdrant v1.15.3** | High-dimensional vector store (`384-d` Cosine) for semantic similarity across CV text and job descriptions. |
| **Redis 7.0** | In-memory cache (`matching:job:{id}:top:{k}:g{0\|1}`, 1-hour TTL) and atomic Lua OTP verification. |
| **Neo4j 5 Community** *(Optional)* | Skill ontology & relationship graph enabling partial credit for related technologies (e.g., *Vue.js* $\sim$ *React*, *Kubernetes* $\sim$ *Docker*). |

Neo4j is **strictly optional** (`NEO4J_ENABLED=false` by default). If disabled or unreachable, SmartRecruit silently falls back to the 3-factor `0.50 / 0.30 / 0.20` scoring formula without failing any request.

---

## 2. Architecture Flow

```mermaid
flowchart LR
    API["FastAPI Backend"] --> CV["CVService & Job Routes"]
    API --> Match["MatchingService"]
    CV -->|Profile & Skills| Mongo[("MongoDB 8.0")]
    CV -->|384-d Vectors| Qdrant[("Qdrant")]
    CV -->|HAS_SKILL / REQUIRES| Neo4j[("Neo4j 5")]
    CV -->|Invalidate matching:*| Redis[("Redis 7.0")]
    Match -->|Cache HIT/MISS| Redis
    Match -->|ANN Cosine Search| Qdrant
    Match -->|Hydrate Profiles| Mongo
    Match -->|Single-Query Graph Score| Neo4j
```

---

## 3. Graph Schema & Constraints

### Nodes
* `(:Candidate {id: string})` — `id` is the MongoDB `ObjectId` string (same source of truth as Qdrant `candidate_id`).
* `(:Skill {name: string})` — canonical normalized skill name (lowercase, trimmed, alias-mapped).
* `(:JobOffer {id: string})` — `id` is the MongoDB `ObjectId` string.
* `(:Role {name: string})` — normalized job title from candidate work history.

### Relationships
* `(:Candidate)-[:HAS_SKILL]->(:Skill)`
* `(:JobOffer)-[:REQUIRES]->(:Skill)`
* `(:Skill)-[:RELATED_TO {weight: float}]-(:Skill)` *(weight $\in [0.0, 1.0]$)*
* `(:Candidate)-[:WORKED_AS {years: float}]->(:Role)`

### Idempotent Uniqueness Constraints (`ensure_schema`)
```cypher
CREATE CONSTRAINT candidate_id_unique IF NOT EXISTS FOR (c:Candidate) REQUIRE c.id IS UNIQUE;
CREATE CONSTRAINT skill_name_unique IF NOT EXISTS FOR (s:Skill) REQUIRE s.name IS UNIQUE;
CREATE CONSTRAINT job_offer_id_unique IF NOT EXISTS FOR (j:JobOffer) REQUIRE j.id IS UNIQUE;
CREATE CONSTRAINT role_name_unique IF NOT EXISTS FOR (r:Role) REQUIRE r.name IS UNIQUE;
```

---

## 4. Skill Ontology & Aliases

Configured in [`backend/app/data/skill_ontology.json`](../../backend/app/data/skill_ontology.json):
* **Aliases** map variants to canonical names before any write or query (e.g., `reactjs` / `react.js` $\rightarrow$ `react`, `k8s` $\rightarrow$ `kubernetes`, `postgres` $\rightarrow$ `postgresql`, `rest api` $\rightarrow$ `rest`).
* **Edges** define weighted relationships across `TECHNICAL_SKILLS_TAXONOMY` (e.g., `react`–`vue.js` `0.6`, `docker`–`kubernetes` `0.6`, `postgresql`–`mysql` `0.8`, `aws`–`azure` `0.6`).
* Edge pairs are canonicalized (`source < target`) and merged idempotently via `MERGE` in `ensure_schema()`, so new ontology entries can be added safely without duplicating edges.

---

## 5. Graph Scoring & Matching Formulas

### Graph Score ($S_{\text{graph}}$)

Computed in **one parameterized Cypher query** for all candidate IDs (no N+1 queries):

$$S_{\text{graph}} = \frac{1}{|R|} \sum_{r \in R} \text{credit}(r)$$

Where for each unique normalized required skill $r \in R$:
* **Direct match (`HAS_SKILL`):** `1.0`
* **Depth-1 `RELATED_TO` match (best single relation):** `0.6 * weight`
* **Depth-2 `RELATED_TO` match (no depth-1 match):** `0.3`
* **Missing / unknown skill / missing candidate:** `0.0`

**Anti-inflation guarantees:**
1. Required skills are deduplicated before scoring.
2. Direct matches short-circuit depth-1 and depth-2 matches.
3. Only the **maximum** single credit is counted per required skill (multiple paths/cycles cannot stack).
4. When $R$ is empty, `graph_scores()` returns `None` so matching falls back to `composite_3` instead of inflating scores to `100%`.

### Worked Example
Job requires `["react", "docker"]` ($|R| = 2$). Candidate has `["vue.js", "helm"]`:
* `react` $\rightarrow$ depth-1 via `vue.js` (`weight = 0.6`): `0.6 * 0.6 = 0.36`
* `docker` $\rightarrow$ depth-2 via `helm` (`helm - kubernetes - docker`): `0.30`
* $S_{\text{graph}} = (0.36 + 0.30) / 2 = 0.33$ (`33.0%`).

### Hybrid Matching Modes

| Mode | Condition | Formula |
|---|---|---|
| **`composite_4`** | `NEO4J_ENABLED=true`, Neo4j reachable, and job has required skills | `0.40 * S_sem + 0.25 * S_skills + 0.15 * S_exp + 0.20 * S_graph` |
| **`composite_3`** *(Fallback)* | `NEO4J_ENABLED=false`, Neo4j unreachable, or no required skills | `0.50 * S_sem + 0.30 * S_skills + 0.20 * S_exp` |

---

## 6. Example Cypher Queries

### Strict Transactional `HAS_SKILL` Replacement
```cypher
MERGE (c:Candidate {id: $candidate_id})
WITH c
OPTIONAL MATCH (c)-[old_s:HAS_SKILL]->(:Skill)
DELETE old_s
WITH c
UNWIND $skills AS skill_name
MERGE (s:Skill {name: skill_name})
MERGE (c)-[:HAS_SKILL]->(s)
```

### Single-Query Multi-Candidate Scoring
```cypher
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
RETURN cid, req, (req IN cand_skills) AS is_direct,
       [m IN d1_raw WHERE m IS NOT NULL] AS d1_matches,
       [m IN d2_raw WHERE m IS NOT NULL] AS d2_matches
```

---

## 7. Synchronization, Admin Endpoints & Operations

* **Candidate Sync:** `CVService.process_and_save_candidate_cv`, `POST /candidates/me/cv/extract-skills`, and `CVService.delete_candidate_cv` update/delete Neo4j non-blockingly via `run_neo4j()`.
* **Job Sync:** `POST/PATCH/DELETE /job-offers/` sync `JobOffer` nodes and invalidate Redis cache.
* **Admin Resync:** `POST /admin/graph/resync` (Admin only) runs `sync_all_from_mongo()` in a threadpool and clears `matching:*` cache.
* **Health Telemetry:** `GET /matching/health` and `GET /dashboard/` (Admin) report `neo4j: {enabled, reachable, candidates, skills, jobs, has_skill_edges, related_to_edges}`.

### Configuration (`.env`)
```env
NEO4J_ENABLED=false
NEO4J_URI=bolt://neo4j:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_neo4j_password
GRAPH_WEIGHT_SEMANTIC=0.40
GRAPH_WEIGHT_SKILLS=0.25
GRAPH_WEIGHT_EXPERIENCE=0.15
GRAPH_WEIGHT_GRAPH=0.20
```

### Troubleshooting
* **Neo4j container stopped / unreachable:** `backend` continues serving requests using `composite_3` (`50/30/20`) and does not cache degraded scores under `:g1`.
* **Stale graph after bulk DB import:** Run `POST /admin/graph/resync` (or click **Resync Graph** in the Admin Dashboard).
* **Weights validation error on startup:** Ensure `GRAPH_WEIGHT_SEMANTIC + GRAPH_WEIGHT_SKILLS + GRAPH_WEIGHT_EXPERIENCE + GRAPH_WEIGHT_GRAPH == 1.0`.
