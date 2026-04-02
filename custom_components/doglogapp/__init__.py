import logging
from datetime import datetime, timezone

import voluptuous as vol
import homeassistant.helpers.config_validation as cv
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import DogLogApiClient
from .const import (
    CONF_FIREBASE_REFRESH_TOKEN,
    CONF_FIREBASE_UID,
    CONF_PACK_ID,
    DOMAIN,
    EVENT_TYPE_MAP,
)
from .coordinator import DogLogCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["sensor", "button"]

LOG_EVENT_SCHEMA = vol.Schema({
    vol.Required("event_type"): cv.string,
    vol.Optional("device_id"): cv.string,
    vol.Optional("notes", default=""): cv.string,
})


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    session = async_get_clientsession(hass)
    client = DogLogApiClient(
        session=session,
        firebase_refresh_token=entry.data[CONF_FIREBASE_REFRESH_TOKEN],
    )
    coordinator = DogLogCoordinator(
        hass=hass,
        client=client,
        pack_id=entry.data[CONF_PACK_ID],
    )
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _register_log_event_service(hass)
    return True


def _register_log_event_service(hass: HomeAssistant) -> None:
    async def handle_log_event(call: ServiceCall) -> None:
        event_type_raw = call.data["event_type"]
        event_type_int = EVENT_TYPE_MAP.get(event_type_raw.lower())
        if event_type_int is None:
            _LOGGER.error("Unknown event type: %s", event_type_raw)
            return

        device_id = call.data.get("device_id")
        if device_id is not None:
            registry = dr.async_get(hass)
            device = registry.async_get(device_id)
            if device is None:
                _LOGGER.error("Device %s not found in device registry", device_id)
                return
            pet_id = next(
                (ident[2] for ident in device.identifiers if ident[0] == DOMAIN),
                None,
            )
            if pet_id is None:
                _LOGGER.error("Device %s is not a DogLog pet device", device_id)
                return
            entry_id = next(
                (eid for eid in device.config_entries if eid in hass.data[DOMAIN]),
                None,
            )
            if entry_id is None:
                _LOGGER.error("No active DogLog coordinator for device %s", device_id)
                return
            coordinator = hass.data[DOMAIN][entry_id]
        else:
            all_pets = [
                (coord, pid)
                for coord in hass.data[DOMAIN].values()
                for pid in coord.data
            ]
            if len(all_pets) == 1:
                coordinator, pet_id = all_pets[0]
            else:
                _LOGGER.error("device_id is required when multiple pets are configured")
                return

        pets = coordinator.data
        if pet_id not in pets:
            _LOGGER.error("Pet %s not found in coordinator data", pet_id)
            return
        pet_name = pets[pet_id]["name"]
        entry_id = next(
            eid for eid, coord in hass.data[DOMAIN].items() if coord is coordinator
        )
        entry_data = hass.config_entries.async_get_entry(entry_id).data
        event = {
            "type": event_type_int,
            "date": int(datetime.now(tz=timezone.utc).timestamp()),
            "pet": pet_name,
            "petId": pet_id,
            "comment": call.data.get("notes", ""),
            "user": entry_data[CONF_FIREBASE_UID],
            "userName": "Home Assistant",
            "photoEvent": False,
            "visible": True,
        }
        await coordinator.client.create_event(coordinator.pack_id, event)
        hass.bus.async_fire("doglogapp_event_logged", {
            "event_type": event_type_int,
            "pet_id": pet_id,
            "pet_name": pet_name,
        })
        await coordinator.async_request_refresh()

    if not hass.services.has_service(DOMAIN, "log_event"):
        hass.services.async_register(
            DOMAIN, "log_event", handle_log_event, schema=LOG_EVENT_SCHEMA
        )


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
        if not hass.data[DOMAIN]:
            hass.services.async_remove(DOMAIN, "log_event")
    return unload_ok
