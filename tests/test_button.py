from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from custom_components.doglogapp.button import DogLogEventButton
from custom_components.doglogapp.const import BUTTON_EVENT_TYPES, DOMAIN, EVENT_TYPE_PEE
from homeassistant.exceptions import HomeAssistantError
from tests.conftest import (
    MOCK_CONFIG_ENTRY_DATA,
    MOCK_COORDINATOR_DATA,
    MOCK_FIREBASE_UID,
    MOCK_PACK_ID,
    MOCK_PET_ID,
)
from pytest_homeassistant_custom_component.common import MockConfigEntry


class TestDogLogEventButtonProperties:
    @pytest.fixture
    def pee_button(self, mock_coordinator):
        return DogLogEventButton(
            mock_coordinator, MOCK_PET_ID, MOCK_PACK_ID, MOCK_FIREBASE_UID, EVENT_TYPE_PEE
        )

    def test_unique_id_includes_pack_pet_event_type_and_button_suffix(self, pee_button):
        assert MOCK_PACK_ID in pee_button.unique_id
        assert MOCK_PET_ID in pee_button.unique_id
        assert "pee" in pee_button.unique_id
        assert "button" in pee_button.unique_id

    def test_name_includes_pet_and_event(self, pee_button):
        assert pee_button.name == "Bramble Log Pee"

    def test_device_info_links_to_pet_device(self, pee_button):
        info = pee_button.device_info
        assert (DOMAIN, f"{MOCK_PACK_ID}_{MOCK_PET_ID}") in info["identifiers"]
        assert info["name"] == "Bramble"
        assert info["manufacturer"] == "DogLog"


class TestDogLogEventButtonPress:
    @pytest.fixture
    def pee_button(self, mock_coordinator):
        mock_coordinator.client = MagicMock()
        mock_coordinator.pack_id = MOCK_PACK_ID
        btn = DogLogEventButton(
            mock_coordinator, MOCK_PET_ID, MOCK_PACK_ID, MOCK_FIREBASE_UID, EVENT_TYPE_PEE
        )
        btn.coordinator.client.create_event = AsyncMock(return_value="-NewEventId")
        return btn

    async def test_async_press_creates_event_with_correct_fields(self, pee_button):
        await pee_button.async_press()

        pee_button.coordinator.client.create_event.assert_called_once()
        pack_id_arg, event_arg = pee_button.coordinator.client.create_event.call_args[0]
        assert pack_id_arg == MOCK_PACK_ID
        assert event_arg["type"] == EVENT_TYPE_PEE
        assert event_arg["petId"] == MOCK_PET_ID
        assert event_arg["pet"] == "Bramble"
        assert event_arg["user"] == MOCK_FIREBASE_UID
        assert event_arg["userName"] == "Home Assistant"
        assert event_arg["visible"] is True
        assert event_arg["photoEvent"] is False

    async def test_async_press_triggers_coordinator_refresh(self, pee_button):
        await pee_button.async_press()

        pee_button.coordinator.async_request_refresh.assert_called_once()

    async def test_async_press_raises_home_assistant_error_on_failure(self, pee_button):
        pee_button.coordinator.client.create_event = AsyncMock(side_effect=Exception("network error"))

        with pytest.raises(HomeAssistantError):
            await pee_button.async_press()

        pee_button.coordinator.async_request_refresh.assert_not_called()


class TestButtonPlatformSetup:
    @pytest.fixture(autouse=True)
    def auto_enable_custom_integrations(self, enable_custom_integrations):
        yield

    @pytest.fixture
    def mock_client(self):
        client = MagicMock()
        client.get_pack_pets = AsyncMock(return_value={
            MOCK_PET_ID: {"name": "Bramble", "dateCreated": 1775118644},
        })
        client.get_recent_events = AsyncMock(return_value={})
        client.create_event = AsyncMock(return_value="-OpNewEvent123")
        return client

    @pytest.fixture
    def mock_coordinator_instance(self, mock_client):
        coordinator = MagicMock()
        coordinator.data = MOCK_COORDINATOR_DATA
        coordinator.client = mock_client
        coordinator.pack_id = MOCK_PACK_ID
        coordinator.async_config_entry_first_refresh = AsyncMock()
        coordinator.async_request_refresh = AsyncMock()
        return coordinator

    async def test_creates_one_button_per_event_type(self, hass, mock_client, mock_coordinator_instance):
        with (
            patch("custom_components.doglogapp.DogLogApiClient", return_value=mock_client),
            patch("custom_components.doglogapp.DogLogCoordinator", return_value=mock_coordinator_instance),
        ):
            entry = MockConfigEntry(domain=DOMAIN, data=MOCK_CONFIG_ENTRY_DATA)
            entry.add_to_hass(hass)
            await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()

        button_entities = hass.states.async_entity_ids("button")
        assert len(button_entities) == len(BUTTON_EVENT_TYPES)
