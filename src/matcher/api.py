"""HTTP API around the matcher (stub -- planned for a later week).

Planned endpoints (e.g. with FastAPI, CPU only, no paid keys)::

    GET  /health                       -> {"status": "ok"}
    POST /match {candidate, top_k}     -> ranked jobs with explanations

Nothing is served yet; this file only documents the intended shape so the
package layout is stable from Week 1.
"""

from __future__ import annotations


def create_app():
    """Build and return the web app.

    TODO: implement once ``matcher.ranking`` is ready.
    """
    raise NotImplementedError("api.create_app is planned for a later week")
