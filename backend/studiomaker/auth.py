"""Verify Amazon Cognito access tokens (OAuth2 bearer tokens from the frontend)."""
from dataclasses import dataclass

import jwt
from fastapi import Header, HTTPException

from . import config

_issuer = f"https://cognito-idp.{config.COGNITO_REGION}.amazonaws.com/{config.COGNITO_USER_POOL_ID}"
_jwks = jwt.PyJWKClient(f"{_issuer}/.well-known/jwks.json", cache_keys=True, lifespan=3600)


@dataclass
class User:
    sub: str
    username: str


def current_user(authorization: str = Header(default="")) -> User:
    if not config.COGNITO_USER_POOL_ID:  # local development without Cognito
        return User(sub="local", username="local")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="Not signed in")
    try:
        key = _jwks.get_signing_key_from_jwt(token).key
        # Cognito access tokens carry client_id instead of aud, so check it explicitly
        claims = jwt.decode(token, key, algorithms=["RS256"], issuer=_issuer,
                            options={"verify_aud": False, "require": ["exp", "sub", "token_use"]})
    except jwt.PyJWTError as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {e}") from e
    if claims["token_use"] != "access" or claims.get("client_id") != config.COGNITO_CLIENT_ID:
        raise HTTPException(status_code=401, detail="Invalid token")
    return User(sub=claims["sub"], username=claims.get("username", claims["sub"]))
