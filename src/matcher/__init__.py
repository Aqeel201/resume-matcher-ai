"""Smart Resume-to-Job Matching Assistant.

Week 1 ships the synthetic data generator (``matcher.data_gen``).
The other modules are documented stubs that later weeks will fill in:

- ``matcher.taxonomy`` -- skill normalisation (messy string -> canonical skill)
- ``matcher.ranking``  -- score and rank jobs for a candidate
- ``matcher.safety``   -- fairness / PII guardrails
- ``matcher.api``      -- small HTTP API around the matcher
"""

__version__ = "0.1.0"
