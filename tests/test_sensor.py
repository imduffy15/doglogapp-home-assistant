from datetime import datetime, timezone
import pytest

from homeassistant.components.sensor import SensorDeviceClass

from custom_components.doglogapp.sensor import DogLogEventSensor
from custom_components.doglogapp.const import (
    DOMAIN, EVENT_TYPE_PEE, EVENT_TYPE_WALK,
)
from tests.conftest import (
    MOCK_COORDINATOR_DATA,
    MOCK_PACK_ID,
    MOCK_PET_ID,
)


class TestDogLogEventSensor:
    @pytest.fixture
    def pee_sensor(self, mock_coordinator):
        return DogLogEventSensor(mock_coordinator, MOCK_PET_ID, MOCK_PACK_ID, EVENT_TYPE_PEE)

    @pytest.fixture
    def walk_sensor(self, mock_coordinator):
        return DogLogEventSensor(mock_coordinator, MOCK_PET_ID, MOCK_PACK_ID, EVENT_TYPE_WALK)

    def test_device_class_is_timestamp(self, pee_sensor):
        assert pee_sensor.device_class == SensorDeviceClass.TIMESTAMP

    def test_unique_id_includes_pack_pet_and_event_type(self, pee_sensor):
        assert MOCK_PACK_ID in pee_sensor.unique_id
        assert MOCK_PET_ID in pee_sensor.unique_id
        assert "pee" in pee_sensor.unique_id

    def test_name_is_human_readable(self, pee_sensor):
        assert pee_sensor.name == "Last Pee"

    def test_native_value_returns_utc_datetime(self, pee_sensor):
        value = pee_sensor.native_value
        assert isinstance(value, datetime)
        assert value.tzinfo == timezone.utc
        assert value == datetime.fromtimestamp(1775120047, tz=timezone.utc)

    def test_native_value_is_none_when_no_event(self, walk_sensor):
        # MOCK_COORDINATOR_DATA has no walk event
        assert walk_sensor.native_value is None

    def test_extra_state_attributes_include_notes_and_user(self, pee_sensor):
        attrs = pee_sensor.extra_state_attributes
        assert attrs["notes"] == "quick one"
        assert attrs["logged_by"] == "Ian Duffy"

    def test_device_info_identifies_by_pack_and_pet(self, pee_sensor):
        info = pee_sensor.device_info
        assert (DOMAIN, f"{MOCK_PACK_ID}_{MOCK_PET_ID}") in info["identifiers"]
        assert info["name"] == "Bramble"
        assert info["manufacturer"] == "DogLog"
