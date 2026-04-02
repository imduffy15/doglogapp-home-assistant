import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.doglogapp.const import (
    DOMAIN,
    EVENT_TYPE_PEE,
    CONF_FIREBASE_REFRESH_TOKEN,
    CONF_FIREBASE_UID,
    CONF_PACK_ID,
)
from tests.conftest import (
    MOCK_CONFIG_ENTRY_DATA,
    MOCK_COORDINATOR_DATA,
    MOCK_PACK_ID,
    MOCK_PET_ID,
)


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
def mock_client():
    client = MagicMock()
    client.get_pack_pets = AsyncMock(return_value={
        MOCK_PET_ID: {"name": "Bramble", "dateCreated": 1775118644},
    })
    client.get_recent_events = AsyncMock(return_value={})
    client.create_event = AsyncMock(return_value="-OpNewEvent123")
    return client


@pytest.fixture
def mock_coordinator_instance(mock_client):
    coordinator = MagicMock()
    coordinator.data = MOCK_COORDINATOR_DATA
    coordinator.client = mock_client
    coordinator.pack_id = MOCK_PACK_ID
    coordinator.async_config_entry_first_refresh = AsyncMock()
    coordinator.async_request_refresh = AsyncMock()
    return coordinator


class TestLogEventService:
    async def test_log_event_calls_create_event(self, hass, mock_client, mock_coordinator_instance):
        with (
            patch("custom_components.doglogapp.DogLogApiClient", return_value=mock_client),
            patch("custom_components.doglogapp.DogLogCoordinator", return_value=mock_coordinator_instance),
        ):
            entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG_ENTRY_DATA)
            entry.add_to_hass(hass)
            await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()

            await hass.services.async_call(
                DOMAIN,
                "log_event",
                {"event_type": "pee"},
                blocking=True,
            )

        mock_client.create_event.assert_called_once()
        call_args = mock_client.create_event.call_args[0]
        event = call_args[1]
        assert event["type"] == EVENT_TYPE_PEE
        assert event["petId"] == MOCK_PET_ID

    async def test_log_event_fires_ha_event(self, hass, mock_client, mock_coordinator_instance):
        events = []
        hass.bus.async_listen("doglogapp_event_logged", lambda e: events.append(e))

        with (
            patch("custom_components.doglogapp.DogLogApiClient", return_value=mock_client),
            patch("custom_components.doglogapp.DogLogCoordinator", return_value=mock_coordinator_instance),
        ):
            entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG_ENTRY_DATA)
            entry.add_to_hass(hass)
            await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()

            await hass.services.async_call(
                DOMAIN, "log_event", {"event_type": "pee"}, blocking=True
            )
            await hass.async_block_till_done()

        assert len(events) == 1
        assert events[0].data["event_type"] == EVENT_TYPE_PEE

    async def test_log_event_resolves_pet_from_device_id(self, hass, mock_client, mock_coordinator_instance):
        entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG_ENTRY_DATA)
        entry.add_to_hass(hass)
        registry = dr.async_get(hass)
        device = registry.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(DOMAIN, MOCK_PACK_ID, MOCK_PET_ID)},
            name="Bramble",
        )
        with (
            patch("custom_components.doglogapp.DogLogApiClient", return_value=mock_client),
            patch("custom_components.doglogapp.DogLogCoordinator", return_value=mock_coordinator_instance),
        ):
            await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()

            await hass.services.async_call(
                DOMAIN,
                "log_event",
                {"event_type": "pee", "device_id": device.id},
                blocking=True,
            )

        mock_client.create_event.assert_called_once()
        event = mock_client.create_event.call_args[0][1]
        assert event["petId"] == MOCK_PET_ID

    async def test_unknown_event_type_does_not_call_create_event(self, hass, mock_client, mock_coordinator_instance, caplog):
        with (
            patch("custom_components.doglogapp.DogLogApiClient", return_value=mock_client),
            patch("custom_components.doglogapp.DogLogCoordinator", return_value=mock_coordinator_instance),
        ):
            entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG_ENTRY_DATA)
            entry.add_to_hass(hass)
            await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()

            await hass.services.async_call(
                DOMAIN, "log_event", {"event_type": "teleportation"}, blocking=True
            )

        mock_client.create_event.assert_not_called()
        assert "Unknown event type" in caplog.text


class TestUnloadEntry:
    async def test_unload_removes_service(self, hass, mock_client, mock_coordinator_instance):
        with (
            patch("custom_components.doglogapp.DogLogApiClient", return_value=mock_client),
            patch("custom_components.doglogapp.DogLogCoordinator", return_value=mock_coordinator_instance),
        ):
            entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG_ENTRY_DATA)
            entry.add_to_hass(hass)
            await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()

        assert hass.services.has_service(DOMAIN, "log_event")

        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()

        assert not hass.services.has_service(DOMAIN, "log_event")
