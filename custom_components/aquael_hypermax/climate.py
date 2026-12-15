"""Static thermostat control; the filter regulates its own heater."""
from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature, HVACMode
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN, MAX_TEMP, MIN_TEMP, TEMP_STEP
from .entity import AquaelEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([AquaelThermostat(hass.data[DOMAIN][entry.entry_id])])


class AquaelThermostat(AquaelEntity, ClimateEntity):
    _attr_name = "Thermostat"
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = MIN_TEMP
    _attr_max_temp = MAX_TEMP
    _attr_precision = TEMP_STEP
    _attr_target_temperature_step = TEMP_STEP
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT]
    @property
    def supported_features(self):
        """Show target-temperature controls only in enabled static heating mode."""
        features = ClimateEntityFeature.TURN_ON | ClimateEntityFeature.TURN_OFF
        if self.hvac_mode == HVACMode.HEAT:
            features |= ClimateEntityFeature.TARGET_TEMPERATURE
        return features

    def __init__(self, coordinator):
        super().__init__(coordinator, "thermostat")

    @property
    def hvac_mode(self):
        value = self.value_at("ModuleState", "Heater")
        mode = self.value_at("ModuleMode", "Heater")
        if value == "Off":
            return HVACMode.OFF
        if value == "On" and mode == "Static":
            return HVACMode.HEAT
        # A non-static native schedule is not represented as a simple HEAT mode.
        return None

    @property
    def native_current_temperature(self):
        value = self.value_at("FilterCurrentTemperature")
        return round(value, 1) if isinstance(value, (int, float)) else None

    @property
    def native_target_temperature(self):
        # Keep the actual saved target in the read-only reported-target sensor.
        # The climate card should not display an editable target while off.
        if self.hvac_mode != HVACMode.HEAT:
            return None
        value = self.value_at("FilterStaticTemperature")
        return round(value, 1) if isinstance(value, (int, float)) else None

    # Legacy climate property names for HA installations predating native_*.
    if not hasattr(ClimateEntity, "native_current_temperature"):
        _attr_temperature_unit = UnitOfTemperature.CELSIUS
        current_temperature = native_current_temperature
        target_temperature = native_target_temperature

    async def async_set_hvac_mode(self, hvac_mode):
        if hvac_mode not in (HVACMode.OFF, HVACMode.HEAT):
            raise HomeAssistantError("Only heat and off are supported")
        await self.coordinator.async_set_heater(enabled=hvac_mode == HVACMode.HEAT)

    async def async_turn_on(self):
        await self.async_set_hvac_mode(HVACMode.HEAT)

    async def async_turn_off(self):
        await self.async_set_hvac_mode(HVACMode.OFF)

    async def async_set_temperature(self, **kwargs):
        temperature = kwargs.get(ATTR_TEMPERATURE)
        mode = kwargs.get("hvac_mode")
        if mode is not None and mode not in (HVACMode.OFF, HVACMode.HEAT):
            raise HomeAssistantError("Only heat and off are supported")
        enabled = None if mode is None else mode == HVACMode.HEAT
        if temperature is not None or enabled is not None:
            await self.coordinator.async_set_heater(
                enabled=enabled, temperature=temperature
            )
