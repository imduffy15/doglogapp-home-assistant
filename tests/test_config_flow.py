import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType

from custom_components.doglogapp.const import DOMAIN, CONF_PACK_ID, CONF_FIREBASE_REFRESH_TOKEN
from tests.conftest import MOCK_PACK_ID, MOCK_FIREBASE_UID, MOCK_FIREBASE_REFRESH_TOKEN


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    return


def _make_client(pack_ids, pack_name="TestPack", uid=MOCK_FIREBASE_UID):
    client = MagicMock()
    client.firebase_uid = uid
    client.refresh_id_token = AsyncMock()
    client.get_user_pack_ids = AsyncMock(return_value=pack_ids)
    client.get_pack_name = AsyncMock(return_value=pack_name)
    return client


class TestDogLogConfigFlow:
    async def test_shows_token_form_on_init(self, hass):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "user"

    async def test_invalid_token_shows_error(self, hass):
        with patch(
            "custom_components.doglogapp.config_flow.DogLogApiClient",
            return_value=MagicMock(refresh_id_token=AsyncMock(side_effect=Exception("bad token"))),
        ):
            result = await hass.config_entries.flow.async_init(
                DOMAIN, context={"source": config_entries.SOURCE_USER}
            )
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {CONF_FIREBASE_REFRESH_TOKEN: "bad-token"},
            )
        assert result["type"] == FlowResultType.FORM
        assert result["errors"]["base"] == "invalid_token"

    async def test_single_pack_creates_entry_directly(self, hass):
        client = _make_client([MOCK_PACK_ID])
        with patch("custom_components.doglogapp.config_flow.DogLogApiClient", return_value=client):
            result = await hass.config_entries.flow.async_init(
                DOMAIN, context={"source": config_entries.SOURCE_USER}
            )
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {CONF_FIREBASE_REFRESH_TOKEN: MOCK_FIREBASE_REFRESH_TOKEN},
            )
        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["data"][CONF_PACK_ID] == MOCK_PACK_ID
        assert result["data"][CONF_FIREBASE_REFRESH_TOKEN] == MOCK_FIREBASE_REFRESH_TOKEN

    async def test_multiple_packs_shows_pack_selector(self, hass):
        client = _make_client([MOCK_PACK_ID, "other_pack_id"])
        client.get_pack_name = AsyncMock(side_effect=["TestPack", "OtherPack"])
        with patch("custom_components.doglogapp.config_flow.DogLogApiClient", return_value=client):
            result = await hass.config_entries.flow.async_init(
                DOMAIN, context={"source": config_entries.SOURCE_USER}
            )
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {CONF_FIREBASE_REFRESH_TOKEN: MOCK_FIREBASE_REFRESH_TOKEN},
            )
        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "pick_pack"

    async def test_no_packs_aborts(self, hass):
        client = _make_client([])
        with patch("custom_components.doglogapp.config_flow.DogLogApiClient", return_value=client):
            result = await hass.config_entries.flow.async_init(
                DOMAIN, context={"source": config_entries.SOURCE_USER}
            )
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {CONF_FIREBASE_REFRESH_TOKEN: MOCK_FIREBASE_REFRESH_TOKEN},
            )
        assert result["type"] == FlowResultType.ABORT
        assert result["reason"] == "no_packs"
