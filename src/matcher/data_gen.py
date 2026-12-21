"""Deterministic synthetic data generator for the resume-to-job matcher.

Run it with::

    python -m matcher.data_gen            # writes data/synthetic/*.csv
    python -m matcher.data_gen --out /tmp/x --seed 42

It produces three CSV files:

- ``candidates.csv``   -- 300 synthetic candidates (many fresh graduates)
- ``jobs.csv``         -- 60 synthetic job posts
- ``applications.csv`` -- 1,200 application outcomes between 2026-01-01 and 2026-06-30

Design rules
------------
* **Deterministic.** Every random choice comes from one ``random.Random(SEED)``
  instance (SEED = 42). Same seed -> byte-identical CSV files on any machine.
  Nothing depends on the current date, the OS, dict ordering or hashing.
* **Messy on purpose.** Skill strings look like real CVs: mixed case,
  extra spaces, aliases ("Node.js" / "NodeJS" / "node") and typos ("Pyhton"),
  with mixed separators. Week 2's ``matcher.taxonomy`` has to clean this up.
* **Fresh-grad sparsity.** Most candidates are fresh graduates with 0-4
  skills and 0-0.5 years of experience; some list no skills at all.
* **No real personal data.** Names are placeholders ("Candidate 0001"),
  companies are "Synthetic Co 01", cities are plain labels.
* **Stable ordering.** Rows are sorted by their ID before writing, and CSVs use
  ``\\n`` line endings and UTF-8.

Only the Python standard library is used (no numpy), so there is no second
random generator to seed.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42

N_CANDIDATES = 300
N_JOBS = 60
N_APPLICATIONS = 1200

# Applications are spread over these 6 months (inclusive).
START_DATE = date(2026, 1, 1)
END_DATE = date(2026, 6, 30)
# Jobs can be posted a month before the window opens.
JOB_POST_START = date(2025, 12, 1)
JOB_POST_END = date(2026, 5, 31)

# ---------------------------------------------------------------------------
# Vocabulary
# ---------------------------------------------------------------------------

# canonical skill -> surface forms seen in CVs/job posts.
# The first entry is the "clean" spelling; the rest are aliases and typos.
SKILL_VARIANTS: dict[str, list[str]] = {
    "python": ["Python", "python", "PYTHON", "Pyhton", "python3"],
    "javascript": ["JavaScript", "javascript", "JS", "Javascript", "Javscript"],
    "typescript": ["TypeScript", "typescript", "TS", "Typescript"],
    "node.js": ["Node.js", "NodeJS", "node", "Node JS", "nodejs"],
    "react": ["React", "ReactJS", "React.js", "react", "Raect"],
    "react native": ["React Native", "react-native", "ReactNative", "RN"],
    "html": ["HTML", "html", "HTML5"],
    "css": ["CSS", "css", "CSS3"],
    "sql": ["SQL", "sql", "Sql"],
    "postgresql": ["PostgreSQL", "Postgres", "postgresql", "Postgre SQL"],
    "mongodb": ["MongoDB", "Mongo", "mongodb", "Mongo DB"],
    "machine learning": ["Machine Learning", "ML", "machine-learning", "Machne Learning"],
    "deep learning": ["Deep Learning", "DL", "deep learning"],
    "nlp": ["NLP", "Natural Language Processing", "nlp"],
    "pandas": ["Pandas", "pandas", "Panda"],
    "numpy": ["NumPy", "numpy", "Numpy"],
    "scikit-learn": ["scikit-learn", "sklearn", "Scikit Learn", "scikit learn"],
    "tensorflow": ["TensorFlow", "tensorflow", "TF", "Tensorflow"],
    "pytorch": ["PyTorch", "pytorch", "Torch"],
    "django": ["Django", "django", "Djnago"],
    "flask": ["Flask", "flask"],
    "fastapi": ["FastAPI", "fastapi", "Fast API"],
    "java": ["Java", "java", "JAVA"],
    "c++": ["C++", "cpp", "c++", "CPP"],
    "docker": ["Docker", "docker", "Dokcer"],
    "git": ["Git", "git", "GitHub", "git/github"],
    "linux": ["Linux", "linux", "Ubuntu"],
    "aws": ["AWS", "aws", "Amazon Web Services"],
    "excel": ["Excel", "MS Excel", "excel"],
    "power bi": ["Power BI", "PowerBI", "power bi"],
    "communication": ["Communication", "communication skills", "Communication Skills"],
}

# Career tracks tie candidates and jobs together so outcomes carry a signal.
TRACKS: dict[str, dict] = {
    "ml_engineer": {
        "titles": ["Machine Learning Engineer", "AI Engineer", "ML Engineer"],
        "core": ["python", "machine learning", "pandas", "numpy", "scikit-learn",
                 "deep learning", "tensorflow", "pytorch", "nlp", "sql"],
    },
    "data_analyst": {
        "titles": ["Data Analyst", "Business Intelligence Analyst", "Data Associate"],
        "core": ["sql", "excel", "power bi", "python", "pandas", "communication"],
    },
    "frontend": {
        "titles": ["Frontend Developer", "React Developer", "Web Developer"],
        "core": ["javascript", "react", "html", "css", "typescript", "git"],
    },
    "backend": {
        "titles": ["Backend Developer", "Python Developer", "Node.js Developer"],
        "core": ["python", "node.js", "django", "fastapi", "flask", "sql",
                 "postgresql", "mongodb", "docker", "git"],
    },
    "mobile": {
        "titles": ["React Native Developer", "Mobile App Developer"],
        "core": ["react native", "javascript", "typescript", "react", "git", "node.js"],
    },
}

# Plain synthetic location labels (Pakistani cities + remote). No addresses.
CITIES = ["Karachi", "Lahore", "Islamabad", "Rawalpindi", "Peshawar", "Quetta",
          "Multan", "Faisalabad", "Hyderabad", "Sialkot", "Gilgit", "Skardu"]
REMOTE = "Remote"

DEGREES = ["BS Computer Science", "BS Software Engineering", "BS Data Science",
           "BS Artificial Intelligence", "BS Information Technology",
           "BS Electrical Engineering", "BS Mathematics"]

SENIORITY = [  # (prefix, min_years_experience range, salary band PKR/month)
    ("Intern", (0.0, 0.0), (25_000, 50_000)),
    ("Junior", (0.0, 1.0), (50_000, 100_000)),
    ("", (1.0, 2.0), (80_000, 160_000)),
    ("Senior", (3.0, 5.0), (180_000, 350_000)),
]
SENIORITY_WEIGHTS = [3, 4, 2, 1]

SEPARATORS = [", ", ",", "; ", " | ", "/", ",  "]

OUTCOMES = ["no_response", "rejected", "shortlisted", "interview", "offer"]

CANDIDATE_COLUMNS = ["candidate_id", "display_name", "city", "open_to_remote", "degree",
                     "graduation_year", "years_experience", "is_fresh_grad",
                     "primary_track", "skills_raw"]
JOB_COLUMNS = ["job_id", "title", "company", "city", "work_mode", "track",
               "min_years_experience", "salary_min_pkr", "salary_max_pkr",
               "required_skills_raw", "nice_to_have_skills_raw", "posted_date"]
APPLICATION_COLUMNS = ["application_id", "candidate_id", "job_id", "applied_date",
                       "outcome", "skill_overlap"]

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _random_date(rng: random.Random, start: date, end: date) -> date:
    """Uniform date in ``[start, end]`` (inclusive)."""
    return start + timedelta(days=rng.randint(0, (end - start).days))


def _messy(rng: random.Random, canonical: str) -> str:
    """Return one realistic, messy surface form for a canonical skill."""
    variants = SKILL_VARIANTS[canonical]
    # Clean spelling half the time, otherwise an alias/typo.
    text = variants[0] if rng.random() < 0.5 else rng.choice(variants[1:])
    r = rng.random()
    if r < 0.08:
        text = text.upper()
    elif r < 0.16:
        text = text.lower()
    if rng.random() < 0.15:
        text = text + rng.choice([" ", "  "])  # trailing spaces
    if rng.random() < 0.08:
        text = " " + text  # leading space
    return text


def _skills_field(rng: random.Random, skills: list[str]) -> str:
    """Join messy skill strings with a separator chosen per row."""
    parts = [_messy(rng, s) for s in skills]
    if parts and rng.random() < 0.05:
        parts.append(_messy(rng, skills[0]))  # duplicated skill, as real CVs do
    return rng.choice(SEPARATORS).join(parts)


def _pick_skills(rng: random.Random, track: str, n: int) -> list[str]:
    """Pick ``n`` distinct canonical skills, mostly from the track's core list."""
    core = TRACKS[track]["core"]
    others = [s for s in SKILL_VARIANTS if s not in core]
    chosen: list[str] = []
    while len(chosen) < n:
        pool = core if rng.random() < 0.8 else others
        skill = rng.choice(pool)
        if skill not in chosen:
            chosen.append(skill)
    return chosen


# ---------------------------------------------------------------------------
# Generators
# ---------------------------------------------------------------------------


def _gen_candidates(rng: random.Random) -> tuple[list[dict], dict[str, set[str]]]:
    rows, true_skills = [], {}
    track_names = list(TRACKS)
    for i in range(1, N_CANDIDATES + 1):
        cid = f"C{i:04d}"
        track = rng.choice(track_names)
        fresh = rng.random() < 0.6
        if fresh:
            years = rng.choice([0.0, 0.0, 0.0, 0.5])
            n_skills = 0 if rng.random() < 0.08 else rng.randint(1, 4)
            grad_year = rng.choice([2025, 2026])
        else:
            years = rng.choice([1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0])
            n_skills = rng.randint(4, 9)
            # Graduation year consistent with experience (data is "as of" 2026).
            grad_year = max(2019, 2025 - int(years) - rng.randint(0, 1))
        skills = _pick_skills(rng, track, n_skills)
        city = REMOTE if rng.random() < 0.05 else rng.choice(CITIES)
        rows.append({
            "candidate_id": cid,
            "display_name": f"Candidate {i:04d}",
            "city": city,
            "open_to_remote": "true" if (city == REMOTE or rng.random() < 0.7) else "false",
            "degree": rng.choice(DEGREES),
            "graduation_year": str(grad_year),
            "years_experience": f"{years:.1f}",
            "is_fresh_grad": "true" if fresh else "false",
            "primary_track": track,
            "skills_raw": _skills_field(rng, skills),
        })
        true_skills[cid] = set(skills)
    return rows, true_skills


def _gen_jobs(rng: random.Random) -> tuple[list[dict], dict[str, dict]]:
    rows, meta = [], {}
    track_names = list(TRACKS)
    for i in range(1, N_JOBS + 1):
        jid = f"J{i:03d}"
        track = rng.choice(track_names)
        prefix, (ymin, ymax), (smin, smax) = rng.choices(SENIORITY, weights=SENIORITY_WEIGHTS)[0]
        title = rng.choice(TRACKS[track]["titles"])
        if prefix:
            title = f"{prefix} {title}"
        min_years = rng.choice([y / 2 for y in range(int(ymin * 2), int(ymax * 2) + 1)])
        r = rng.random()
        if r < 0.25:
            city, mode = REMOTE, "remote"
        else:
            city, mode = rng.choice(CITIES[:10]), ("hybrid" if r < 0.45 else "onsite")
        required = _pick_skills(rng, track, rng.randint(3, 6))
        nice = [s for s in _pick_skills(rng, track, rng.randint(0, 3)) if s not in required]
        salary_min = rng.randrange(smin, (smin + smax) // 2 + 1, 5_000)
        salary_max = rng.randrange(salary_min + 10_000, smax + 10_001, 5_000)
        posted = _random_date(rng, JOB_POST_START, JOB_POST_END)
        rows.append({
            "job_id": jid,
            "title": title,
            "company": f"Synthetic Co {rng.randint(1, 25):02d}",
            "city": city,
            "work_mode": mode,
            "track": track,
            "min_years_experience": f"{min_years:.1f}",
            "salary_min_pkr": str(salary_min),
            "salary_max_pkr": str(salary_max),
            "required_skills_raw": _skills_field(rng, required),
            "nice_to_have_skills_raw": _skills_field(rng, nice),
            "posted_date": posted.isoformat(),
        })
        meta[jid] = {"track": track, "required": set(required),
                     "min_years": min_years, "posted": posted}
    return rows, meta


def _gen_applications(rng: random.Random, candidates: list[dict],
                      true_skills: dict[str, set[str]], jobs: dict[str, dict]) -> list[dict]:
    """1,200 unique (candidate, job) applications with outcomes.

    Outcomes are driven by real (canonical) skill overlap and experience fit,
    plus noise, so later weeks can evaluate a ranker against them.
    """
    job_ids = sorted(jobs)
    jobs_by_track: dict[str, list[str]] = {}
    for jid in job_ids:
        jobs_by_track.setdefault(jobs[jid]["track"], []).append(jid)
    # Only jobs that are still open inside the application window.
    def window(jid: str) -> tuple[date, date]:
        posted = jobs[jid]["posted"]
        return max(posted, START_DATE), min(posted + timedelta(days=60), END_DATE)

    seen: set[tuple[str, str]] = set()
    pending = []
    while len(pending) < N_APPLICATIONS:
        cand = rng.choice(candidates)
        cid = cand["candidate_id"]
        same_track = jobs_by_track.get(cand["primary_track"], [])
        jid = rng.choice(same_track) if (same_track and rng.random() < 0.7) else rng.choice(job_ids)
        if (cid, jid) in seen:
            continue
        lo, hi = window(jid)
        if lo > hi:
            continue
        seen.add((cid, jid))
        applied = _random_date(rng, lo, hi)

        required = jobs[jid]["required"]
        overlap = len(true_skills[cid] & required) / len(required)
        exp_gap = float(cand["years_experience"]) - jobs[jid]["min_years"]
        score = 0.6 * overlap + (0.2 if exp_gap >= 0 else -0.15) + rng.gauss(0, 0.15)
        if rng.random() < 0.25:
            outcome = "no_response"
        elif score < 0.25:
            outcome = "rejected"
        elif score < 0.45:
            outcome = "shortlisted"
        elif score < 0.65:
            outcome = "interview"
        else:
            outcome = "offer"
        pending.append({"candidate_id": cid, "job_id": jid,
                        "applied_date": applied.isoformat(), "outcome": outcome,
                        "skill_overlap": f"{overlap:.2f}"})

    pending.sort(key=lambda r: (r["applied_date"], r["candidate_id"], r["job_id"]))
    rows = []
    for i, r in enumerate(pending, start=1):
        rows.append({"application_id": f"A{i:05d}", **r})
    return rows


def generate(seed: int = SEED) -> dict[str, tuple[list[str], list[dict]]]:
    """Generate all tables in memory.

    Returns ``{"candidates": (columns, rows), "jobs": ..., "applications": ...}``.
    The order of the calls below matters: changing it changes the data.
    """
    rng = random.Random(seed)
    candidates, true_skills = _gen_candidates(rng)
    jobs, job_meta = _gen_jobs(rng)
    applications = _gen_applications(rng, candidates, true_skills, job_meta)
    return {
        "candidates": (CANDIDATE_COLUMNS, sorted(candidates, key=lambda r: r["candidate_id"])),
        "jobs": (JOB_COLUMNS, sorted(jobs, key=lambda r: r["job_id"])),
        "applications": (APPLICATION_COLUMNS, sorted(applications, key=lambda r: r["application_id"])),
    }


def write_csvs(out_dir: str | Path = "data/synthetic", seed: int = SEED) -> dict[str, Path]:
    """Generate the tables and write them as ``<name>.csv`` into ``out_dir``."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, (columns, rows) in generate(seed).items():
        path = out / f"{name}.csv"
        with path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        paths[name] = path
    return paths


def sha256_of(path: str | Path) -> str:
    """Hex SHA-256 of a file (used by tests and the CLI summary)."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic matcher data.")
    parser.add_argument("--out", default="data/synthetic", help="output directory")
    parser.add_argument("--seed", type=int, default=SEED, help="random seed (default 42)")
    args = parser.parse_args(argv)
    for name, path in write_csvs(args.out, args.seed).items():
        n_rows = sum(1 for _ in path.open(encoding="utf-8")) - 1
        print(f"{path}  rows={n_rows}  sha256={sha256_of(path)[:16]}")


if __name__ == "__main__":
    main()
