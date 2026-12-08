"""Code and token helpers. Pure functions: no database, no web."""
import hashlib
import hmac
import secrets

from app.config import settings


def generate_code() -> str:
    """A random 6-digit one-time code, e.g. '048213'."""
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_code(phone: str, purpose: str, code: str) -> str:
    """Keyed hash of a code. Tied to the phone and purpose, so a code
    issued for one cannot be replayed for another."""
    message = f"{phone}:{purpose}:{code}".encode()
    return hmac.new(settings.secret_key.encode(), message, hashlib.sha256).hexdigest()


def codes_match(stored_hash: str, candidate_hash: str) -> bool:
    return hmac.compare_digest(stored_hash, candidate_hash)  # constant time


def new_token() -> str:
    """A session token to hand to the browser (256 bits of randomness)."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Only this hash is stored, so a leaked database cannot be used to sign in."""
    return hashlib.sha256(token.encode()).hexdigest()
