import pytest
from unittest.mock import AsyncMock, MagicMock
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.doglogapp.coordinator import DogLogCoordinator, get_display_type
from custom_components.doglogapp.const import (
    EVENT_TYPE_FOOD,
    EVENT_TYPE_PEE,
    EVENT_TYPE_WATER,
)


class TestGetDisplayType:
    def test_returns_type_when_type_is_nonzero(self):
        event = {"type": EVENT_TYPE_PEE, "typeV2": 99}
        assert get_display_type(event) == EVENT_TYPE_PEE

    def test_returns_type_v2_when_type_is_zero(self):
        event = {"type": 0, "typeV2": EVENT_TYPE_WATER}
        assert get_display_type(event) == EVENT_TYPE_WATER

    def test_returns_zero_when_type_is_zero_and_no_type_v2(self):
        event = {"type": 0}
        assert get_display_type(event) == EVENT_TYPE_FOOD  # 0 == FOOD


class TestDogLogCoordinator:
    @pytest.fixture
    def mock_client(self):
        client = MagicMock()
        client.get_pack_pets = AsyncMock(return_value={
            "-OpTestPet001": {"name": "Bramble", "dateCreated": 1775118644},
        })
        client.get_recent_events = AsyncMock(return_value={
            "-OpEvt1": {
                "type": EVENT_TYPE_PEE,
                "date": 1775120047,
                "petId": "-OpTestPet001",
                "comment": "quick one",
                "userName": "Ian Duffy",
            },
            "-OpEvt2": {
                "type": EVENT_TYPE_PEE,
                "date": 1775115000,
                "petId": "-OpTestPet001",
                "comment": "older",
                "userName": "Ian Duffy",
            },
            "-OpEvt3": {
                "type": EVENT_TYPE_FOOD,
                "date": 1775110000,
                "petId": "-OpTestPet001",
                "comment": "kibble",
                "userName": "Ian Duffy",
            },
        })
        return client

    async def test_builds_pet_data_with_last_events(self, hass, mock_client):
        coordinator = DogLogCoordinator(hass, mock_client, "testuid123_TestPack")
        data = await coordinator._async_update_data()

        assert "-OpTestPet001" in data
        assert data["-OpTestPet001"]["name"] == "Bramble"

    async def test_keeps_most_recent_event_per_type(self, hass, mock_client):
        coordinator = DogLogCoordinator(hass, mock_client, "testuid123_TestPack")
        data = await coordinator._async_update_data()

        pee_event = data["-OpTestPet001"]["last_events"][EVENT_TYPE_PEE]
        assert pee_event["date"] == 1775120047

    async def test_skips_invisible_events(self, hass, mock_client):
        mock_client.get_recent_events = AsyncMock(return_value={
            "-OpEvt1": {
                "type": EVENT_TYPE_PEE,
                "date": 1775120047,
                "petId": "-OpTestPet001",
                "visible": False,
                "comment": "",
                "userName": "Ian Duffy",
            },
        })
        coordinator = DogLogCoordinator(hass, mock_client, "testuid123_TestPack")
        data = await coordinator._async_update_data()
        assert EVENT_TYPE_PEE not in data["-OpTestPet001"]["last_events"]

    async def test_raises_update_failed_on_api_error(self, hass, mock_client):
        mock_client.get_pack_pets = AsyncMock(side_effect=Exception("network error"))
        coordinator = DogLogCoordinator(hass, mock_client, "testuid123_TestPack")
        with pytest.raises(UpdateFailed):
            await coordinator._async_update_data()
