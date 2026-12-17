"""Alarm control panel platform for Smanos K1."""

from __future__ import annotations

from homeassistant.components.alarm_control_panel import (
    AlarmControlPanelEntity,
    AlarmControlPanelEntityFeature,
    AlarmControlPanelState,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, SCENE_AWAY, SCENE_DISARM, SCENE_HOME, SCENE_SOS
from .coordinator import SmanosK1Coordinator
from .entity import SmanosK1HubEntity

SCENE_TO_STATE = {
    SCENE_HOME: AlarmControlPanelState.ARMED_HOME,
    SCENE_DISARM: AlarmControlPanelState.DISARMED,
    SCENE_AWAY: AlarmControlPanelState.ARMED_AWAY,
    SCENE_SOS: AlarmControlPanelState.TRIGGERED,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Smanos K1 alarm control panel."""
    coordinator: SmanosK1Coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([SmanosK1AlarmPanel(coordinator)])


class SmanosK1AlarmPanel(SmanosK1HubEntity, AlarmControlPanelEntity):
    """Representation of the Smanos K1 alarm hub."""

    _attr_name = None
    _attr_code_arm_required = False

    def __init__(self, coordinator: SmanosK1Coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"smanos_k1_{coordinator.device_id}_alarm"
        if coordinator.allow_control:
            self._attr_supported_features = (
                AlarmControlPanelEntityFeature.ARM_HOME
                | AlarmControlPanelEntityFeature.ARM_AWAY
            )
        else:
            self._attr_supported_features = AlarmControlPanelEntityFeature(0)

    @property
    def alarm_state(self) -> AlarmControlPanelState:
        state = self.coordinator.state
        if state.alarm_state not in ("0", "", None):
            return AlarmControlPanelState.TRIGGERED
        return SCENE_TO_STATE.get(state.current_scene, AlarmControlPanelState.DISARMED)

    async def async_alarm_disarm(self, code: str | None = None) -> None:
        await self.coordinator.async_set_scene(SCENE_DISARM)

    async def async_alarm_arm_home(self, code: str | None = None) -> None:
        await self.coordinator.async_set_scene(SCENE_HOME)

    async def async_alarm_arm_away(self, code: str | None = None) -> None:
        await self.coordinator.async_set_scene(SCENE_AWAY)
