# RFC-001: Two-Stage Matching Pipeline & Canonical Skill Taxonomy

**Project:** Smart Resume-to-Job Matching Assistant · **Author:** Aqeel Ahmed · **Status:** Proposed · **Repo:** github.com/Aqeel201/resume-matcher-ai

## 1. Goal and constraints
Rank candidates for a job (and jobs for a candidate) with a 0–100 score that a recruiter can explain line by line.
- Scale: 50,000 candidates, 5,000 jobs.
- Latency: Stage 1 recall < 25 ms p95; Stage 2 re-rank < 125 ms p95; end-to-end < 150 ms p95.
- CPU-only, open-source models run locally, no paid APIs.
- Dev data: synthetic seed-42 set (300 candidates, 60 jobs, 1,200 applications, 2026-01-01 to 2026-06-30).

## 2. Two-stage architecture
**Offline (nightly + on profile change):** normalise skills through the taxonomy, build the skill inverted index, embed each profile with a local sentence model (all-MiniLM-L6-v2, 384-dim) and store vectors in a FAISS-CPU index.

**Stage 1 – Recall (top-100, < 25 ms p95)**
- *Skill inverted index:* canonical skill → sorted candidate-ID posting list. For a job, union the postings of its required skills and count hits per candidate (required hit = 2 points, nice-to-have = 1). Jobs list 3–8 skills, so this costs ~2–5 ms.
- *Vector search:* FAISS inner-product search over 50,000 × 384 normalised vectors (~77 MB in RAM). Exact flat search is ~5–10 ms on one core; switch to HNSW if the pool grows past ~200k.
- *Fusion:* Reciprocal Rank Fusion of the two lists (k = 60), keep top-100. Skill hits guarantee keyword matches are never lost; vectors catch related profiles ("ML" text with "scikit-learn" experience).
- Candidate → 5,000 jobs uses the same code on a smaller index.

**Stage 2 – Explainable re-ranker (100 items, < 125 ms p95)**
Features are cheap because embeddings and parsed skills are precomputed. For each candidate:

`score = round(100 × (0.50·R + 0.15·N + 0.15·E + 0.20·S))`

- **R – required coverage:** Σ weight of matched required skills ÷ Σ weight of all required skills (default weight 1.0; recruiter may mark a skill 2.0 = critical).
- **N – nice-to-have coverage:** matched ÷ listed nice-to-have skills (1.0 if none listed).
- **E – experience fit:** min(1, candidate_years ÷ job_min_years); 1.0 if the job asks 0 years; mild penalty (0.9) if over-qualified by more than 3 years.
- **S – semantic similarity:** cosine(job, candidate) rescaled from [0.2, 0.9] to [0, 1], clipped.
- **Gate:** if R < 0.5 the score is capped at 49, so a candidate missing most must-haves never ranks as a strong match.

Weights are fixed and versioned in config (sum = 1.0). Required skills dominate because they are what the recruiter asked for and are fully explainable; semantic similarity is limited to 20% so the opaque part can never decide a ranking alone. Weights are tuned on the May validation month only, then frozen.

## 3. Skill taxonomy and explainability
Every raw skill string goes through: trim → lower-case → collapse spaces/hyphens/dots → alias lookup → fuzzy match (Levenshtein ≤ 1 for ≥ 5-character strings, against canonical names only) → else UNKNOWN. Separators `, ; | /` are split first; duplicates dropped. The full mapping (31 canonical skills, 9 categories) lives in `data/taxonomy/skills.json`.

| Raw strings seen in CVs/jobs | Canonical | Category |
|---|---|---|
| Node.js, NodeJS, node, Node JS | node.js | backend |
| Pyhton, python3, PYTHON | python | language |
| JS, Javscript | javascript | language |
| ReactJS, React.js, Raect | react | frontend |
| RN, react-native, ReactNative | react native | mobile |
| ML, Machne Learning | machine learning | ml |
| sklearn, Scikit Learn | scikit-learn | ml |
| Postgres, Postgre SQL | postgresql | database |
| Mongo, Mongo DB | mongodb | database |
| TF, Tensorflow | tensorflow | ml |

**Mandatory vs nice-to-have:** the split belongs to the job, not the taxonomy. `required_skills` feed R and the gate; `nice_to_have_skills` feed N only. A skill listed in both is treated as required. Short aliases that are ambiguous (TS, TF, DL, RN) are only accepted as aliases, never fuzzy-matched.

**API contract (`POST /match`):** every result explains itself.

```json
{
  "job_id": "J002",
  "candidate_id": "C0095",
  "score": 68,
  "matched_required": ["machine learning", "scikit-learn", "pandas"],
  "missing_required": ["mongodb", "c++", "css"],
  "matched_nice_to_have": ["python"],
  "score_breakdown": {
    "required_coverage": {"value": 0.50, "weight": 0.50, "points": 25.0},
    "nice_to_have": {"value": 1.00, "weight": 0.15, "points": 15.0},
    "experience_fit": {"value": 1.00, "weight": 0.15, "points": 15.0},
    "semantic_similarity": {"value": 0.66, "weight": 0.20, "points": 13.2}
  },
  "unknown_skills": [],
  "degraded": false,
  "fallback_reason": null,
  "model_version": "matcher-0.2.0+minilm-l6-v2+tax-2026.12",
  "upskilling_tip": "Learn MongoDB basics (CRUD, indexes) and add one small project using it; it is required here and missing from your profile."
}
```

The tip is template-based from the highest-weight missing required skill, so it is deterministic and never invented by a generative model.

## 4. Leakage prevention and fairness
**Chronological split by `applied_date`:** train 2026-01-01 to 2026-04-30, validate May 2026, test June 2026. No random shuffling.
- Features only use information available at application time: profile skills, experience, job post. Outcomes (`shortlisted`, `interview`, `offer`) are labels only.
- Historical features (e.g. a job's past shortlist rate) are computed only from rows dated before the application.
- Generator diagnostics such as `skill_overlap` are not used as features; overlap is recomputed from normalised skills.
- IDF weights, fallback TF-IDF vocabulary and tuned weights are fitted on train (weights on validate) and never see June.

**Excluded proxy features:** city, gender, age (and graduation year as its proxy), university/institution name, and the candidate's name. They are dropped from the feature vector and stripped from the text before embedding. City is used only as a hard filter when the job is on-site and the candidate chose "not open to relocate", which the user controls.

**Fairness check (four-fifths rule):** for each audit group (city/region, gender where self-reported, age band, university tier), selection rate = share of candidates placed in the top-10 for jobs they applied to. Flag if any group's rate ÷ highest group's rate < 0.80. The check runs on validate and test and in CI on every model or weight change; a flag blocks release until reviewed. Groups smaller than 30 are reported but not used to block.

## 5. Operational SLO, failure modes and metrics
**SLO:** Stage 1 p95 < 25 ms, Stage 2 p95 < 125 ms, end-to-end p95 < 150 ms, 99.5% monthly availability, measured per request in logs.

**Failure modes and fallbacks**
- *Embedding model unavailable/slow to load:* skip vectors; Stage 1 uses the inverted index only, Stage 2 replaces S with TF-IDF cosine (scikit-learn, train-fitted). Response sets `degraded: true`, `fallback_reason: "embedding_unavailable"`.
- *Empty skills:* candidate still scored via E and S; R = 0, so the gate caps the score; tip asks them to add skills. Job with no required skills: R = 1 and the response notes "no required skills listed".
- *Unknown skills:* returned in `unknown_skills`, logged for weekly taxonomy review, ignored in scoring.
- *Timeouts:* Stage 1 budget 25 ms; if exceeded, return the skill-index list alone. Stage 2 budget 125 ms; if exceeded, return items scored so far plus the rest by Stage 1 order with `fallback_reason: "rerank_timeout"`.
- *Index stale or corrupt:* serve the last good versioned index; health check fails loudly.

**Caching:** candidate embeddings and parsed skills precomputed; job parse + embedding in an LRU keyed by (job_id, job_updated_at); full result lists cached 10 minutes keyed by (job_id, model_version, index_version).

**Metrics (on June test month):**
- Recall@100 for Stage 1 (target ≥ 0.90 of positives retrieved).
- NDCG@10 for the final ranking, graded relevance offer = 3, interview = 2, shortlisted = 1, else 0.
- PR-AUC for "positive outcome" (shortlisted or better) using score as the predictor.
- Every metric is compared against a keyword-overlap baseline; fairness ratio and p95 latencies are reported alongside.
