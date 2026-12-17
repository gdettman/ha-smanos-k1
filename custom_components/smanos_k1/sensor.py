"""Sensor platform for Smanos K1 hub events and accessory diagnostics."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .client import K1Accessory
from .const import DOMAIN
from .coordinator import SmanosK1Coordinator
from .entity import SmanosK1AccessoryEntity, SmanosK1HubEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up hub and accessory diagnostic sensors."""
    coordinator: SmanosK1Coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([SmanosK1LastEventSensor(coordinator)])

    added: set[str] = set()

    def _on_new_accessory(acc: K1Accessory) -> None:
        if acc.dev_id in added:
            return
        added.add(acc.dev_id)
        entities: list[SensorEntity] = []
        if acc.battery is not None:
            entities.append(SmanosK1BatterySensor(coordinator, acc.dev_id))
        if acc.signal is not None:
            entities.append(SmanosK1SignalSensor(coordinator, acc.dev_id))
        if entities:
            async_add_entities(entities)

    entry.async_on_unload(coordinator.register_accessory_listener(_on_new_accessory))


class SmanosK1LastEventSensor(SmanosK1HubEntity, SensorEntity):
    """Latest push/alarm event reported by the K1 hub."""

    _attr_name = "Last Event"
    _attr_icon = "mdi:shield-alert-outline"

    def __init__(self, coordinator: SmanosK1Coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"smanos_k1_{coordinator.device_id}_last_event"

    @property
    def native_value(self) -> str | None:
        return self.coordinator.state.last_event_summary

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return dict(self.coordinator.state.last_event_attrs)


class SmanosK1BatterySensor(SmanosK1AccessoryEntity, SensorEntity):
    """Battery percentage for a paired K1 accessory."""

    _attr_name = "Battery"
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: SmanosK1Coordinator, dev_id: str) -> None:
        super().__init__(coordinator, dev_id)
        self._attr_unique_id = f"smanos_k1_{coordinator.device_id}_{dev_id}_battery"

    @property
    def available(self) -> bool:
        return self.coordinator.state.online and self.accessory is not None

    @property
    def native_value(self) -> int | None:
        acc = self.accessory
        return acc.battery if acc else None


class SmanosK1SignalSensor(SmanosK1AccessoryEntity, SensorEntity):
    """RF signal strength percentage for a paired K1 accessory."""

    _attr_name = "Signal"
    _attr_icon = "mdi:signal"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: SmanosK1Coordinator, dev_id: str) -> None:
        super().__init__(coordinator, dev_id)
        self._attr_unique_id = f"smanos_k1_{coordinator.device_id}_{dev_id}_signal"

    @property
    def available(self) -> bool:
        return self.coordinator.state.online and self.accessory is not None

    @property
    def native_value(self) -> int | None:
        acc = self.accessory
        return acc.signal if acc else None
