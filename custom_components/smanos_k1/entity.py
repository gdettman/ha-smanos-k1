"""Base entity classes for the Smanos K1 integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .client import K1Accessory
from .const import DOMAIN
from .coordinator import SmanosK1Coordinator


class SmanosK1HubEntity(Entity):
    """Base entity attached to the Smanos K1 hub device."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, coordinator: SmanosK1Coordinator) -> None:
        self.coordinator = coordinator

    @property
    def available(self) -> bool:
        return self.coordinator.state.online

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.device_id)},
            name=self.coordinator.hub_name,
            manufacturer="Smanos",
            model="K1 SmartHome Hub",
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            self.coordinator.register_state_listener(self.async_write_ha_state)
        )


class SmanosK1AccessoryEntity(Entity):
    """Base entity attached to a paired Smanos K1 RF accessory."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, coordinator: SmanosK1Coordinator, dev_id: str) -> None:
        self.coordinator = coordinator
        self._dev_id = dev_id

    @property
    def accessory(self) -> K1Accessory | None:
        return self.coordinator.state.accessories.get(self._dev_id)

    @property
    def available(self) -> bool:
        acc = self.accessory
        return bool(self.coordinator.state.online and acc is not None and not acc.offline)

    @property
    def device_info(self) -> DeviceInfo:
        acc = self.accessory
        name = f"K1 {acc.name}" if acc else f"K1 Accessory {self._dev_id}"
        func = acc.func_type if acc and acc.func_type else "RF"
        return DeviceInfo(
            identifiers={(DOMAIN, f"{self.coordinator.device_id}_{self._dev_id}")},
            via_device=(DOMAIN, self.coordinator.device_id),
            name=name,
            manufacturer="Smanos",
            model=f"K1 Accessory ({func})",
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            self.coordinator.register_state_listener(self.async_write_ha_state)
        )
