from datetime import datetime, timezone

from jose import JWTError, jwt

from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.middleware.auth_context import get_access_token

from backend.auth import SECRET_KEY, ALGORITHM
from backend.database import SessionLocal
from backend.models import User


class TwiggyTokenVerifier(TokenVerifier):
    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            payload = jwt.decode(
                token,
                SECRET_KEY,
                algorithms=[ALGORITHM],
            )

            user_id = int(payload["sub"])

            with SessionLocal() as db:
                user = db.get(User, user_id)

                if user is None:
                    return None

            expires_at = payload.get("exp")

            if not isinstance(expires_at, int):
                return None

            if expires_at <= datetime.now(timezone.utc).timestamp():
                return None

            return AccessToken(
                token=token,
                client_id=str(user_id),
                scopes=["twiggy:commerce"],
                expires_at=expires_at,
            )

        except (JWTError, KeyError, ValueError, TypeError):
            return None


def get_user_token() -> str:
    access_token = get_access_token()

    if access_token is None:
        raise PermissionError("Authentication required")

    return access_token.token