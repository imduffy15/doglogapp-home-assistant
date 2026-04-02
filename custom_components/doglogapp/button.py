from datetime import datetime, timezone

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import BUTTON_EVENT_TYPES, CONF_FIREBASE_UID, CONF_PACK_ID, DOMAIN, EVENT_TYPE_NAMES
from .coordinator import DogLogCoordinator
from .entity import DogLogEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: DogLogCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = [
        DogLogEventButton(
            coordinator, pet_id, entry.data[CONF_PACK_ID], entry.data[CONF_FIREBASE_UID], event_type
        )
        for pet_id in coordinator.data
        for event_type in BUTTON_EVENT_TYPES
    ]
    async_add_entities(entities)


class DogLogEventButton(DogLogEntity, ButtonEntity):
    _attr_has_entity_name = False

    def __init__(
        self,
        coordinator: DogLogCoordinator,
        pet_id: str,
        pack_id: str,
        firebase_uid: str,
        event_type: int,
    ) -> None:
        super().__init__(coordinator, pet_id, pack_id)
        self._firebase_uid = firebase_uid
        self._event_type = event_type
        event_name = EVENT_TYPE_NAMES.get(event_type, str(event_type))
        pet_name = coordinator.data[pet_id]["name"]
        self._attr_unique_id = f"{DOMAIN}_{pack_id}_{pet_id}_{event_name}_button"
        self._attr_name = f"{pet_name} Log {event_name.replace('_', ' ').title()}"

    async def async_press(self) -> None:
        pet_name = self.coordinator.data[self._pet_id]["name"]
        event = {
            "type": self._event_type,
            "date": int(datetime.now(tz=timezone.utc).timestamp()),
            "pet": pet_name,
            "petId": self._pet_id,
            "comment": "",
            "user": self._firebase_uid,
            "userName": "Home Assistant",
            "photoEvent": False,
            "visible": True,
        }
        try:
            await self.coordinator.client.create_event(self.coordinator.pack_id, event)
        except Exception as err:
            raise HomeAssistantError("Failed to log DogLog event") from err
        await self.coordinator.async_request_refresh()
