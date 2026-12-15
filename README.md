# Aquael Hypermax Link for Home Assistant

<p align="center">
  <img src="custom_components/aquael_hypermax/brand/icon.png" width="128" alt="Unofficial aquarium filter integration icon">
</p>

**An unofficial Home Assistant integration for the Aquael Hypermax Link aquarium filter.**

Control and monitor the filter using its local UDP protocol, with no cloud
account, MQTT bridge or additional Python packages. This is an early community
testing release, not an official Aquael or Home Assistant project.

[Report a bug](https://github.com/pszober/aquael-hypermax-homeassistant/issues/new?template=bug_report.yml) ·
[Suggest a feature](https://github.com/pszober/aquael-hypermax-homeassistant/issues/new?template=feature_request.yml)

## Supported features

| Feature | Home Assistant entity |
| --- | --- |
| Pump on/off | Switch |
| Pump speed (50–100%, in 1% steps) | Number and reported-speed sensor |
| Heater on/off and temperature setpoint (20–33°C, in 0.1°C steps) | Climate |
| Actual water temperature | Sensor |
| Pump/heater enable states and operating modes | Binary sensors and sensors |
| Temperature calibration and notification thresholds | Read-only diagnostic sensors |
| Temperature notifications enabled | Read-only binary sensor |
| Display security state | Read-only binary sensor; no PIN exposed |
| Firmware versions | Device information and sensors |

The integration updates approximately every 10 seconds and verifies live
responses to control commands. Target temperature selection is disabled while
the heater is off. Existing settings are read from the filter rather than
overwritten on installation.

Read-only raw heater-power, Wi-Fi module and water-sensor flags are disabled
by default because their precise semantics or units are still being investigated.

### Tested device

- Aquael Hypermax Link, core firmware 4.2.685, display firmware 2.29.2 and motor
  firmware 1.46.4.
- Releases through 0.2.2 have been installed on a real Hypermax Link and Home Assistant.
- For 0.2.3, the official app's pump-pause command has been captured and a
  supervised plug-power observation supported native heater suspension on the
  listed firmware. The revised HA control is covered by simulated protocol tests;
  it requires a supervised live HA test before wider deployment.

Other Aquael models (including lighting and Bluetooth-only filters) have not
been tested or claimed as supported.

## Installation

### HACS custom repository

Once this repository is public:

1. Open HACS in Home Assistant.
2. Open the menu and choose **Custom repositories**.
3. Enter `https://github.com/pszober/aquael-hypermax-homeassistant`.
4. Select **Integration**, add the repository, and download **Aquael Hypermax Link**.
5. Restart Home Assistant.
6. Open Settings → Devices & services → Add integration. Search for
   **Aquael Hypermax Link**, then enter your filter's local IPv4 address.

This repository is intended for use through HACS as a custom repository while
community testing is underway. It is not yet listed in the default HACS catalogue.

### Manual installation

1. Download the source archive from a release or the repository.
2. Copy the complete `custom_components/aquael_hypermax` directory into
   `custom_components` in your Home Assistant configuration directory.
3. Check that the component's manifest is located at
   `/config/custom_components/aquael_hypermax/manifest.json`.
4. Restart Home Assistant and add the integration from Settings → Devices & services.

### Setup

Home Assistant and the filter need local UDP connectivity on port 2390. Both
source and destination ports must be 2390. Reserve the filter's IP in DHCP so it
does not change unexpectedly. No configuration.yaml change is needed.

An existing installation can be upgraded without re-adding the integration;
device and entity identifiers are based on the configured filter's MAC address.
The device's MAC is used to verify identity, not to expose its personal data
on the Internet.

## Important operation notes

- The controls use the filter's verified static operating mode.
- On the tested firmware combination above, with both modules in Static mode,
  stopping the pump leaves the enabled thermostat and its target unchanged.
  The command matches the official app; the filter handles heating suspension
  and resumption. Other firmware, unknown heater state, and non-static modes
  retain the precaution of requiring the thermostat to be off before stopping
  the pump.
- Enabling the thermostat or adjusting its target while the pump is stopped
  remains blocked. An enabled thermostat is not necessarily actively heating.
- Live HA validation of the revised behaviour is still pending. Never rely on
  software flags or this integration as independent confirmation of physical
  flow or heating, or as the sole aquarium safety or life-support control.
  Use the device's own protections and suitable monitoring.
- The thermostat setpoint is not editable when the heater is off. Enable the
  thermostat first, then set the temperature in a separate action.
- Do not use the Aquael app and Home Assistant to make conflicting simultaneous
  changes. No atomic conditional write or transaction ID has been confirmed.
- Commands are sent once, checked for an acknowledgement and read back.
  If a reply is lost, check the device/app because a command might still have
  been applied.
- Module enable flags are not independently measured heater output or water flow.
  The water-sensor flag has no confirmed leak or dry-running interpretation.
- The local UDP protocol is unencrypted, with no authentication observed. Never
  expose it to untrusted networks or forward UDP port 2390 to the Internet.

## Roadmap

Community help is particularly welcome for:

- Night temperature shift and device schedules
- Feeding modes and flow patterns
- Filter fault alarms
- Automatic device discovery
- Compatibility reports for other firmware and Home Assistant versions

Please open an issue rather than guessing device control commands. The maintainer
is particularly interested in safe, reproducible testing on different installations.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) for testing and pull request guidance.
Run the standalone protocol tests with:

```bash
python -m unittest discover -s tests -v
```

These tests do not contact your aquarium. Raw capture files, display PINs and
personal device identifiers should never be posted publicly.

## Licence

MIT — see [LICENSE](LICENSE).

This community integration is independently developed and is not affiliated
with, endorsed by, or supported by Aquael or the Home Assistant project. Product
names are used only to identify compatible hardware.
