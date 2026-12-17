"""Config flow for the Smanos K1 integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .client import (
    K1HubInfo,
    SmanosAuthError,
    SmanosConnectionError,
    async_cloud_login_and_list,
)
from .const import (
    CONF_ALLOW_CONTROL,
    CONF_DEVICE_ID,
    CONF_EMAIL,
    CONF_LOCAL_HOST,
    CONF_LOCAL_PASSWORD,
    CONF_LOCAL_PORT,
    CONF_LOCAL_TLS,
    CONF_LOCAL_USERNAME,
    CONF_MODE,
    CONF_PASSWORD,
    CONF_POLL_INTERVAL,
    DEFAULT_ALLOW_CONTROL,
    DEFAULT_LOCAL_PORT,
    DEFAULT_LOCAL_TLS,
    DEFAULT_POLL_INTERVAL,
    DOMAIN,
    MODE_CLOUD,
    MODE_LOCAL,
)


class SmanosK1ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Smanos K1."""

    VERSION = 1

    def __init__(self) -> None:
        self._email: str = ""
        self._password: str = ""
        self._hubs: list[K1HubInfo] = []

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Choose between Cloud MQTT (standard) or Local MQTT (DNS redirect)."""
        return self.async_show_menu(
            step_id="user",
            menu_options=["cloud", "local"],
        )

    async def async_step_cloud(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Configure Smanos K1 using DreamCatcher/Smanos cloud credentials."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._email = user_input[CONF_EMAIL].strip()
            self._password = user_input[CONF_PASSWORD]
            session = async_get_clientsession(self.hass)
            try:
                _token, hubs = await async_cloud_login_and_list(
                    session, self._email, self._password
                )
            except SmanosAuthError:
                errors["base"] = "invalid_auth"
            except SmanosConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:
                errors["base"] = "unknown"
            else:
                if not hubs:
                    errors["base"] = "no_devices"
                elif len(hubs) == 1:
                    hub = hubs[0]
                    await self.async_set_unique_id(hub.device_id)
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(
                        title=hub.name,
                        data={
                            CONF_MODE: MODE_CLOUD,
                            CONF_EMAIL: self._email,
                            CONF_PASSWORD: self._password,
                            CONF_DEVICE_ID: hub.device_id,
                            CONF_ALLOW_CONTROL: user_input.get(
                                CONF_ALLOW_CONTROL, DEFAULT_ALLOW_CONTROL
                            ),
                            CONF_POLL_INTERVAL: DEFAULT_POLL_INTERVAL,
                        },
                    )
                else:
                    self._hubs = hubs
                    return await self.async_step_select_hub()

        schema = vol.Schema(
            {
                vol.Required(CONF_EMAIL): str,
                vol.Required(CONF_PASSWORD): str,
                vol.Optional(CONF_ALLOW_CONTROL, default=DEFAULT_ALLOW_CONTROL): bool,
            }
        )
        return self.async_show_form(step_id="cloud", data_schema=schema, errors=errors)

    async def async_step_select_hub(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Select a hub when the Smanos account has multiple hubs."""
        hub_map = {h.device_id: f"{h.name} ({h.device_id})" for h in self._hubs}

        if user_input is not None:
            dev_id = user_input[CONF_DEVICE_ID]
            hub = next(h for h in self._hubs if h.device_id == dev_id)
            await self.async_set_unique_id(hub.device_id)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=hub.name,
                data={
                    CONF_MODE: MODE_CLOUD,
                    CONF_EMAIL: self._email,
                    CONF_PASSWORD: self._password,
                    CONF_DEVICE_ID: hub.device_id,
                    CONF_ALLOW_CONTROL: DEFAULT_ALLOW_CONTROL,
                    CONF_POLL_INTERVAL: DEFAULT_POLL_INTERVAL,
                },
            )

        schema = vol.Schema({vol.Required(CONF_DEVICE_ID): vol.In(hub_map)})
        return self.async_show_form(step_id="select_hub", data_schema=schema)

    async def async_step_local(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Configure Smanos K1 via a local MQTT broker (DNS-redirected hub)."""
        if user_input is not None:
            dev_id = user_input[CONF_DEVICE_ID].strip()
            await self.async_set_unique_id(dev_id)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=f"Smanos K1 ({dev_id})",
                data={
                    CONF_MODE: MODE_LOCAL,
                    CONF_DEVICE_ID: dev_id,
                    CONF_LOCAL_HOST: user_input[CONF_LOCAL_HOST].strip(),
                    CONF_LOCAL_PORT: user_input[CONF_LOCAL_PORT],
                    CONF_LOCAL_TLS: user_input[CONF_LOCAL_TLS],
                    CONF_LOCAL_USERNAME: user_input.get(CONF_LOCAL_USERNAME, "").strip(),
                    CONF_LOCAL_PASSWORD: user_input.get(CONF_LOCAL_PASSWORD, ""),
                    CONF_ALLOW_CONTROL: user_input.get(
                        CONF_ALLOW_CONTROL, DEFAULT_ALLOW_CONTROL
                    ),
                    CONF_POLL_INTERVAL: DEFAULT_POLL_INTERVAL,
                },
            )

        schema = vol.Schema(
            {
                vol.Required(CONF_DEVICE_ID): str,
                vol.Required(CONF_LOCAL_HOST): str,
                vol.Optional(CONF_LOCAL_PORT, default=DEFAULT_LOCAL_PORT): int,
                vol.Optional(CONF_LOCAL_TLS, default=DEFAULT_LOCAL_TLS): bool,
                vol.Optional(CONF_LOCAL_USERNAME, default=""): str,
                vol.Optional(CONF_LOCAL_PASSWORD, default=""): str,
                vol.Optional(CONF_ALLOW_CONTROL, default=DEFAULT_ALLOW_CONTROL): bool,
            }
        )
        return self.async_show_form(step_id="local", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        return SmanosK1OptionsFlow(config_entry)


class SmanosK1OptionsFlow(config_entries.OptionsFlow):
    """Handle options for Smanos K1."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current_allow = self._config_entry.options.get(
            CONF_ALLOW_CONTROL,
            self._config_entry.data.get(CONF_ALLOW_CONTROL, DEFAULT_ALLOW_CONTROL),
        )
        current_poll = self._config_entry.options.get(
            CONF_POLL_INTERVAL,
            self._config_entry.data.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL),
        )
        schema = vol.Schema(
            {
                vol.Optional(CONF_ALLOW_CONTROL, default=current_allow): bool,
                vol.Optional(CONF_POLL_INTERVAL, default=current_poll): vol.All(
                    int, vol.Range(min=0, max=3600)
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
