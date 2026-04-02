import logging

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import DogLogApiClient
from .const import (
    CONF_FIREBASE_REFRESH_TOKEN,
    CONF_FIREBASE_UID,
    CONF_PACK_ID,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)

_TOKEN_SCHEMA = vol.Schema({
    vol.Required(CONF_FIREBASE_REFRESH_TOKEN): str,
})


class DogLogConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            refresh_token = user_input[CONF_FIREBASE_REFRESH_TOKEN]
            session = async_get_clientsession(self.hass)
            client = DogLogApiClient(session, refresh_token)
            try:
                await client.refresh_id_token()
            except Exception:
                _LOGGER.exception("DogLog token validation failed")
                errors["base"] = "invalid_token"
            else:
                pack_ids = await client.get_user_pack_ids(client.firebase_uid)
                if not pack_ids:
                    return self.async_abort(reason="no_packs")
                self._client = client
                self._firebase_uid = client.firebase_uid
                self._firebase_refresh_token = refresh_token
                if len(pack_ids) == 1:
                    return await self._create_entry_for_pack(pack_ids[0])
                self._pack_ids = pack_ids
                return await self.async_step_pick_pack()

        return self.async_show_form(
            step_id="user",
            data_schema=_TOKEN_SCHEMA,
            errors=errors,
        )

    async def async_step_pick_pack(self, user_input=None):
        if user_input is not None:
            pack_id = user_input[CONF_PACK_ID]
            return await self._create_entry_for_pack(pack_id, self._pack_names[pack_id])

        self._pack_names = {}
        for pack_id in self._pack_ids:
            self._pack_names[pack_id] = await self._client.get_pack_name(pack_id)

        return self.async_show_form(
            step_id="pick_pack",
            data_schema=vol.Schema({
                vol.Required(CONF_PACK_ID): vol.In(self._pack_names),
            }),
        )

    async def _create_entry_for_pack(self, pack_id: str, pack_name: str | None = None):
        if pack_name is None:
            pack_name = await self._client.get_pack_name(pack_id)
        await self.async_set_unique_id(pack_id)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=pack_name,
            data={
                CONF_FIREBASE_REFRESH_TOKEN: self._firebase_refresh_token,
                CONF_FIREBASE_UID: self._firebase_uid,
                CONF_PACK_ID: pack_id,
            },
        )

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        errors = {}
        if user_input is not None:
            refresh_token = user_input[CONF_FIREBASE_REFRESH_TOKEN]
            session = async_get_clientsession(self.hass)
            client = DogLogApiClient(session, refresh_token)
            try:
                await client.refresh_id_token()
            except Exception:
                _LOGGER.exception("DogLog reauth token validation failed")
                errors["base"] = "invalid_token"
            else:
                self.hass.config_entries.async_update_entry(
                    self._get_reauth_entry(),
                    data={
                        **self._get_reauth_entry().data,
                        CONF_FIREBASE_REFRESH_TOKEN: refresh_token,
                        CONF_FIREBASE_UID: client.firebase_uid,
                    },
                )
                return self.async_abort(reason="reauth_successful")

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=_TOKEN_SCHEMA,
            errors=errors,
        )
