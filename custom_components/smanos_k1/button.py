"""Button platform for Smanos K1."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import SmanosK1Coordinator
from .entity import SmanosK1HubEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Smanos K1 diagnostic buttons."""
    coordinator: SmanosK1Coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([SmanosK1RefreshButton(coordinator)])


class SmanosK1RefreshButton(SmanosK1HubEntity, ButtonEntity):
    """Button to trigger an immediate hub state and accessory refresh."""

    _attr_name = "Refresh Devices"
    _attr_icon = "mdi:refresh"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: SmanosK1Coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"smanos_k1_{coordinator.device_id}_refresh"

    async def async_press(self) -> None:
        await self.coordinator.async_request_refresh()
