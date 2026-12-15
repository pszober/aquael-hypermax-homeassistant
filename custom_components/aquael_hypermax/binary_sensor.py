"""Read-only module-enable flags; not inferred electrical measurements."""
from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.const import EntityCategory

from .const import DOMAIN
from .entity import AquaelEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            AquaelBinary(coordinator, "pump", "Pump enabled", ("ModuleState", "Pump")),
            AquaelBinary(coordinator, "heater", "Heater module enabled", ("ModuleState", "Heater")),
            AquaelBinary(coordinator, "display", "Display enabled", ("ModuleState", "Display"), diagnostic=True),
            AquaelBinary(coordinator, "bluetooth", "Bluetooth module enabled", ("ModuleState", "Bluetooth"), diagnostic=True),
            AquaelBinary(
                coordinator, "wifi_flag", "Wi-Fi module flag", ("ModuleState", "WiFi"),
                diagnostic=True, enabled=False,
            ),
            AquaelBinary(
                coordinator, "display_lock_enabled", "Display security enabled",
                ("ModuleParameters", "Display", "Pin", "State"), diagnostic=True,
            ),
            AquaelBinary(
                coordinator, "water_sensor_raw", "Water sensor flag (raw)",
                ("WaterSensorFlooded",), diagnostic=True, enabled=False,
            ),
            AquaelBinary(
                coordinator, "temperature_alarm_enabled", "Temperature alarm enabled",
                ("ModuleNotification", "Heater", "State"), diagnostic=True,
            ),
        ]
    )


class AquaelBinary(AquaelEntity, BinarySensorEntity):
    def __init__(self, coordinator, key, name, path, *, diagnostic=False, enabled=True):
        super().__init__(coordinator, key)
        self._attr_name = name
        self._path = path
        self._attr_entity_category = EntityCategory.DIAGNOSTIC if diagnostic else None
        self._attr_entity_registry_enabled_default = enabled

    @property
    def is_on(self):
        value = self.value_at(*self._path)
        if isinstance(value, bool):
            return value
        if value in ("On", "Off"):
            return value == "On"
        return None
