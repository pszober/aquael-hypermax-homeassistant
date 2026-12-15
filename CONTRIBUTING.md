# Contributing

Thank you for helping improve this unofficial integration. Please open an issue to
discuss new protocol features, safety-related changes, and significant changes
before submitting a pull request.

## Development

Clone the repository, make a branch and run:

```bash
python -m unittest discover -s tests -v
python -m compileall -q custom_components
```

The client tests use local loopback UDP between simulated endpoints. They do not
contact real aquarium equipment. If you have Home Assistant and a Hypermax Link,
test integration changes on your own installation when safe to do so.

Preserve stable entity identifiers and the device MAC check. Use only observed,
verified protocol fields. Do not add a mutating command until its payload,
acknowledgement, readback and interactions with the device's operating modes are
understood. Use appropriate safety precautions for actual aquarium equipment.
Never rely on software state alone as proof of water flow or heating.

## Reporting problems

Please include your device model, firmware, Home Assistant version, integration
version, reproducible steps and redacted relevant logs. Do not attach full packet
captures to a public issue. Raw captures can include device IDs, network
information and the device's display security code. Redact and share only relevant
protocol fields if needed.

## Pull requests

Explain what changed, describe protocol evidence and tests, and include only
relevant source files. Never commit passwords, tokens, private captures or logs.
All contributions are expected to be offered under the project's licence.
