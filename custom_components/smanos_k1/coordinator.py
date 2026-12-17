"""Runtime coordinator for the Smanos K1 integration."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
import time
from typing import Callable

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval

from .client import (
    K1Accessory,
    K1State,
    SmanosK1MqttClient,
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
    MODE_CLOUD,
)

_LOGGER = logging.getLogger(__name__)


class SmanosK1Coordinator:
    """Manages the Smanos K1 MQTT connection and entity listeners."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.mode: str = entry.data.get(CONF_MODE, MODE_CLOUD)
        self.device_id: str = entry.data[CONF_DEVICE_ID]
        self.hub_name: str = entry.title or f"Smanos K1 ({self.device_id})"
        self.allow_control: bool = entry.options.get(
            CONF_ALLOW_CONTROL,
            entry.data.get(CONF_ALLOW_CONTROL, DEFAULT_ALLOW_CONTROL),
        )
        self.poll_interval: int = int(
            entry.options.get(
                CONF_POLL_INTERVAL,
                entry.data.get(CONF_POLL_INTERVAL, DEFAULT_POLL_INTERVAL),
            )
        )

        self._client: SmanosK1MqttClient | None = None
        self._state_listeners: list[Callable[[], None]] = []
        self._accessory_listeners: list[Callable[[K1Accessory], None]] = []
        self._unsub_poll: CALLBACK_TYPE | None = None
        self._relogin_lock = asyncio.Lock()
        self._last_relogin_ts: float = 0.0

    @property
    def state(self) -> K1State:
        """Return current hub & accessory state."""
        if self._client is None:
            return K1State()
        return self._client.state

    def register_state_listener(self, callback: Callable[[], None]) -> CALLBACK_TYPE:
        """Register a listener called whenever hub or accessory state changes."""
        self._state_listeners.append(callback)

        def _remove() -> None:
            if callback in self._state_listeners:
                self._state_listeners.remove(callback)

        return _remove

    def register_accessory_listener(
        self, callback: Callable[[K1Accessory], None]
    ) -> CALLBACK_TYPE:
        """Register a listener called when a new K1 accessory is discovered."""
        self._accessory_listeners.append(callback)
        # Replay any already-discovered accessories immediately
        for acc in list(self.state.accessories.values()):
            callback(acc)

        def _remove() -> None:
            if callback in self._accessory_listeners:
                self._accessory_listeners.remove(callback)

        return _remove

    def _notify_state_from_thread(self) -> None:
        self.hass.loop.call_soon_threadsafe(self._notify_state)

    def _notify_state(self) -> None:
        for cb in list(self._state_listeners):
            cb()

    def _notify_new_accessory_from_thread(self, acc: K1Accessory) -> None:
        self.hass.loop.call_soon_threadsafe(self._notify_new_accessory, acc)

    def _notify_new_accessory(self, acc: K1Accessory) -> None:
        for cb in list(self._accessory_listeners):
            cb(acc)

    def _notify_auth_error_from_thread(self) -> None:
        if self.mode == MODE_CLOUD:
            self.hass.loop.call_soon_threadsafe(self._schedule_cloud_relogin)

    def _schedule_cloud_relogin(self) -> None:
        now = time.monotonic()
        if (now - self._last_relogin_ts) < 60.0:
            return
        self._last_relogin_ts = now
        self.hass.async_create_task(self._async_cloud_relogin())

    async def _async_cloud_relogin(self) -> None:
        async with self._relogin_lock:
            _LOGGER.info("Refreshing Smanos cloud session token for %s", self.device_id)
            try:
                old_client = self._client
                if old_client is not None:
                    await self.hass.async_add_executor_job(old_client.stop)
                await self._async_connect_mqtt()
            except Exception as err:
                _LOGGER.error("Smanos cloud token refresh failed: %s", err)

    async def _async_connect_mqtt(self) -> None:
        """Authenticate (if cloud mode) and connect the MQTT client."""
        if self.mode == MODE_CLOUD:
            session = async_get_clientsession(self.hass)
            email = self.entry.data[CONF_EMAIL]
            password = self.entry.data[CONF_PASSWORD]
            am_token, hubs = await async_cloud_login_and_list(session, email, password)
            hub = next((h for h in hubs if h.device_id == self.device_id), None)
            if hub is None:
                raise RuntimeError(f"Smanos hub {self.device_id} not found in account")
            self.hub_name = hub.name
            broker_host = hub.cmd_ip
            broker_port = 8883
            use_tls = True
            mqtt_user = f"and_{self.device_id}"
            mqtt_pass = am_token
        else:
            email = "local_ha"
            broker_host = self.entry.data[CONF_LOCAL_HOST]
            broker_port = int(self.entry.data.get(CONF_LOCAL_PORT, DEFAULT_LOCAL_PORT))
            use_tls = bool(self.entry.data.get(CONF_LOCAL_TLS, DEFAULT_LOCAL_TLS))
            mqtt_user = self.entry.data.get(CONF_LOCAL_USERNAME) or None
            mqtt_pass = self.entry.data.get(CONF_LOCAL_PASSWORD) or None

        prior_accessories = dict(self._client.state.accessories) if self._client else {}
        self._client = SmanosK1MqttClient(
            device_id=self.device_id,
            broker_host=broker_host,
            broker_port=broker_port,
            use_tls=use_tls,
            username=mqtt_user,
            password=mqtt_pass,
            email=email,
            on_state_change=self._notify_state_from_thread,
            on_new_accessory=self._notify_new_accessory_from_thread,
            on_auth_error=self._notify_auth_error_from_thread,
        )
        self._client.state.accessories.update(prior_accessories)
        await self.hass.async_add_executor_job(self._client.start)

    async def async_start(self) -> None:
        """Authenticate (if cloud mode) and start the MQTT connection."""
        await self._async_connect_mqtt()

        if self.poll_interval > 0:
            self._unsub_poll = async_track_time_interval(
                self.hass,
                self._async_periodic_refresh,
                timedelta(seconds=self.poll_interval),
            )

    async def _async_periodic_refresh(self, _now) -> None:
        if self._client and self.state.online:
            await self.hass.async_add_executor_job(self._client.request_refresh)

    async def async_request_refresh(self) -> None:
        """Trigger an on-demand state and device list refresh."""
        if self._client:
            await self.hass.async_add_executor_job(self._client.request_refresh)

    async def async_set_scene(self, scene_id: str) -> None:
        """Send an arm/disarm scene command if control is enabled."""
        if not self.allow_control:
            _LOGGER.warning("Ignoring scene command %s because allow_control is disabled", scene_id)
            return
        if self._client:
            await self.hass.async_add_executor_job(self._client.set_scene, scene_id)

    async def async_stop(self) -> None:
        """Stop periodic polling and close the MQTT connection."""
        if self._unsub_poll:
            self._unsub_poll()
            self._unsub_poll = None
        if self._client:
            await self.hass.async_add_executor_job(self._client.stop)
            self._client = None
