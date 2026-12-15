"""Local UDP client for the Hypermax Link's observed JSON protocol."""
from __future__ import annotations

import asyncio
import ipaddress
import json
import math
import socket
from typing import Any

from .const import MAX_SPEED, MAX_TEMP, MIN_SPEED, MIN_TEMP, POLL_FIELDS, PORT


class AquaelError(Exception):
    """The device did not return a usable response."""


def normalize_mac(mac: Any) -> str:
    """Return a stable identity; never accept an absent or malformed MAC."""
    if not isinstance(mac, str):
        raise AquaelError("Missing or invalid device MAC address")
    clean = mac.replace(":", "").replace("-", "").lower()
    if len(clean) != 12 or any(c not in "0123456789abcdef" for c in clean):
        raise AquaelError("Invalid device MAC address")
    return clean


def validate_host(host: str) -> str:
    """Require a local-network IPv4 address rather than a URL."""
    try:
        addr = ipaddress.IPv4Address(host.strip())
    except (ValueError, AttributeError) as err:
        raise AquaelError("Enter the filter's IPv4 address") from err
    if addr.is_unspecified or addr.is_multicast or not addr.is_private:
        raise AquaelError("Enter a private unicast IPv4 address")
    return str(addr)


class AquaelClient:
    """Perform serialized requests using the mandatory local UDP port 2390."""

    def __init__(
        self,
        host: str,
        lock: asyncio.Lock,
        expected_mac: str | None = None,
        *,
        timeout: float = 4,
        local_bind: str = "0.0.0.0",
    ) -> None:
        self.host = validate_host(host)
        self.lock = lock
        self.expected_mac = normalize_mac(expected_mac) if expected_mac else None
        self.timeout = timeout
        self._local_bind = local_bind

    async def _exchange(
        self, command: dict[str, Any], response_key: str
    ) -> dict[str, Any]:
        """Send one datagram and receive a JSON response from the configured IP."""
        payload = (json.dumps(command, separators=(",", ":")) + "\r\n").encode()
        loop = asyncio.get_running_loop()
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.setblocking(False)
                # The app uses 2390 at both ends; ephemeral source ports timed out.
                sock.bind((self._local_bind, PORT))
                # Connected UDP sockets only accept packets from the configured peer.
                await loop.sock_connect(sock, (self.host, PORT))
                await asyncio.wait_for(loop.sock_sendall(sock, payload), self.timeout)
                async with asyncio.timeout(self.timeout):
                    while True:
                        raw = await loop.sock_recv(sock, 65535)
                        if not raw:
                            raise AquaelError("Empty response from filter")
                        try:
                            message = json.loads(raw)
                        except (UnicodeDecodeError, json.JSONDecodeError):
                            # Don't mistake discovery replies or text for a JSON response.
                            continue
                        if isinstance(message, dict) and isinstance(
                            message.get(response_key), dict
                        ):
                            response = message[response_key]
                            if response_key == "GetResponse" and not set(
                                command["Get"]
                            ).issubset(response):
                                # Ignore unrelated or delayed partial responses.
                                continue
                            return response
        except TimeoutError as err:
            raise AquaelError(f"Filter timed out at {self.host}:{PORT}") from err
        except OSError as err:
            raise AquaelError(f"UDP communication failed at {self.host}:{PORT}: {err}") from err

    async def _read_locked(self) -> dict[str, Any]:
        data = await self._exchange({"Get": list(POLL_FIELDS)}, "GetResponse")
        mac = normalize_mac(data.get("MAC_WiFi"))
        if self.expected_mac is not None and mac != self.expected_mac:
            raise AquaelError("Device MAC changed; check the filter's IP address")
        speed = data.get("FilterStaticEfficiency")
        temp = data.get("FilterCurrentTemperature")
        if (
            isinstance(speed, bool)
            or not isinstance(speed, (int, float))
            or not math.isfinite(speed)
            or not 0 <= speed <= 100
        ):
            raise AquaelError("Invalid pump speed received")
        if (
            isinstance(temp, bool)
            or not isinstance(temp, (int, float))
            or not math.isfinite(temp)
        ):
            raise AquaelError("Invalid water temperature received")
        state = data.get("ModuleState")
        if not isinstance(state, dict) or state.get("Pump") not in ("On", "Off"):
            raise AquaelError("Missing pump state")
        target = data.get("FilterStaticTemperature")
        if (
            isinstance(target, bool)
            or not isinstance(target, (int, float))
            or not math.isfinite(target)
        ):
            raise AquaelError("Invalid heater target temperature received")
        # Never publish the device's display security code in HA state.
        params = data.get("ModuleParameters")
        if isinstance(params, dict):
            display = params.get("Display")
            if isinstance(display, dict) and isinstance(display.get("Pin"), dict):
                display["Pin"].pop("Code", None)
        self.expected_mac = mac
        return data

    async def async_read_status(self) -> dict[str, Any]:
        """Read all verified parameters in a single request."""
        async with self.lock:
            return await self._read_locked()

    async def async_set_speed(self, speed: float) -> dict[str, Any]:
        """Set a static speed once, only while the intended pump is running."""
        if (
            isinstance(speed, bool)
            or not isinstance(speed, (int, float))
            or not math.isfinite(speed)
            or not MIN_SPEED <= speed <= MAX_SPEED
            or int(speed) != speed
        ):
            raise AquaelError(f"Pump speed must be an integer from {MIN_SPEED} to {MAX_SPEED}%")
        speed = int(speed)
        async with self.lock:
            before = await self._read_locked()
            if before["ModuleState"]["Pump"] != "On":
                raise AquaelError("Pump is stopped; no speed command was sent")
            self._require_static(before, "Pump")
            if before["FilterStaticEfficiency"] == speed:
                return before
            # Reproduce the observed static-speed app command exactly.
            ack = await self._exchange(
                {
                    "Set": {
                        "FilterStaticEfficiency": speed,
                        "ModuleState": {"Module": "Pump", "State": "On"},
                    }
                },
                "SetResponse",
            )
            if (
                ack.get("FilterStaticEfficiency") != "OK"
                or ack.get("ModuleState") != "OK"
            ):
                raise AquaelError("Filter did not acknowledge both speed-command fields")
            after = await self._read_locked()
            if (
                after["FilterStaticEfficiency"] != speed
                or after["ModuleState"]["Pump"] != "On"
            ):
                raise AquaelError("Speed change could not be verified; check the filter")
            return after

    @staticmethod
    def _require_static(data: dict[str, Any], module: str) -> None:
        mode = data.get("ModuleMode")
        if not isinstance(mode, dict) or mode.get(module) != "Static":
            raise AquaelError(
                f"{module} is not in verified Static mode; use the Aquael app to change its mode"
            )

    @staticmethod
    def _validate_target(value: float) -> float:
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or not MIN_TEMP <= value <= MAX_TEMP
            or not math.isclose(value, round(value, 1), abs_tol=0.00001, rel_tol=0)
        ):
            raise AquaelError(
                f"Heater target must be {MIN_TEMP}–{MAX_TEMP} °C in 0.1 °C steps"
            )
        return round(value, 1)

    async def async_set_pump(self, enabled: bool) -> dict[str, Any]:
        """Reproduce the observed pump switch command and verify the result."""
        if not isinstance(enabled, bool):
            raise AquaelError("Pump state must be on or off")
        requested = "On" if enabled else "Off"
        async with self.lock:
            before = await self._read_locked()
            if before["ModuleState"]["Pump"] == requested:
                return before
            heater_state = before["ModuleState"].get("Heater")
            if enabled:
                self._require_static(before, "Pump")
            elif heater_state != "Off":
                if heater_state != "On":
                    raise AquaelError(
                        "Thermostat state is unknown; turn it off before stopping the pump"
                    )
                self._require_static(before, "Pump")
                self._require_static(before, "Heater")
                # AH-001: the official app sends only Pump Off. On the tested
                # firmware, a supervised plug-power observation supported
                # native heating suspension with the thermostat still enabled.
                # Do not assume the same behaviour on unverified firmware.
                firmware = before.get("FirmwareVersion")
                tested = {"core": "4.2.685", "hmi": "2.29.2", "bldc": "1.46.4"}
                if not isinstance(firmware, dict) or any(
                    firmware.get(key) != value for key, value in tested.items()
                ):
                    raise AquaelError(
                        "Turn the thermostat off before stopping the pump on unverified firmware"
                    )
            ack = await self._exchange(
                {"Set": {"ModuleState": {"Module": "Pump", "State": requested}}},
                "SetResponse",
            )
            if ack.get("ModuleState") != "OK":
                raise AquaelError("Filter did not acknowledge the pump command")
            after = await self._read_locked()
            if after["ModuleState"]["Pump"] != requested:
                raise AquaelError("Pump state could not be verified; check the filter")
            if heater_state == "On" and (
                after["ModuleState"].get("Heater") != "On"
                or not math.isclose(
                    after["FilterStaticTemperature"],
                    before["FilterStaticTemperature"],
                    abs_tol=0.02,
                    rel_tol=0,
                )
            ):
                raise AquaelError(
                    "Thermostat settings changed during the pump command; check the filter"
                )
            return after

    async def async_set_heater(
        self, *, enabled: bool | None = None, temperature: float | None = None
    ) -> dict[str, Any]:
        """Set a static thermostat target/enable state without implicitly enabling it."""
        if enabled is not None and not isinstance(enabled, bool):
            raise AquaelError("Heater state must be on or off")
        if temperature is not None:
            temperature = self._validate_target(temperature)
        async with self.lock:
            before = await self._read_locked()
            actual_state = before["ModuleState"].get("Heater")
            if actual_state not in ("On", "Off"):
                raise AquaelError("Heater state is unknown; no command sent")
            requested = actual_state if enabled is None else ("On" if enabled else "Off")
            if temperature is not None and (actual_state != "On" or requested != "On"):
                # Enforce the same behavior as the Aquael app even for stale
                # frontend state, direct service calls, and automations.
                raise AquaelError("Enable the thermostat before changing its target temperature")
            if temperature is not None or requested == "On":
                self._require_static(before, "Heater")
            if requested == "On" and before["ModuleState"]["Pump"] != "On":
                raise AquaelError("Start the pump before enabling or adjusting the heater")
            raw_target = before["FilterStaticTemperature"]
            # The app sends its current target with both heater On and Off.
            if temperature is None:
                target = self._validate_target(raw_target)
            else:
                target = temperature
            if requested == actual_state and math.isclose(
                target, raw_target, abs_tol=0.02, rel_tol=0
            ):
                return before
            ack = await self._exchange(
                {
                    "Set": {
                        "FilterStaticTemperature": target,
                        "ModuleState": {"Module": "Heater", "State": requested},
                    }
                },
                "SetResponse",
            )
            if ack.get("FilterStaticTemperature") != "OK" or ack.get("ModuleState") != "OK":
                raise AquaelError("Filter did not acknowledge both thermostat command fields")
            after = await self._read_locked()
            if (
                after["ModuleState"].get("Heater") != requested
                or not math.isclose(
                    after["FilterStaticTemperature"], target, abs_tol=0.02, rel_tol=0
                )
            ):
                raise AquaelError("Thermostat change could not be verified; check the filter")
            return after
