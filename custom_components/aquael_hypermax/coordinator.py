"""Central polling and command coordination."""
from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import AquaelClient, AquaelError
from .const import CONF_MAC, DOMAIN, SCAN_INTERVAL_SECONDS

_LOGGER = logging.getLogger(__name__)


def shared_lock(hass: HomeAssistant) -> asyncio.Lock:
    """All entries and config flows must share the same fixed local UDP port."""
    store = hass.data.setdefault(DOMAIN, {})
    if "udp_lock" not in store:
        store["udp_lock"] = asyncio.Lock()
    return store["udp_lock"]


class AquaelCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll the filter periodically and serialize read/write transactions."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(seconds=SCAN_INTERVAL_SECONDS),
        )
        self.mac = entry.data[CONF_MAC]
        self.client = AquaelClient(entry.data[CONF_HOST], shared_lock(hass), self.mac)

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.client.async_read_status()
        except AquaelError as err:
            raise UpdateFailed(str(err)) from err

    async def async_set_speed(self, speed: float) -> None:
        """Write and confirm against the live filter, never optimistic state."""
        try:
            data = await self.client.async_set_speed(speed)
        except AquaelError as err:
            # The write may have reached the device even if its reply was lost.
            # Refresh the UI, but never automatically repeat a mutating command.
            await self.async_refresh()
            raise HomeAssistantError(str(err)) from err
        self.async_set_updated_data(data)

    async def async_set_pump(self, enabled: bool) -> None:
        """Write and read back the requested pump enable state."""
        try:
            data = await self.client.async_set_pump(enabled)
        except AquaelError as err:
            await self.async_refresh()
            raise HomeAssistantError(str(err)) from err
        self.async_set_updated_data(data)

    async def async_set_heater(
        self, *, enabled: bool | None = None, temperature: float | None = None
    ) -> None:
        """Write and read back the target and heater enable state."""
        try:
            data = await self.client.async_set_heater(
                enabled=enabled, temperature=temperature
            )
        except AquaelError as err:
            await self.async_refresh()
            raise HomeAssistantError(str(err)) from err
        self.async_set_updated_data(data)
