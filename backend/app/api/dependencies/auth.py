import logging
from functools import lru_cache
from typing import Any

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from jwt.exceptions import InvalidTokenError, PyJWKClientError

from app.config import settings

logger = logging.getLogger(__name__)

bearer_scheme = HTTPBearer(auto_error=False)

EVAL_TOKEN_ISSUER = "twiggy-eval"


@lru_cache(maxsize=1)
def get_jwks_client() -> PyJWKClient:
    if not settings.clerk_jwks_url:
        raise ValueError("CLERK_JWKS_URL is not configured.")

    return PyJWKClient(settings.clerk_jwks_url)


def _verify_eval_token(token: str) -> dict[str, Any] | None:
    if not settings.mcp_token_pepper:
        return None
    try:
        claims = jwt.decode(
            token,
            settings.mcp_token_pepper,
            algorithms=["HS256"],
            issuer=EVAL_TOKEN_ISSUER,
            options={"require": ["exp", "iss", "sub"]},
        )
        return claims
    except InvalidTokenError:
        return None


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, Any]:

    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials

    # 1. Try lightweight HS256 eval/MCP token first (fast, no JWKS call)
    eval_claims = _verify_eval_token(token)
    if eval_claims is not None:
        return eval_claims

    # 2. Existing Clerk RS256 verification (unchanged)
    if not settings.clerk_issuer or not settings.clerk_jwks_url:
        raise HTTPException(
            status_code=503,
            detail="Authentication service is not configured.",
        )

    try:
        signing_key = get_jwks_client().get_signing_key_from_jwt(token)

        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            issuer=settings.clerk_issuer,
            options={
                "require": ["exp", "iss", "sub"],
                "verify_aud": False,
            },
        )

        return claims

    except jwt.ExpiredSignatureError:
        logger.warning("Clerk JWT verification failed: token expired.")

    except jwt.InvalidIssuerError:
        logger.error("Clerk JWT verification failed: issuer mismatch.")

    except jwt.InvalidSignatureError:
        logger.error("Clerk JWT verification failed: invalid signature.")

    except PyJWKClientError:
        logger.exception("Clerk JWKS lookup failed.")

    except InvalidTokenError:
        logger.exception("Clerk JWT verification failed: invalid token.")

    except ValueError:
        logger.exception("Clerk authentication configuration error.")

    raise HTTPException(
        status_code=401,
        detail="Invalid or expired authentication token.",
        headers={"WWW-Authenticate": "Bearer"},
    )