"""One round trip for everything a client dashboard needs on first open.

Entering a client used to fire member + simulate + policy + analysis as four
separate requests. On serverless each can land on its own cold container and
pays its own DB connect, so first paint waited on the slowest of four cold
starts. This serves all four from one invocation on one DB session; the
client seeds its per-endpoint cache from the result.
"""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from app.core.security import require_member_access
from app.db.session import get_db
from app.models.member import MemberProfile
from app.routers.analysis import analyse
from app.routers.policy import get_active
from app.routers.simulation import simulate
from app.schemas.analysis import AnalysisRequest
from app.schemas.member import MemberOut
from app.schemas.policy import PolicySnapshotOut
from app.schemas.simulation import SimulateRequest

router = APIRouter(tags=["bootstrap"])


def _try(fn):
    """A projection that can't run (e.g. self-employed -> 422) must not sink the
    other three payloads; the client just falls back to the individual call."""
    try:
        return jsonable_encoder(fn())
    except HTTPException:
        return None


@router.get("/members/{member_id}/bootstrap")
def bootstrap(
    member_id: int,
    db: Session = Depends(get_db),
    _: None = Depends(require_member_access),
):
    member = db.get(MemberProfile, member_id)
    if not member:
        raise HTTPException(404, "Member not found")
    year = date.today().year
    return {
        "year": year,
        "member": MemberOut.model_validate(member).model_dump(mode="json"),
        "simulation": _try(lambda: simulate(
            member_id, SimulateRequest(end_age=91, persist=False), Response(), db, None)),
        "analysis": _try(lambda: analyse(member_id, AnalysisRequest(), db, None)),
        "policy": _try(lambda: PolicySnapshotOut.model_validate(get_active(year, Response(), db))),
    }
