from datetime import datetime, timezone

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, SENSOR_EVENT_TYPES, EVENT_TYPE_NAMES, CONF_PACK_ID
from .coordinator import DogLogCoordinator
from .entity import DogLogEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: DogLogCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = [
        DogLogEventSensor(coordinator, pet_id, entry.data[CONF_PACK_ID], event_type)
        for pet_id in coordinator.data
        for event_type in SENSOR_EVENT_TYPES
    ]
    async_add_entities(entities)


class DogLogEventSensor(DogLogEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(
        self,
        coordinator: DogLogCoordinator,
        pet_id: str,
        pack_id: str,
        event_type: int,
    ) -> None:
        super().__init__(coordinator, pet_id, pack_id)
        self._event_type = event_type
        event_name = EVENT_TYPE_NAMES.get(event_type, str(event_type))
        self._attr_unique_id = f"{DOMAIN}_{pack_id}_{pet_id}_{event_name}"
        self._attr_name = f"Last {event_name.replace('_', ' ').title()}"

    @property
    def native_value(self) -> datetime | None:
        last_event = (
            self.coordinator.data[self._pet_id]["last_events"].get(self._event_type)
        )
        if last_event is None:
            return None
        return datetime.fromtimestamp(last_event["date"], tz=timezone.utc)

    @property
    def extra_state_attributes(self) -> dict:
        last_event = (
            self.coordinator.data[self._pet_id]["last_events"].get(self._event_type)
        )
        if last_event is None:
            return {}
        return {
            "notes": last_event.get("comment"),
            "logged_by": last_event.get("user_name"),
        }
