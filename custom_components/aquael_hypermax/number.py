"""Pump speed control; no separate pump on/off switch in this release."""
from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE

from .const import DOMAIN, MAX_SPEED, MIN_SPEED
from .entity import AquaelEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([AquaelPumpSpeed(hass.data[DOMAIN][entry.entry_id])])


class AquaelPumpSpeed(AquaelEntity, NumberEntity):
    _attr_name = "Pump speed setting"
    _attr_native_min_value = MIN_SPEED
    _attr_native_max_value = MAX_SPEED
    _attr_native_step = 1
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode = NumberMode.SLIDER
    _attr_icon = "mdi:pump"

    def __init__(self, coordinator):
        super().__init__(coordinator, "pump_speed_setting")

    @property
    def native_value(self):
        value = self.value_at("FilterStaticEfficiency")
        return value if isinstance(value, (int, float)) and MIN_SPEED <= value <= MAX_SPEED else None

    @property
    def available(self):
        return (
            super().available
            and self.value_at("ModuleState", "Pump") == "On"
            and self.value_at("ModuleMode", "Pump") == "Static"
        )

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_speed(value)
