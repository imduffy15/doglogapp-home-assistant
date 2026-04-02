import logging
from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import DogLogApiClient
from .const import DOMAIN, UPDATE_INTERVAL_MINUTES

_LOGGER = logging.getLogger(__name__)


def get_display_type(event: dict) -> int:
    type_v2 = event.get("typeV2")
    event_type = event.get("type", 0)
    if event_type == 0 and type_v2 is not None:
        return type_v2
    return event_type


class DogLogCoordinator(DataUpdateCoordinator):
    def __init__(
        self,
        hass: HomeAssistant,
        client: DogLogApiClient,
        pack_id: str,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(minutes=UPDATE_INTERVAL_MINUTES),
        )
        self.client = client
        self.pack_id = pack_id

    async def _async_update_data(self) -> dict:
        try:
            pets = await self.client.get_pack_pets(self.pack_id)
            events_raw = await self.client.get_recent_events(self.pack_id, limit=100)
        except Exception as err:
            raise UpdateFailed("Failed to fetch DogLog data") from err

        pet_data = {
            pet_id: {"name": pet_info["name"], "last_events": {}}
            for pet_id, pet_info in pets.items()
        }

        for event in (events_raw or {}).values():
            if event.get("visible") is False:
                continue
            pet_id = event.get("petId")
            if pet_id not in pet_data:
                continue
            display_type = get_display_type(event)
            event_date = event.get("date", 0)
            existing = pet_data[pet_id]["last_events"].get(display_type)
            if existing is None or event_date > existing["date"]:
                pet_data[pet_id]["last_events"][display_type] = {
                    "date": event_date,
                    "comment": event.get("comment", ""),
                    "user_name": event.get("userName", ""),
                }

        return pet_data
