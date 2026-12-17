# Chrono Hardware Assurance

Chrono Hardware Assurance is the hardware discovery and validation entry point
for ChronoOS deployments.

## Supported discovery environments

| Environment | Discovery |
|---|---|
| Android / Termux | Android properties, CPU, memory, storage, network, exposed sensors and USB serial |
| Linux | CPU, memory, storage, network, USB serial, Bluetooth and exposed sensor interfaces |
| OpenWrt router | Linux inventory plus OpenWrt release and board information when `ubus` is available |
| micro:bit / USB boards | USB serial port discovery when exposed by the host |
| ESP32 / USB adapters | USB serial port discovery when exposed by the host |

Discovery does not imply that a driver or application protocol works.

## Run on the device

```bash
python tools/chrono-hw/chrono_hw.py --pretty
python tools/chrono-hw/chrono_hw.py --pretty --output /tmp/chrono-hardware.json
```

Run the script directly on each target. For example, run it in Termux on
Android, and on the router's own shell on OpenWrt if Python 3 is available.

## Evidence levels

- `INVENTORIED`: the host and exposed hardware interfaces were discovered.
- `INTERFACE_DETECTED`: a device interface such as USB serial was found.
- `FUNCTIONAL_PASS`: a device-specific functional test completed successfully.
- `QUALIFIED`: required functional tests and deployment-specific acceptance checks passed.

Chrono must not label a device supported merely because it was detected.
A micro:bit USB serial port, for example, is not proof that flashing,
Bluetooth communication or sensor data exchange works.

## Safety

The initial inventory is read-only. It does not flash firmware, reset devices,
change router settings, scan external networks, or transmit serial commands.
Functional tests must be separate, explicit and device-specific.

Reports should include device model, architecture, OS or firmware version,
test version, timestamp, test results and any skipped capabilities.
