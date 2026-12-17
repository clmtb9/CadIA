from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import os
import re
import secrets
from typing import Optional

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from cadia_api.storage import UserSession, get_db

# Local/test fallback tokens (disabled automatically when CADIA_AUTH_REQUIRED=true)
USER_TOKEN_MAP = {
    "token-user-1": "user_alpha",
    "token-user-2": "user_beta",
    "local-default-token": "user_default",
}

_EMAIL_RE = re.compile(r"^[^@\s]{1,120}@[^@\s.]+\.[^@\s]{2,63}$")
_PII_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,63}")
_PII_WIN_PATH_RE = re.compile(r"(?:[A-Za-z]:\\|\\\\)[A-Za-z0-9_.\-\\/]+")
_PII_LABELED_FIELD_RE = re.compile(
    r"(?i)\b(client|nom\s+du\s+client|adresse|chantier|t[ée]l[ée]phone)\s*:\s*[^\n,;—–]+"
)


def is_auth_required() -> bool:
    raw = os.environ.get("CADIA_AUTH_REQUIRED", "false").strip().lower()
    return raw in ("1", "true", "yes", "on")


def session_ttl_hours() -> int:
    raw = os.environ.get("CADIA_SESSION_HOURS", "24")
    try:
        hours = int(raw)
    except ValueError as exc:
        raise RuntimeError("CADIA_SESSION_HOURS doit être un entier.") from exc
    if hours < 1 or hours > 720:
        raise RuntimeError("CADIA_SESSION_HOURS doit être compris entre 1 et 720.")
    return hours


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def hash_password(password: str, salt_hex: Optional[str] = None) -> tuple[str, str]:
    salt = bytes.fromhex(salt_hex) if salt_hex is not None else secrets.token_bytes(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=16384,
        r=8,
        p=1,
        dklen=64,
    )
    return salt.hex(), derived.hex()


def verify_password(password: str, salt_hex: str, expected_hash_hex: str) -> bool:
    try:
        _, candidate_hex = hash_password(password, salt_hex=salt_hex)
    except ValueError:
        return False
    return hmac.compare_digest(candidate_hex, expected_hash_hex)


def validate_email(email: str) -> str:
    cleaned = email.strip().lower()
    if len(cleaned) > 255 or not _EMAIL_RE.match(cleaned):
        raise HTTPException(
            status_code=422,
            detail={
                "error_code": "E_PARAM_OUT_OF_RANGE",
                "message": "Adresse e-mail invalide.",
            },
        )
    return cleaned


def validate_password(password: str) -> None:
    if len(password) < 8 or len(password) > 256:
        raise HTTPException(
            status_code=422,
            detail={
                "error_code": "E_PARAM_OUT_OF_RANGE",
                "message": "Le mot de passe doit contenir entre 8 et 256 caractères.",
            },
        )


def extract_bearer_token(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    return parts[1].strip() if len(parts) == 2 else authorization.strip()


def issue_session_token(db: Session, user_id: str) -> tuple[str, datetime]:
    raw_token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(hours=session_ttl_hours())
    session = UserSession(
        id=f"session-{secrets.token_hex(16)}",
        user_id=user_id,
        token_hash=hash_token(raw_token),
        expires_at=expires_at,
        revoked_at=None,
        created_at=now,
    )
    db.add(session)
    db.commit()
    return raw_token, expires_at


def scrub_identifying_data(text: str) -> str:
    """Remove client emails, local file paths and labeled client/address fields before AI calls."""
    scrubbed = _PII_EMAIL_RE.sub("[EMAIL_MASQUE]", text)
    scrubbed = _PII_WIN_PATH_RE.sub("[CHEMIN_MASQUE]", scrubbed)
    scrubbed = _PII_LABELED_FIELD_RE.sub(r"\1: [DONNEE_CLIENT_MASQUEE]", scrubbed)
    return scrubbed


def get_current_user_id(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
) -> str:
    token = extract_bearer_token(authorization)
    if not token:
        if is_auth_required():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "error_code": "E_AUTH_REQUIRED",
                    "message": "Authentification requise en mode multi-utilisateurs.",
                },
            )
        return "user_default"

    token_digest = hash_token(token)
    session = db.query(UserSession).filter(UserSession.token_hash == token_digest).first()
    if session is not None:
        if session.revoked_at is not None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "error_code": "E_AUTH_REVOKED",
                    "message": "Cette session a été révoquée.",
                },
            )
        expires = session.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) >= expires:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "error_code": "E_AUTH_EXPIRED",
                    "message": "La session utilisateur a expiré.",
                },
            )
        return session.user_id

    if not is_auth_required() and token in USER_TOKEN_MAP:
        return USER_TOKEN_MAP[token]

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid authentication token or expired session.",
    )
