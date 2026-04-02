import time
import pytest
from aioresponses import aioresponses
import aiohttp

from custom_components.doglogapp.api import DogLogApiClient
from custom_components.doglogapp.const import FIREBASE_API_KEY, FIREBASE_DB_URL


MOCK_REFRESH_TOKEN = "mock-refresh-token"
MOCK_ID_TOKEN = "mock-id-token"
MOCK_NEW_REFRESH_TOKEN = "new-refresh-token"
MOCK_UID = "testuid123"
MOCK_PACK_ID = "testuid123_TestPack"


@pytest.fixture
async def api_client() -> DogLogApiClient:
    session = aiohttp.ClientSession()
    client = DogLogApiClient(session=session, firebase_refresh_token=MOCK_REFRESH_TOKEN)
    yield client
    await session.close()


def _seed_valid_token(client: DogLogApiClient) -> None:
    """Pre-seed a non-expired token so tests can skip the refresh flow."""
    client._firebase_id_token = MOCK_ID_TOKEN
    client._token_expires_at = time.monotonic() + 3600


class TestRefreshIdToken:
    async def test_exchanges_refresh_token_for_id_token(self, api_client):
        with aioresponses() as mock:
            mock.post(
                f"https://securetoken.googleapis.com/v1/token?key={FIREBASE_API_KEY}",
                payload={"id_token": MOCK_ID_TOKEN, "refresh_token": MOCK_NEW_REFRESH_TOKEN, "user_id": MOCK_UID},
            )
            token = await api_client.refresh_id_token()
        assert token == MOCK_ID_TOKEN

    async def test_stores_new_refresh_token_and_uid(self, api_client):
        with aioresponses() as mock:
            mock.post(
                f"https://securetoken.googleapis.com/v1/token?key={FIREBASE_API_KEY}",
                payload={"id_token": MOCK_ID_TOKEN, "refresh_token": MOCK_NEW_REFRESH_TOKEN, "user_id": MOCK_UID},
            )
            await api_client.refresh_id_token()
        assert api_client._firebase_refresh_token == MOCK_NEW_REFRESH_TOKEN
        assert api_client.firebase_uid == MOCK_UID

    async def test_refreshes_when_token_is_expired(self, api_client):
        api_client._firebase_id_token = "old-token"
        api_client._token_expires_at = time.monotonic() - 1  # already expired
        with aioresponses() as mock:
            mock.post(
                f"https://securetoken.googleapis.com/v1/token?key={FIREBASE_API_KEY}",
                payload={"id_token": MOCK_ID_TOKEN, "refresh_token": MOCK_NEW_REFRESH_TOKEN, "user_id": MOCK_UID},
            )
            mock.get(
                f"{FIREBASE_DB_URL}/users/{MOCK_UID}/packs.json?auth={MOCK_ID_TOKEN}&shallow=true",
                payload={MOCK_PACK_ID: True},
            )
            result = await api_client.get_user_pack_ids(MOCK_UID)
        assert result == [MOCK_PACK_ID]
        assert api_client._firebase_id_token == MOCK_ID_TOKEN


class TestGetUserPackIds:
    async def test_returns_list_of_pack_ids(self, api_client):
        _seed_valid_token(api_client)
        with aioresponses() as mock:
            mock.get(
                f"{FIREBASE_DB_URL}/users/{MOCK_UID}/packs.json?auth={MOCK_ID_TOKEN}&shallow=true",
                payload={MOCK_PACK_ID: True},
            )
            result = await api_client.get_user_pack_ids(MOCK_UID)
        assert result == [MOCK_PACK_ID]

    async def test_returns_empty_list_when_no_packs(self, api_client):
        _seed_valid_token(api_client)
        with aioresponses() as mock:
            mock.get(
                f"{FIREBASE_DB_URL}/users/{MOCK_UID}/packs.json?auth={MOCK_ID_TOKEN}&shallow=true",
                payload=None,
            )
            result = await api_client.get_user_pack_ids(MOCK_UID)
        assert result == []


class TestGetPackName:
    async def test_returns_pack_name(self, api_client):
        _seed_valid_token(api_client)
        with aioresponses() as mock:
            mock.get(
                f"{FIREBASE_DB_URL}/packs/{MOCK_PACK_ID}/name.json?auth={MOCK_ID_TOKEN}",
                payload="TestPack",
            )
            name = await api_client.get_pack_name(MOCK_PACK_ID)
        assert name == "TestPack"


class TestGetPackPets:
    async def test_returns_pets_dict(self, api_client):
        _seed_valid_token(api_client)
        pets = {"-OpTestPet001": {"name": "Bramble", "dateCreated": 1775118644, "free": True}}
        with aioresponses() as mock:
            mock.get(
                f"{FIREBASE_DB_URL}/packs/{MOCK_PACK_ID}/pets.json?auth={MOCK_ID_TOKEN}",
                payload=pets,
            )
            result = await api_client.get_pack_pets(MOCK_PACK_ID)
        assert result == pets


class TestGetRecentEvents:
    async def test_returns_events_dict(self, api_client):
        _seed_valid_token(api_client)
        events = {"-OpEvt1": {"type": 3, "date": 1775120047, "petId": "-OpTestPet001"}}
        with aioresponses() as mock:
            mock.get(
                f'{FIREBASE_DB_URL}/packs/{MOCK_PACK_ID}/events.json?orderBy="$key"&limitToLast=100&auth={MOCK_ID_TOKEN}',
                payload=events,
            )
            result = await api_client.get_recent_events(MOCK_PACK_ID, limit=100)
        assert result == events


class TestCreateEvent:
    async def test_returns_new_event_id(self, api_client):
        _seed_valid_token(api_client)
        event = {"type": 3, "date": 1775120047, "petId": "-OpTestPet001"}
        with aioresponses() as mock:
            mock.post(
                f"{FIREBASE_DB_URL}/packs/{MOCK_PACK_ID}/events.json?auth={MOCK_ID_TOKEN}",
                payload={"name": "-OpNewEvent123"},
            )
            event_id = await api_client.create_event(MOCK_PACK_ID, event)
        assert event_id == "-OpNewEvent123"
