"""Explicit pump on/off switch using the captured command."""
from homeassistant.components.switch import SwitchEntity

from .const import DOMAIN
from .entity import AquaelEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([AquaelPumpSwitch(hass.data[DOMAIN][entry.entry_id])])


class AquaelPumpSwitch(AquaelEntity, SwitchEntity):
    _attr_name = "Pump"
    _attr_icon = "mdi:pump"

    def __init__(self, coordinator):
        # Distinct key preserves the existing pump binary sensor's identity.
        super().__init__(coordinator, "pump_switch")

    @property
    def is_on(self):
        value = self.value_at("ModuleState", "Pump")
        return value == "On" if value in ("On", "Off") else None

    async def async_turn_on(self, **kwargs):
        await self.coordinator.async_set_pump(True)

    async def async_turn_off(self, **kwargs):
        await self.coordinator.async_set_pump(False)
