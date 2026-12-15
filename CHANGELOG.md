# Changelog

## 0.2.2 — initial community testing package

- Added HACS metadata, GitHub validation workflows, public repository documentation,
  an original icon, contribution guidance and issue templates.
- Removed installation-specific defaults and identifying network information.
- Based on the 0.2.1 protocol and thermostat implementation; no additional device
  control commands were introduced in this packaging release.

## 0.2.1

- Hide the target-temperature control when the thermostat is off.
- Reject setpoint changes while disabled, including direct service calls.

## 0.2.0

- Added a pump switch and native climate thermostat with 20–33°C setpoint range.
- Added mode diagnostics and display security status; the security code is omitted.
- Improved polling to 10 seconds, with guarded writes and readback verification.

## 0.1.0

- First local UDP integration: identification, status polling, water temperature,
  module state, speed control and firmware information.
