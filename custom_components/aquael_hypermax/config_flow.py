"""Set up an Aquael Hypermax using its confirmed LAN IP."""
from __future__ import annotations

import logging

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST

from .api import AquaelClient, AquaelError, normalize_mac, validate_host
from .const import CONF_MAC, DOMAIN
from .coordinator import shared_lock

_LOGGER = logging.getLogger(__name__)


class AquaelHypermaxConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(
        self, user_input: dict | None = None
    ) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            try:
                host = validate_host(user_input[CONF_HOST])
            except AquaelError:
                errors[CONF_HOST] = "invalid_host"
            else:
                try:
                    client = AquaelClient(host, shared_lock(self.hass))
                    data = await client.async_read_status()
                    mac = normalize_mac(data["MAC_WiFi"])
                except AquaelError as err:
                    _LOGGER.debug("Could not configure Hypermax: %s", err)
                    errors["base"] = "cannot_connect"
                else:
                    await self.async_set_unique_id(mac)
                    self._abort_if_unique_id_configured()
                    name = data.get("UserDeviceName") or "Hypermax Link"
                    return self.async_create_entry(
                        title=str(name),
                        data={CONF_HOST: host, CONF_MAC: mac},
                    )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {vol.Required(CONF_HOST): str}
            ),
            errors=errors,
        )
