"""Skill taxonomy and normalisation (stub -- planned for Week 2).

The synthetic data deliberately contains messy skill strings such as
``"Node.js"``, ``"NodeJS"``, ``" node "`` or the typo ``"Pyhton"``. This
module will map every such variant to one canonical skill name, so that
matching compares like with like.

Planned API::

    normalize_skill("  NodeJS ")      -> "node.js"
    parse_skills("React; nodejs|SQL") -> ["react", "node.js", "sql"]
"""

from __future__ import annotations


def normalize_skill(raw: str) -> str | None:
    """Return the canonical name for one raw skill string, or ``None`` if unknown.

    TODO (Week 2): strip/lower-case, apply an alias table, then fuzzy-match
    typos (e.g. edit distance) against the canonical list.
    """
    raise NotImplementedError("taxonomy.normalize_skill is planned for Week 2")


def parse_skills(raw_field: str) -> list[str]:
    """Split a raw skills field (mixed ``,`` ``;`` ``|`` ``/`` separators) into canonical skills.

    TODO (Week 2): split on any separator, call :func:`normalize_skill`,
    drop unknowns and duplicates, keep a stable order.
    """
    raise NotImplementedError("taxonomy.parse_skills is planned for Week 2")
