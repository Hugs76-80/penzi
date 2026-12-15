
from dataclasses import dataclass

from google.auth.exceptions import GoogleAuthError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from app.config import settings


@dataclass(frozen=True)
class GoogleIdentity:
    sub: str  
    email: str  


def verify(credential: str) -> GoogleIdentity | None:
    
    if not settings.google_client_id or not credential:
        return None
    try:
        claims = id_token.verify_oauth2_token(
            credential, google_requests.Request(), settings.google_client_id
        )
    except (ValueError, GoogleAuthError):
        return None
    if not claims.get("sub") or not claims.get("email") or not claims.get("email_verified"):
        return None
    return GoogleIdentity(sub=str(claims["sub"]), email=str(claims["email"]))