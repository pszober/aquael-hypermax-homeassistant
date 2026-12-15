"""Constants for the Aquael Hypermax Link integration."""
DOMAIN = "aquael_hypermax"
PORT = 2390
MIN_SPEED = 50
MAX_SPEED = 100
SCAN_INTERVAL_SECONDS = 10
MIN_TEMP = 20
MAX_TEMP = 33
TEMP_STEP = 0.1
CONF_MAC = "mac"
POLL_FIELDS = (
    "FilterStaticEfficiency",
    "FilterCurrentTemperature",
    "FilterStaticTemperature",
    "ModuleMode",
    "WaterSensorFlooded",
    "ModuleState",
    "ModuleParameters",
    "ModuleNotification",
    "FirmwareVersion",
    "UserDeviceName",
    "MAC_WiFi",
)
