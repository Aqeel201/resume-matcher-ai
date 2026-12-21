"""Tests for matcher.data_gen: determinism, counts, schema, dates, messiness."""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

import pytest

from matcher import data_gen

REPO_ROOT = Path(__file__).resolve().parents[1]
COMMITTED = REPO_ROOT / "data" / "synthetic"
FILES = ["candidates", "jobs", "applications"]


def _read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="module")
def generated(tmp_path_factory) -> dict[str, Path]:
    return data_gen.write_csvs(tmp_path_factory.mktemp("run1"))


@pytest.fixture(scope="module")
def tables(generated) -> dict[str, list[dict]]:
    return {name: _read(path) for name, path in generated.items()}


# --- determinism -----------------------------------------------------------

def test_two_runs_are_byte_identical(generated, tmp_path):
    second = data_gen.write_csvs(tmp_path / "run2")
    for name in FILES:
        assert data_gen.sha256_of(generated[name]) == data_gen.sha256_of(second[name]), name


def test_committed_csvs_match_generator(generated):
    """data/synthetic/*.csv in git must be exactly what seed 42 produces."""
    for name in FILES:
        committed = COMMITTED / f"{name}.csv"
        assert committed.exists(), f"missing {committed}; run `make data`"
        assert data_gen.sha256_of(committed) == data_gen.sha256_of(generated[name]), name


def test_different_seed_gives_different_data(generated, tmp_path):
    other = data_gen.write_csvs(tmp_path / "seed7", seed=7)
    assert data_gen.sha256_of(other["candidates"]) != data_gen.sha256_of(generated["candidates"])


# --- row counts & schema ---------------------------------------------------

def test_row_counts(tables):
    assert len(tables["candidates"]) == 300
    assert len(tables["jobs"]) == 60
    assert len(tables["applications"]) == 1200


@pytest.mark.parametrize("name, columns", [
    ("candidates", data_gen.CANDIDATE_COLUMNS),
    ("jobs", data_gen.JOB_COLUMNS),
    ("applications", data_gen.APPLICATION_COLUMNS),
])
def test_schema_columns(generated, name, columns):
    with generated[name].open(encoding="utf-8") as f:
        header = f.readline().rstrip("\n").split(",")
    assert header == columns


def test_ids_unique_and_sorted(tables):
    for name, key in [("candidates", "candidate_id"), ("jobs", "job_id"),
                      ("applications", "application_id")]:
        ids = [r[key] for r in tables[name]]
        assert len(ids) == len(set(ids)), name
        assert ids == sorted(ids), name


def test_foreign_keys_and_unique_pairs(tables):
    cand_ids = {r["candidate_id"] for r in tables["candidates"]}
    job_ids = {r["job_id"] for r in tables["jobs"]}
    pairs = [(r["candidate_id"], r["job_id"]) for r in tables["applications"]]
    assert {c for c, _ in pairs} <= cand_ids
    assert {j for _, j in pairs} <= job_ids
    assert len(pairs) == len(set(pairs)), "a candidate applied to the same job twice"


def test_outcomes_are_known_values(tables):
    outcomes = {r["outcome"] for r in tables["applications"]}
    assert outcomes <= set(data_gen.OUTCOMES)
    assert len(outcomes) >= 4  # not all one class


# --- dates -----------------------------------------------------------------

def test_application_dates_cover_six_months(tables):
    dates = [date.fromisoformat(r["applied_date"]) for r in tables["applications"]]
    assert min(dates) >= date(2026, 1, 1)
    assert max(dates) <= date(2026, 6, 30)
    assert {d.month for d in dates} == {1, 2, 3, 4, 5, 6}


def test_applied_after_job_posted(tables):
    posted = {r["job_id"]: r["posted_date"] for r in tables["jobs"]}
    for r in tables["applications"]:
        assert r["applied_date"] >= posted[r["job_id"]], r["application_id"]


# --- realism: messiness & sparsity ----------------------------------------

def test_messy_skill_strings_present(tables):
    raw = [r["skills_raw"] for r in tables["candidates"]]
    raw += [r["required_skills_raw"] for r in tables["jobs"]]
    joined = "\n".join(raw)
    # alias variants for the same skill
    assert "Node.js" in joined and "NodeJS" in joined
    # at least one known typo
    assert any(t in joined for t in ["Pyhton", "Raect", "Javscript", "Dokcer", "Djnago"])
    # trailing whitespace before a separator or at the end of the field
    assert any(s.endswith(" ") or "  ," in s or " ," in s or " ;" in s for s in raw)
    # mixed separators across rows
    assert any(";" in s for s in raw) and any("|" in s for s in raw)


def test_fresh_grads_are_sparse(tables):
    fresh = [r for r in tables["candidates"] if r["is_fresh_grad"] == "true"]
    assert len(fresh) >= 150  # majority are fresh grads
    assert all(float(r["years_experience"]) <= 0.5 for r in fresh)
    assert any(r["skills_raw"] == "" for r in fresh)  # some list no skills at all


def test_cities_are_plain_synthetic_labels(tables):
    allowed = set(data_gen.CITIES) | {data_gen.REMOTE}
    assert {r["city"] for r in tables["candidates"]} <= allowed
    assert {r["city"] for r in tables["jobs"]} <= allowed


def test_no_real_personal_data(tables):
    names = {r["display_name"] for r in tables["candidates"]}
    assert all(n.startswith("Candidate ") for n in names)
    text = "".join(p.read_text(encoding="utf-8") for p in COMMITTED.glob("*.csv"))
    assert "@" not in text  # no emails
