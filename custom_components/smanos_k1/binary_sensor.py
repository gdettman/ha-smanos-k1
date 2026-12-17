"""Binary sensor platform for Smanos K1 accessories."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .client import K1Accessory
from .const import DOMAIN, FUNC_DOOR, FUNC_MOTION, FUNC_SMOKE, FUNC_WATER
from .coordinator import SmanosK1Coordinator
from .entity import SmanosK1AccessoryEntity

FUNC_TO_DEVICE_CLASS = {
    FUNC_DOOR: BinarySensorDeviceClass.DOOR,
    FUNC_MOTION: BinarySensorDeviceClass.MOTION,
    FUNC_WATER: BinarySensorDeviceClass.MOISTURE,
    FUNC_SMOKE: BinarySensorDeviceClass.SMOKE,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up binary sensors dynamically as K1 accessories are discovered."""
    coordinator: SmanosK1Coordinator = hass.data[DOMAIN][entry.entry_id]
    added: set[str] = set()

    def _on_new_accessory(acc: K1Accessory) -> None:
        if acc.dev_id in added:
            return
        added.add(acc.dev_id)
        entities: list[BinarySensorEntity] = []
        if acc.func_type in FUNC_TO_DEVICE_CLASS:
            entities.append(
                SmanosK1TriggerBinarySensor(
                    coordinator, acc.dev_id, FUNC_TO_DEVICE_CLASS[acc.func_type]
                )
            )
        else:
            entities.append(SmanosK1ConnectivityBinarySensor(coordinator, acc.dev_id))

        if acc.tamper is not None:
            entities.append(SmanosK1TamperBinarySensor(coordinator, acc.dev_id))

        if entities:
            async_add_entities(entities)

    entry.async_on_unload(coordinator.register_accessory_listener(_on_new_accessory))


class SmanosK1TriggerBinarySensor(SmanosK1AccessoryEntity, BinarySensorEntity):
    """Door, motion, water, or smoke binary sensor."""

    _attr_name = None

    def __init__(
        self,
        coordinator: SmanosK1Coordinator,
        dev_id: str,
        device_class: BinarySensorDeviceClass,
    ) -> None:
        super().__init__(coordinator, dev_id)
        self._attr_device_class = device_class
        self._attr_unique_id = f"smanos_k1_{coordinator.device_id}_{dev_id}_state"

    @property
    def is_on(self) -> bool | None:
        acc = self.accessory
        return acc.is_triggered if acc else None


class SmanosK1ConnectivityBinarySensor(SmanosK1AccessoryEntity, BinarySensorEntity):
    """Connectivity sensor for sirens, keypads, and other RF accessories."""

    _attr_name = "Connectivity"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: SmanosK1Coordinator, dev_id: str) -> None:
        super().__init__(coordinator, dev_id)
        self._attr_unique_id = f"smanos_k1_{coordinator.device_id}_{dev_id}_connectivity"

    @property
    def available(self) -> bool:
        return self.coordinator.state.online and self.accessory is not None

    @property
    def is_on(self) -> bool | None:
        acc = self.accessory
        return (not acc.offline) if acc else None


class SmanosK1TamperBinarySensor(SmanosK1AccessoryEntity, BinarySensorEntity):
    """Tamper alert binary sensor for a paired K1 accessory."""

    _attr_name = "Tamper"
    _attr_device_class = BinarySensorDeviceClass.TAMPER
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: SmanosK1Coordinator, dev_id: str) -> None:
        super().__init__(coordinator, dev_id)
        self._attr_unique_id = f"smanos_k1_{coordinator.device_id}_{dev_id}_tamper"

    @property
    def is_on(self) -> bool | None:
        acc = self.accessory
        return acc.tamper if acc else None
