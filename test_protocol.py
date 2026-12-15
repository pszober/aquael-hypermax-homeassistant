"""Standard-library tests of the exact UDP protocol; no HA or real pump required."""
import asyncio
import copy
import importlib
import json
from pathlib import Path
import sys
import types
import unittest

# Import the standalone protocol module without executing HA's __init__.
component = Path(__file__).resolve().parents[1] / "custom_components" / "aquael_hypermax"
package = types.ModuleType("test_hypermax")
package.__path__ = [str(component)]
sys.modules[package.__name__] = package
api = importlib.import_module("test_hypermax.api")
const = importlib.import_module("test_hypermax.const")

CAPTURE_STATUS = {
    "FilterStaticEfficiency": 50,
    "FilterCurrentTemperature": 24.23,
    "FilterStaticTemperature": 20,
    "ModuleMode": {"Heater": "Static", "Pump": "Static"},
    "WaterSensorFlooded": True,
    "ModuleState": {
        "Bluetooth": "Off", "Display": "On", "Heater": "Off",
        "Pump": "On", "WiFi": "Off",
    },
    "ModuleParameters": {
        "Display": {"Pin": {"State": "Off", "Code": 0}, "Units": "Metric"},
        "Heater": {
            "TemperatureOffset": 0, "TemperatureLabel": "",
            "TopHeaterPower": 0, "BottomHeaterPower": 0,
        },
    },
    "ModuleNotification": {
        "Heater": {"TemperatureMax": 29, "TemperatureMin": 26, "State": "Off"},
        "HyperMaxCore": {},
    },
    "FirmwareVersion": {"hmi": "2.29.2", "bldc": "1.46.4", "core": "4.2.685"},
    "UserDeviceName": "HYPERMAX",
    "MAC_WiFi": "02:AA:BB:CC:DD:EE",
}


class MockFilter(asyncio.DatagramProtocol):
    def __init__(self):
        self.state = copy.deepcopy(CAPTURE_STATUS)
        self.received = []
        self.drop = False
        self.reject = False
        self.ignore_new_speed = False
        self.drop_ack = False
        self.change_heater_on_pump_write = False

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        self.received.append((data, addr))
        if self.drop or addr[1] != const.PORT or not data.endswith(b"\r\n"):
            return
        command = json.loads(data)
        if "Get" in command:
            response = {"GetResponse": {key: self.state[key] for key in command["Get"]}}
        else:
            setter = command["Set"]
            module = setter["ModuleState"]["Module"]
            state = setter["ModuleState"]["State"]
            assert module in ("Pump", "Heater") and state in ("On", "Off")
            if not self.reject and not self.ignore_new_speed:
                self.state["ModuleState"][module] = state
                if module == "Pump" and self.change_heater_on_pump_write:
                    self.state["ModuleState"]["Heater"] = "Off"
                for key in ("FilterStaticEfficiency", "FilterStaticTemperature"):
                    if key in setter:
                        self.state[key] = setter[key]
            if self.drop_ack:
                return
            response = {
                "SetResponse": {
                    key: "ERROR" if self.reject else "OK"
                    for key in setter
                }
            }
        self.transport.sendto(json.dumps(response).encode(), addr)

    @property
    def writes(self):
        return [json.loads(payload) for payload, _ in self.received if "Set" in json.loads(payload)]


def public_status():
    expected = copy.deepcopy(CAPTURE_STATUS)
    expected["ModuleParameters"]["Display"]["Pin"].pop("Code")
    return expected


class ProtocolTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        loop = asyncio.get_running_loop()
        self.transport, self.mock = await loop.create_datagram_endpoint(
            MockFilter, local_addr=("127.0.0.2", const.PORT)
        )
        self.client = api.AquaelClient(
            "127.0.0.2", asyncio.Lock(), CAPTURE_STATUS["MAC_WiFi"],
            timeout=0.15, local_bind="127.0.0.1",
        )

    async def asyncTearDown(self):
        self.transport.close()
        await asyncio.sleep(0)

    async def test_complete_status_and_source_port(self):
        self.assertEqual(await self.client.async_read_status(), public_status())
        payload, address = self.mock.received[0]
        self.assertEqual(address[1], 2390)
        self.assertEqual(payload, (json.dumps({"Get": list(const.POLL_FIELDS)}, separators=(",", ":"))+"\r\n").encode())
        self.assertEqual(self.mock.writes, [])

    async def test_speed_command_ack_and_readback(self):
        self.assertEqual((await self.client.async_set_speed(58))["FilterStaticEfficiency"], 58)
        self.assertEqual(len(self.mock.writes), 1)
        self.assertEqual(self.mock.received[1][0], b'{"Set":{"FilterStaticEfficiency":58,"ModuleState":{"Module":"Pump","State":"On"}}}\r\n')
        self.assertEqual(len(self.mock.received), 3)

    async def test_boundaries_and_no_unnecessary_write(self):
        await self.client.async_set_speed(50)
        self.assertEqual(len(self.mock.writes), 0)
        await self.client.async_set_speed(100)
        await self.client.async_set_speed(50)
        self.assertEqual(len(self.mock.writes), 2)
        for value in (49, 101, 50.5, True, float("nan")):
            with self.assertRaises(api.AquaelError):
                await self.client.async_set_speed(value)
        self.assertEqual(len(self.mock.writes), 2)

    async def test_stopped_pump_no_write(self):
        self.mock.state["ModuleState"]["Pump"] = "Off"
        with self.assertRaisesRegex(api.AquaelError, "stopped"):
            await self.client.async_set_speed(58)
        self.assertEqual(self.mock.writes, [])

    async def test_wrong_device_no_write(self):
        self.mock.state["MAC_WiFi"] = "00:11:22:33:44:55"
        with self.assertRaisesRegex(api.AquaelError, "MAC changed"):
            await self.client.async_set_speed(58)
        self.assertEqual(self.mock.writes, [])

    async def test_rejected_ack_no_retry(self):
        self.mock.reject = True
        with self.assertRaisesRegex(api.AquaelError, "acknowledge"):
            await self.client.async_set_speed(58)
        self.assertEqual(len(self.mock.writes), 1)

    async def test_mismatch_on_readback(self):
        self.mock.ignore_new_speed = True
        with self.assertRaisesRegex(api.AquaelError, "could not be verified"):
            await self.client.async_set_speed(58)
        self.assertEqual(len(self.mock.writes), 1)

    async def test_pump_switch_roundtrip(self):
        off = await self.client.async_set_pump(False)
        self.assertEqual(off["ModuleState"]["Pump"], "Off")
        self.assertEqual(self.mock.received[1][0], b'{"Set":{"ModuleState":{"Module":"Pump","State":"Off"}}}\r\n')
        on = await self.client.async_set_pump(True)
        self.assertEqual(on["ModuleState"]["Pump"], "On")
        self.assertEqual(len(self.mock.writes), 2)
        self.assertEqual(self.mock.writes[-1], {"Set":{"ModuleState":{"Module":"Pump","State":"On"}}})

    async def test_pump_pause_preserves_enabled_thermostat_and_target(self):
        self.mock.state["ModuleState"]["Heater"] = "On"
        self.mock.state["FilterStaticTemperature"] = 22.5
        # The capture showed nonzero raw power fields even while paused.
        # They are not verified instantaneous electrical output.
        self.mock.state["ModuleParameters"]["Heater"]["TopHeaterPower"] = 30
        self.mock.state["ModuleParameters"]["Heater"]["BottomHeaterPower"] = 30
        off = await self.client.async_set_pump(False)
        self.assertEqual(off["ModuleState"]["Pump"], "Off")
        self.assertEqual(off["ModuleState"]["Heater"], "On")
        self.assertEqual(off["FilterStaticTemperature"], 22.5)
        self.assertEqual(
            self.mock.received[1][0],
            b'{"Set":{"ModuleState":{"Module":"Pump","State":"Off"}}}\r\n',
        )
        on = await self.client.async_set_pump(True)
        self.assertEqual(on["ModuleState"]["Pump"], "On")
        self.assertEqual(on["ModuleState"]["Heater"], "On")
        self.assertEqual(on["FilterStaticTemperature"], 22.5)
        self.assertEqual(
            self.mock.writes,
            [
                {"Set": {"ModuleState": {"Module": "Pump", "State": "Off"}}},
                {"Set": {"ModuleState": {"Module": "Pump", "State": "On"}}},
            ],
        )

    async def test_pump_pause_blocked_on_unverified_firmware(self):
        self.mock.state["ModuleState"]["Heater"] = "On"
        for key in ("core", "hmi", "bldc"):
            self.mock.state["FirmwareVersion"] = copy.deepcopy(
                CAPTURE_STATUS["FirmwareVersion"]
            )
            self.mock.state["FirmwareVersion"][key] = "unknown"
            with self.assertRaisesRegex(api.AquaelError, "unverified firmware"):
                await self.client.async_set_pump(False)
        self.mock.state["FirmwareVersion"] = None
        with self.assertRaisesRegex(api.AquaelError, "unverified firmware"):
            await self.client.async_set_pump(False)
        self.assertEqual(self.mock.writes, [])

    async def test_pump_pause_blocked_in_unverified_mode(self):
        self.mock.state["ModuleState"]["Heater"] = "On"
        for module in ("Heater", "Pump"):
            self.mock.state["ModuleMode"] = {"Heater": "Static", "Pump": "Static"}
            self.mock.state["ModuleMode"][module] = "Schedule"
            with self.assertRaisesRegex(api.AquaelError, "Static mode"):
                await self.client.async_set_pump(False)
        self.assertEqual(self.mock.writes, [])

    async def test_pump_pause_surfaces_unexpected_thermostat_change(self):
        self.mock.state["ModuleState"]["Heater"] = "On"
        self.mock.change_heater_on_pump_write = True
        with self.assertRaisesRegex(api.AquaelError, "Thermostat settings changed"):
            await self.client.async_set_pump(False)
        self.assertEqual(len(self.mock.writes), 1)

    async def test_pump_pause_lost_ack_does_not_repeat_write(self):
        self.mock.state["ModuleState"]["Heater"] = "On"
        self.mock.drop_ack = True
        with self.assertRaisesRegex(api.AquaelError, "timed out"):
            await self.client.async_set_pump(False)
        self.assertEqual(len(self.mock.writes), 1)
        status = await self.client.async_read_status()
        self.assertEqual(status["ModuleState"]["Pump"], "Off")
        self.assertEqual(status["ModuleState"]["Heater"], "On")

    async def test_pump_pause_rejected_ack_no_retry(self):
        self.mock.state["ModuleState"]["Heater"] = "On"
        self.mock.reject = True
        with self.assertRaisesRegex(api.AquaelError, "acknowledge"):
            await self.client.async_set_pump(False)
        self.assertEqual(len(self.mock.writes), 1)

    async def test_pump_pause_mismatch_no_retry(self):
        self.mock.state["ModuleState"]["Heater"] = "On"
        self.mock.ignore_new_speed = True
        with self.assertRaisesRegex(api.AquaelError, "could not be verified"):
            await self.client.async_set_pump(False)
        self.assertEqual(len(self.mock.writes), 1)

    async def test_pump_off_blocked_if_heater_unknown(self):
        self.mock.state["ModuleState"].pop("Heater")
        with self.assertRaisesRegex(api.AquaelError, "Thermostat state is unknown"):
            await self.client.async_set_pump(False)
        self.assertEqual(self.mock.writes, [])

    async def test_heater_switch_preserves_target(self):
        await self.client.async_set_heater(enabled=True)
        self.assertEqual(self.mock.writes[-1], {"Set":{"FilterStaticTemperature":20,"ModuleState":{"Module":"Heater","State":"On"}}})
        await self.client.async_set_heater(enabled=False)
        self.assertEqual(self.mock.writes[-1], {"Set":{"FilterStaticTemperature":20,"ModuleState":{"Module":"Heater","State":"Off"}}})

    async def test_adjust_target_rejected_when_heater_off(self):
        for value in (20.1, 25.3, 33, 20):
            with self.assertRaisesRegex(api.AquaelError, "Enable the thermostat"):
                await self.client.async_set_heater(temperature=value)
        self.assertEqual(self.mock.writes, [])
        self.assertEqual(self.mock.state["FilterStaticTemperature"], 20)

    async def test_enable_and_set_target_requires_two_steps(self):
        with self.assertRaisesRegex(api.AquaelError, "Enable the thermostat"):
            await self.client.async_set_heater(enabled=True, temperature=24)
        self.assertEqual(self.mock.writes, [])
        await self.client.async_set_heater(enabled=True)
        outcome = await self.client.async_set_heater(temperature=24)
        self.assertEqual(outcome["FilterStaticTemperature"], 24)
        self.assertEqual(outcome["ModuleState"]["Heater"], "On")

    async def test_off_and_set_target_rejected(self):
        self.mock.state["ModuleState"]["Heater"] = "On"
        with self.assertRaisesRegex(api.AquaelError, "Enable the thermostat"):
            await self.client.async_set_heater(enabled=False, temperature=24)
        self.assertEqual(self.mock.writes, [])

    async def test_heater_temp_on(self):
        self.mock.state["ModuleState"]["Heater"] = "On"
        outcome = await self.client.async_set_heater(temperature=22.2)
        self.assertEqual(outcome["FilterStaticTemperature"], 22.2)
        self.assertEqual(self.mock.writes[-1]["Set"]["ModuleState"]["State"], "On")

    async def test_heater_temp_validation(self):
        for value in (19.9, 33.1, 22.25, float("nan"), True):
            with self.assertRaises(api.AquaelError):
                await self.client.async_set_heater(temperature=value)
        self.assertEqual(self.mock.writes, [])

    async def test_pump_off_blocks_heater_on(self):
        self.mock.state["ModuleState"]["Pump"] = "Off"
        with self.assertRaisesRegex(api.AquaelError, "Start the pump"):
            await self.client.async_set_heater(enabled=True)
        self.assertEqual(self.mock.writes, [])

    async def test_nonstatic_mode_block(self):
        self.mock.state["ModuleMode"]["Pump"] = "Schedule"
        self.mock.state["ModuleMode"]["Heater"] = "Schedule"
        self.mock.state["ModuleState"]["Heater"] = "On"
        with self.assertRaisesRegex(api.AquaelError, "Static mode"):
            await self.client.async_set_speed(58)
        with self.assertRaisesRegex(api.AquaelError, "Static mode"):
            await self.client.async_set_heater(temperature=22)
        self.assertEqual(self.mock.writes, [])

    async def test_thermostat_can_turn_off_nonstatic(self):
        self.mock.state["ModuleMode"]["Heater"] = "Schedule"
        self.mock.state["ModuleState"]["Heater"] = "On"
        self.assertEqual((await self.client.async_set_heater(enabled=False))["ModuleState"]["Heater"], "Off")

    async def test_no_display_pin_in_public_data(self):
        status = await self.client.async_read_status()
        self.assertNotIn("Code", status["ModuleParameters"]["Display"]["Pin"])
        self.assertEqual(status["ModuleParameters"]["Display"]["Pin"]["State"], "Off")

    async def test_heater_readback_rejects_mismatch(self):
        self.mock.state["ModuleState"]["Heater"] = "On"
        self.mock.ignore_new_speed = True
        with self.assertRaisesRegex(api.AquaelError, "could not be verified"):
            await self.client.async_set_heater(temperature=24)
        self.assertEqual(len(self.mock.writes), 1)

    async def test_heater_lost_ack_not_repeated(self):
        self.mock.drop_ack = True
        with self.assertRaisesRegex(api.AquaelError, "timed out"):
            await self.client.async_set_heater(enabled=True)
        self.assertEqual(len(self.mock.writes), 1)
        self.assertEqual((await self.client.async_read_status())["ModuleState"]["Heater"], "On")

    async def test_timeout_and_recovery(self):
        self.mock.drop = True
        with self.assertRaisesRegex(api.AquaelError, "timed out"):
            await self.client.async_read_status()
        self.mock.drop = False
        self.assertEqual((await self.client.async_read_status())["FilterStaticEfficiency"], 50)

    async def test_lost_write_ack_does_not_repeat_write(self):
        self.mock.drop_ack = True
        with self.assertRaisesRegex(api.AquaelError, "timed out"):
            await self.client.async_set_speed(58)
        self.assertEqual(len(self.mock.writes), 1)
        self.assertEqual((await self.client.async_read_status())["FilterStaticEfficiency"], 58)

    async def test_concurrent_reads_serialized(self):
        result = await asyncio.gather(*(self.client.async_read_status() for _ in range(5)))
        self.assertEqual(len(result), 5)
        self.assertTrue(all(r == public_status() for r in result))


if __name__ == "__main__":
    unittest.main()
