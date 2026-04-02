from unittest.mock import AsyncMock, MagicMock
import pytest
from homeassistant.core import HomeAssistant

from custom_components.doglogapp.coordinator import DogLogCoordinator
from custom_components.doglogapp.const import (
    DOMAIN,
    CONF_FIREBASE_REFRESH_TOKEN,
    CONF_FIREBASE_UID,
    CONF_PACK_ID,
    EVENT_TYPE_PEE,
    EVENT_TYPE_FOOD,
)


MOCK_PACK_ID = "abc123_TestPack"
MOCK_PET_ID = "-OpTestPet001"
MOCK_FIREBASE_UID = "testuid123"
MOCK_FIREBASE_REFRESH_TOKEN = "mock-refresh-token"

MOCK_CONFIG_ENTRY_DATA = {
    CONF_FIREBASE_REFRESH_TOKEN: MOCK_FIREBASE_REFRESH_TOKEN,
    CONF_FIREBASE_UID: MOCK_FIREBASE_UID,
    CONF_PACK_ID: MOCK_PACK_ID,
}

MOCK_COORDINATOR_DATA = {
    MOCK_PET_ID: {
        "name": "Bramble",
        "last_events": {
            EVENT_TYPE_PEE: {
                "date": 1775120047,
                "comment": "quick one",
                "user_name": "Ian Duffy",
            },
            EVENT_TYPE_FOOD: {
                "date": 1775110000,
                "comment": "kibble",
                "user_name": "Ian Duffy",
            },
        },
    }
}


@pytest.fixture
def mock_coordinator(hass: HomeAssistant):
    coordinator = MagicMock(spec=DogLogCoordinator)
    coordinator.data = MOCK_COORDINATOR_DATA
    coordinator.hass = hass
    coordinator.async_request_refresh = AsyncMock()
    return coordinator
