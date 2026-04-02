import logging
import time
import aiohttp

from .const import FIREBASE_API_KEY, FIREBASE_DB_URL

_LOGGER = logging.getLogger(__name__)
_TIMEOUT = aiohttp.ClientTimeout(total=10)
_TOKEN_TTL_SECONDS = 3600  # Firebase ID tokens expire after 1 hour
_TOKEN_REFRESH_BUFFER_SECONDS = 300  # Refresh 5 minutes before expiry


class DogLogApiClient:
    def __init__(self, session: aiohttp.ClientSession, firebase_refresh_token: str) -> None:
        self._session = session
        self._firebase_refresh_token = firebase_refresh_token
        self._firebase_id_token: str | None = None
        self._token_expires_at: float = 0.0
        self.firebase_uid: str | None = None

    async def refresh_id_token(self) -> str:
        url = f"https://securetoken.googleapis.com/v1/token?key={FIREBASE_API_KEY}"
        payload = {
            "grant_type": "refresh_token",
            "refresh_token": self._firebase_refresh_token,
        }
        async with self._session.post(url, json=payload, timeout=_TIMEOUT) as resp:
            resp.raise_for_status()
            data = await resp.json()
        self._firebase_id_token = data["id_token"]
        self._firebase_refresh_token = data["refresh_token"]
        self._token_expires_at = time.monotonic() + _TOKEN_TTL_SECONDS - _TOKEN_REFRESH_BUFFER_SECONDS
        self.firebase_uid = data.get("user_id")
        return self._firebase_id_token

    async def _get_id_token(self) -> str:
        if self._firebase_id_token is None or time.monotonic() >= self._token_expires_at:
            await self.refresh_id_token()
        return self._firebase_id_token

    async def get_user_pack_ids(self, user_id: str) -> list[str]:
        token = await self._get_id_token()
        url = f"{FIREBASE_DB_URL}/users/{user_id}/packs.json?auth={token}&shallow=true"
        async with self._session.get(url, timeout=_TIMEOUT) as resp:
            resp.raise_for_status()
            data = await resp.json()
        return list(data.keys()) if data else []

    async def get_pack_name(self, pack_id: str) -> str:
        token = await self._get_id_token()
        url = f"{FIREBASE_DB_URL}/packs/{pack_id}/name.json?auth={token}"
        async with self._session.get(url, timeout=_TIMEOUT) as resp:
            resp.raise_for_status()
            return await resp.json() or pack_id

    async def get_pack_pets(self, pack_id: str) -> dict:
        token = await self._get_id_token()
        url = f"{FIREBASE_DB_URL}/packs/{pack_id}/pets.json?auth={token}"
        async with self._session.get(url, timeout=_TIMEOUT) as resp:
            resp.raise_for_status()
            return await resp.json() or {}

    async def get_recent_events(self, pack_id: str, limit: int = 100) -> dict:
        token = await self._get_id_token()
        # orderBy="$key" uses push-ID natural ordering (time-based) without
        # requiring a Firebase index on the date field (which we can't add).
        url = (
            f'{FIREBASE_DB_URL}/packs/{pack_id}/events.json'
            f'?orderBy="$key"&limitToLast={limit}&auth={token}'
        )
        async with self._session.get(url, timeout=_TIMEOUT) as resp:
            resp.raise_for_status()
            return await resp.json() or {}

    async def create_event(self, pack_id: str, event: dict) -> str:
        token = await self._get_id_token()
        url = f"{FIREBASE_DB_URL}/packs/{pack_id}/events.json?auth={token}"
        async with self._session.post(url, json=event, timeout=_TIMEOUT) as resp:
            resp.raise_for_status()
            data = await resp.json()
        return data["name"]
