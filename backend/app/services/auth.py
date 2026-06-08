import asyncio
import json
import re
import secrets
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import create_access_token, get_password_hash, verify_password
from app.db.models.user import User
from app.repositories.users import UserRepository
from app.schemas.auth import RegisterRequest, Token

GOOGLE_TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"
GOOGLE_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}
GMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@gmail\.com$")


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.user_repository = UserRepository(session)

    async def register(self, payload: RegisterRequest) -> User:
        existing_by_email = await self.user_repository.get_by_email(payload.email)
        if existing_by_email:
            raise ValueError("Email already in use")

        existing_by_username = await self.user_repository.get_by_username(payload.username)
        if existing_by_username:
            raise ValueError("Username already in use")

        role = await self.user_repository.get_role_by_name(payload.role_name)
        if role is None:
            raise ValueError(f"Role '{payload.role_name}' not found")

        user = User(
            email=payload.email,
            username=payload.username,
            hashed_password=get_password_hash(payload.password),
            role_id=role.id,
            is_active=True,
        )
        created = await self.user_repository.create_user(user)
        await self.session.commit()
        return created

    async def authenticate(self, username: str, password: str) -> User | None:
        user = await self.user_repository.get_by_username(username)
        if user is None:
            return None
        if not user.is_active:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        return user

    async def authenticate_google(self, credential: str) -> User:
        token_payload = await self._verify_google_credential(credential)

        email = str(token_payload.get("email", "")).strip().lower()
        if not email:
            raise ValueError("Google account email not provided")

        email_verified = str(token_payload.get("email_verified", "")).strip().lower() == "true"
        if not email_verified:
            raise ValueError("Google account email is not verified")

        user = await self.user_repository.get_by_email(email)
        if user is None:
            user = await self._register_google_user(email=email, token_payload=token_payload)
            await self.session.commit()

        if not user.is_active:
            raise ValueError("User account is inactive")

        return user

    async def authenticate_google_email(self, email: str) -> User:
        normalized_email = email.strip().lower()
        if not normalized_email:
            raise ValueError("Email is required")
        if not GMAIL_RE.match(normalized_email):
            raise ValueError("Use a valid Gmail address")

        user = await self.user_repository.get_by_email(normalized_email)
        if user is None:
            user = await self._register_google_user(email=normalized_email, token_payload={})
            await self.session.commit()

        if not user.is_active:
            raise ValueError("User account is inactive")

        return user

    def build_token(self, user: User) -> Token:
        access_token = create_access_token(subject=user.username)
        return Token(access_token=access_token)

    async def _verify_google_credential(self, credential: str) -> dict[str, str]:
        token_payload = await self._fetch_google_tokeninfo(credential)

        issuer = str(token_payload.get("iss", "")).strip()
        if issuer not in GOOGLE_ISSUERS:
            raise ValueError("Invalid Google token issuer")

        subject = str(token_payload.get("sub", "")).strip()
        if not subject:
            raise ValueError("Google token missing subject")

        expected_client_id = settings.google_client_id.strip()
        audience = str(token_payload.get("aud", "")).strip()
        if expected_client_id and audience != expected_client_id:
            raise ValueError("Google token audience mismatch")

        return token_payload

    async def _fetch_google_tokeninfo(self, credential: str) -> dict[str, str]:
        def fetch() -> dict[str, str]:
            query = urlencode({"id_token": credential})
            request_url = f"{GOOGLE_TOKENINFO_URL}?{query}"
            with urlopen(request_url, timeout=8) as response:  # noqa: S310 - trusted Google endpoint
                payload = response.read().decode("utf-8")
                decoded = json.loads(payload)
                if not isinstance(decoded, dict):
                    raise ValueError("Unexpected Google token response")
                return decoded

        try:
            return await asyncio.to_thread(fetch)
        except HTTPError as exc:
            raise ValueError("Google token is invalid or expired") from exc
        except (URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise ValueError("Failed to validate Google token. Check internet connection.") from exc

    async def _register_google_user(self, email: str, token_payload: dict[str, str]) -> User:
        role_name = settings.google_auto_register_role.strip() or "employee"
        role = await self.user_repository.get_role_by_name(role_name)
        if role is None:
            role = await self.user_repository.get_role_by_name("employee")
        if role is None:
            role = await self.user_repository.get_role_by_name("admin")
        if role is None:
            raise ValueError("Cannot register Google user: required role not found")

        base_username = self._build_base_username(email=email, token_payload=token_payload)
        username = await self._ensure_unique_username(base_username)

        user = User(
            email=email,
            username=username,
            hashed_password=get_password_hash(secrets.token_urlsafe(32)),
            role_id=role.id,
            is_active=True,
        )
        return await self.user_repository.create_user(user)

    async def _ensure_unique_username(self, base_username: str) -> str:
        if not await self.user_repository.get_by_username(base_username):
            return base_username

        suffix = 1
        while True:
            candidate = f"{base_username}{suffix}"
            if not await self.user_repository.get_by_username(candidate):
                return candidate
            suffix += 1

    def _build_base_username(self, email: str, token_payload: dict[str, str]) -> str:
        local_part = email.split("@", 1)[0].strip().lower()
        normalized = re.sub(r"[^a-z0-9._-]+", "-", local_part)
        normalized = normalized.strip(".-_")
        if len(normalized) >= 3:
            return normalized[:80]

        sub = str(token_payload.get("sub", "")).strip()
        if sub:
            return f"google-{sub}"[:80]

        return f"google-user-{secrets.token_hex(4)}"[:80]
