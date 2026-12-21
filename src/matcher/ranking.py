"""Candidate-to-job scoring and ranking (stub -- planned for Week 3).

Idea: turn each candidate and job into a skill vector (via
``matcher.taxonomy``), score with simple, explainable signals first
(skill overlap / Jaccard, TF-IDF cosine, experience fit, city or remote fit),
then evaluate against the synthetic application outcomes.
"""

from __future__ import annotations


def score(candidate: dict, job: dict) -> float:
    """Return a match score in ``[0, 1]`` for one candidate/job pair.

    TODO (Week 3): weighted mix of skill overlap, experience fit and location fit.
    """
    raise NotImplementedError("ranking.score is planned for Week 3")


def rank_jobs(candidate: dict, jobs: list[dict], top_k: int = 10) -> list[tuple[str, float]]:
    """Return the ``top_k`` ``(job_id, score)`` pairs for a candidate, best first.

    TODO (Week 3): call :func:`score` for every job and sort with a stable tie-break.
    """
    raise NotImplementedError("ranking.rank_jobs is planned for Week 3")
