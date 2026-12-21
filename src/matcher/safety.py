"""Safety and fairness guardrails (stub -- planned for a later week).

Goals:
- never use protected attributes (gender, religion, age, ...) as ranking features;
- strip or mask PII (phone numbers, emails, CNIC numbers) from free text before it
  is logged or shown;
- produce a short, human-readable explanation for every recommendation.
"""

from __future__ import annotations


def redact_pii(text: str) -> str:
    """Mask emails, phone numbers and CNIC-like numbers in ``text``.

    TODO: regex-based redaction with unit tests.
    """
    raise NotImplementedError("safety.redact_pii is planned for a later week")


def check_features(feature_names: list[str]) -> None:
    """Raise ``ValueError`` if a protected attribute is used as a ranking feature.

    TODO: maintain a deny-list and call this from the ranking pipeline.
    """
    raise NotImplementedError("safety.check_features is planned for a later week")
