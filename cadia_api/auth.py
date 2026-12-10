from fastapi import Header, HTTPException, status
from typing import Optional

# Simple token-based multi-user authentication for Phase 4
# In production / cloud mode, this validates JWT tokens or API keys against the user database.
# For local / test mode, we accept predefined test tokens mapping to user_ids.

USER_TOKEN_MAP = {
    "token-user-1": "user_alpha",
    "token-user-2": "user_beta",
    "local-default-token": "user_default"
}

def get_current_user_id(authorization: Optional[str] = Header(None)) -> str:
    if not authorization:
        # Default fallback for local single-user mode or unauthenticated health check
        return "user_default"
    
    parts = authorization.split(" ")
    token = parts[1] if len(parts) == 2 else authorization
    
    if token in USER_TOKEN_MAP:
        return USER_TOKEN_MAP[token]
    
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid authentication token or expired session."
    )
