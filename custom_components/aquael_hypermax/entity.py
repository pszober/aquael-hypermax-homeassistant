"""Shared device information and state access."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import AquaelCoordinator


class AquaelEntity(CoordinatorEntity[AquaelCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: AquaelCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.mac}_{key}"
        data = coordinator.data
        firmware = data.get("FirmwareVersion")
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.mac)},
            manufacturer="Aquael",
            model="Hypermax Link",
            name=data.get("UserDeviceName") or "Hypermax Link",
            sw_version=firmware.get("core") if isinstance(firmware, dict) else None,
        )

    def value_at(self, *path: str):
        value = self.coordinator.data
        for key in path:
            if not isinstance(value, dict):
                return None
            value = value.get(key)
        return value
