# resume-matcher-ai

**Smart Resume-to-Job Matching Assistant** — Applied AI & ML Internship project.

The goal is a CPU-only, explainable assistant that reads a candidate's (messy) skills and
experience and ranks job posts for them. Week 1 sets up the repository and a fully
**reproducible synthetic dataset** so every later experiment runs on the same data.

> All data in this repo is synthetic. No real people, companies, phone numbers or emails.
> No paid API keys are needed.

## Quick start

```bash
git clone https://github.com/Aqeel201/resume-matcher-ai.git
cd resume-matcher-ai
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

make data test            # regenerate CSVs + run tests
```

Without `make` (e.g. on Windows):

```bash
PYTHONPATH=src python -m matcher.data_gen     # PowerShell: $env:PYTHONPATH="src"; python -m matcher.data_gen
python -m pytest -q
```

`make check` regenerates the data and fails if the committed CSVs changed
(`git diff --exit-code data/synthetic`).

Requirements: Python 3.11+, CPU only. The generator uses only the standard library;
`pytest` is the only dependency.

## Repository layout

```
src/matcher/
  __init__.py     package overview
  data_gen.py     deterministic synthetic data generator (Week 1)
  taxonomy.py     stub: messy skill string -> canonical skill (Week 2)
  ranking.py      stub: score and rank jobs for a candidate (Week 3)
  safety.py       stub: PII redaction and fairness checks (later)
  api.py          stub: small HTTP API (later)
tests/
  test_data_gen.py
data/synthetic/
  candidates.csv  jobs.csv  applications.csv   (committed, generated with seed 42)
requirements.txt  pyproject.toml  Makefile  .env.example
```

## The synthetic dataset

| File | Rows | Key columns |
|---|---|---|
| `candidates.csv` | 300 | `candidate_id`, `city`, `degree`, `years_experience`, `is_fresh_grad`, `primary_track`, `skills_raw` |
| `jobs.csv` | 60 | `job_id`, `title`, `city`, `work_mode`, `min_years_experience`, `salary_min_pkr`/`salary_max_pkr`, `required_skills_raw`, `posted_date` |
| `applications.csv` | 1,200 | `application_id`, `candidate_id`, `job_id`, `applied_date` (2026-01-01 → 2026-06-30), `outcome`, `skill_overlap` |

Design choices:

- **Deterministic** — one `random.Random(42)` drives every choice; rows are sorted by ID and
  written with `\n` line endings, so the same seed gives byte-identical files.
- **Messy skills on purpose** — mixed case, stray spaces, aliases (`Node.js` / `NodeJS` / `node`),
  typos (`Pyhton`, `Raect`), duplicates and mixed separators (`,` `;` `|` `/`). This is the
  problem Week 2's taxonomy must solve.
- **Fresh-grad sparsity** — about 60% of candidates are fresh graduates with 0–4 skills and
  0–0.5 years of experience; some list no skills at all.
- **Locations** — Pakistani cities plus `Remote`, as plain labels only.
- **Outcomes with signal** — `no_response`, `rejected`, `shortlisted`, `interview`, `offer`
  depend on true skill overlap and experience fit plus noise, so a ranker can be evaluated later.

## Tests

`tests/test_data_gen.py` checks:

- determinism: two runs → identical SHA-256 hashes, and the committed CSVs match the generator;
- row counts (300 / 60 / 1,200) and exact column schemas;
- unique, sorted IDs; valid foreign keys; no duplicate (candidate, job) pairs;
- application dates inside 2026-01-01 … 2026-06-30, covering all six months, never before the job was posted;
- messy skills present (aliases, typos, trailing spaces, mixed separators);
- fresh-grad sparsity, allowed city labels, no emails / real names.

## Roadmap

- **Week 1** — repo bootstrap, synthetic data, tests ✅
- **Week 2** — skill taxonomy and normalisation (`taxonomy.py`)
- **Week 3** — baseline ranking and evaluation against outcomes (`ranking.py`)
- **Later** — safety/fairness guardrails (`safety.py`) and a small API (`api.py`)

## License

MIT — see [LICENSE](LICENSE).
