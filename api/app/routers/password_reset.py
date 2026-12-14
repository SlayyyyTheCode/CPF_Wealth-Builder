"""Self-service password reset for a client profile, by emailed one-time link."""
import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.core import mailer
from app.core.config import settings
from app.core.security import hash_password
from app.db.session import get_db
from app.models.auth_attempt import PasswordAttempt
from app.models.member import MemberProfile
from app.models.password_reset import PasswordResetToken

router = APIRouter(tags=["password-reset"])
logger = logging.getLogger("app.password_reset")

_TTL = timedelta(minutes=30)
_MAX_PER_HOUR = 3  # stops the button being used to flood someone's inbox


def _now() -> datetime:  # naive UTC, matching the column defaults
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class ResetConfirm(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    # bcrypt only reads the first 72 bytes
    password: str = Field(min_length=8, max_length=72)


@router.post("/members/{member_id}/forgot-password")
def forgot_password(member_id: int, db: Session = Depends(get_db)):
    if not mailer.mail_configured():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            "Password reset by email isn't set up yet. Ask the administrator.")
    m = db.get(MemberProfile, member_id)
    if not m:
        raise HTTPException(404, "Member not found")
    if not m.password_hash or not m.email:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "No reset email is on file for this client. Ask the administrator.")
    recent = db.scalar(
        select(func.count()).select_from(PasswordResetToken).where(
            PasswordResetToken.member_id == member_id,
            PasswordResetToken.created_at >= _now() - timedelta(hours=1),
        )
    )
    if (recent or 0) >= _MAX_PER_HOUR:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            "Too many reset emails requested. Try again in an hour.")
    token = secrets.token_urlsafe(32)
    row = PasswordResetToken(member_id=member_id, token_hash=_digest(token),
                             created_at=_now(), expires_at=_now() + _TTL)
    db.add(row)
    db.commit()
    # In the #fragment so the token never reaches server or proxy logs.
    link = f"{settings.APP_BASE_URL.rstrip('/')}/reset-password#token={token}"
    try:
        mailer.send_email(
            m.email,
            "Reset your CPF Builder password",
            f"A password reset was requested for your CPF Builder profile.\n\n"
            f"Set a new password here (valid for 30 minutes, one use):\n{link}\n\n"
            f"If you didn't ask for this, ignore this email; your password is unchanged.\n",
        )
    except Exception:
        logger.exception("reset email failed", extra={"member_id": member_id})
        db.delete(row)
        db.commit()
        raise HTTPException(status.HTTP_502_BAD_GATEWAY,
                            "Couldn't send the email. Please try again later.")
    return {"sent": True}


@router.post("/password-reset/confirm")
def confirm_reset(payload: ResetConfirm, db: Session = Depends(get_db)):
    digest = _digest(payload.token)
    # Claim the token in one statement so two concurrent requests can't both use it.
    claimed = db.execute(
        update(PasswordResetToken)
        .where(PasswordResetToken.token_hash == digest,
               PasswordResetToken.used_at.is_(None),
               PasswordResetToken.expires_at > _now())
        .values(used_at=_now())
    )
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "This reset link is invalid or has expired. Request a new one.")
    member_id = db.scalar(
        select(PasswordResetToken.member_id).where(PasswordResetToken.token_hash == digest))
    db.get(MemberProfile, member_id).password_hash = hash_password(payload.password)
    db.execute(delete(PasswordAttempt).where(PasswordAttempt.member_id == member_id))
    db.execute(delete(PasswordResetToken).where(
        PasswordResetToken.member_id == member_id, PasswordResetToken.token_hash != digest))
    db.commit()
    return {"reset": True, "member_id": member_id}
