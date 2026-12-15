"""Read-only temperature, settings and diagnostics."""
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTemperature

from .const import DOMAIN
from .entity import AquaelEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            AquaelSensor(
                coordinator, "water_temperature", "Water temperature",
                ("FilterCurrentTemperature",), UnitOfTemperature.CELSIUS,
                device_class=SensorDeviceClass.TEMPERATURE,
                state_class=SensorStateClass.MEASUREMENT, precision=1,
            ),
            AquaelSensor(
                coordinator, "pump_speed", "Reported pump speed",
                ("FilterStaticEfficiency",), PERCENTAGE,
            ),
            AquaelSensor(
                coordinator, "temperature_offset", "Temperature calibration offset",
                ("ModuleParameters", "Heater", "TemperatureOffset"),
                UnitOfTemperature.CELSIUS, category=EntityCategory.DIAGNOSTIC,
            ),
            AquaelSensor(
                coordinator, "temperature_alarm_min", "Low temperature alarm threshold",
                ("ModuleNotification", "Heater", "TemperatureMin"),
                UnitOfTemperature.CELSIUS, device_class=SensorDeviceClass.TEMPERATURE,
                category=EntityCategory.DIAGNOSTIC,
            ),
            AquaelSensor(
                coordinator, "temperature_alarm_max", "High temperature alarm threshold",
                ("ModuleNotification", "Heater", "TemperatureMax"),
                UnitOfTemperature.CELSIUS, device_class=SensorDeviceClass.TEMPERATURE,
                category=EntityCategory.DIAGNOSTIC,
            ),
            AquaelSensor(
                coordinator, "top_heater_power", "Top heater power (raw)",
                ("ModuleParameters", "Heater", "TopHeaterPower"),
                category=EntityCategory.DIAGNOSTIC, enabled=False,
            ),
            AquaelSensor(
                coordinator, "bottom_heater_power", "Bottom heater power (raw)",
                ("ModuleParameters", "Heater", "BottomHeaterPower"),
                category=EntityCategory.DIAGNOSTIC, enabled=False,
            ),
            AquaelSensor(
                coordinator, "heater_target", "Reported thermostat target",
                ("FilterStaticTemperature",), UnitOfTemperature.CELSIUS,
                device_class=SensorDeviceClass.TEMPERATURE, precision=1,
            ),
            AquaelSensor(
                coordinator, "pump_mode", "Pump operating mode",
                ("ModuleMode", "Pump"), category=EntityCategory.DIAGNOSTIC,
            ),
            AquaelSensor(
                coordinator, "heater_mode", "Heater operating mode",
                ("ModuleMode", "Heater"), category=EntityCategory.DIAGNOSTIC,
            ),
            AquaelSensor(
                coordinator, "hmi_firmware", "Display firmware",
                ("FirmwareVersion", "hmi"), category=EntityCategory.DIAGNOSTIC,
            ),
            AquaelSensor(
                coordinator, "bldc_firmware", "Motor firmware",
                ("FirmwareVersion", "bldc"), category=EntityCategory.DIAGNOSTIC,
            ),
        ]
    )


class AquaelSensor(AquaelEntity, SensorEntity):
    def __init__(
        self, coordinator, key, name, path, unit=None, *,
        device_class=None, state_class=None, category=None,
        precision=None, enabled=True,
    ):
        super().__init__(coordinator, key)
        self._attr_name = name
        self._path = path
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = device_class
        self._attr_state_class = state_class
        self._attr_entity_category = category
        self._attr_suggested_display_precision = precision
        self._attr_entity_registry_enabled_default = enabled

    @property
    def native_value(self):
        return self.value_at(*self._path)
