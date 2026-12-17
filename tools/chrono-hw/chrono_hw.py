#!/usr/bin/env python3
"""Chrono Hardware Assurance: read-only hardware discovery."""
import argparse
import glob
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def read_text(path):
    try:
        return Path(path).read_text(errors="replace").strip()
    except (OSError, PermissionError):
        return None


def safe_children(path, skipped, capability):
    try:
        return sorted(Path(path).iterdir())
    except (OSError, PermissionError):
        skipped.append({
            "capability": capability,
            "reason": "permission_denied_or_unavailable",
            "path": str(path)
        })
        return []


def command(args, timeout=3):
    try:
        result = subprocess.run(
            args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, timeout=timeout, check=False
        )
        return result.stdout.strip() if result.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def detect_platform():
    system = platform.system().lower()
    if "ANDROID_ROOT" in os.environ or "com.termux" in os.environ.get("PREFIX", ""):
        return "android-termux"
    if Path("/etc/openwrt_release").exists():
        return "router-openwrt"
    if system == "linux":
        return "linux"
    if system == "darwin":
        return "macos"
    if system == "windows":
        return "windows"
    return "unknown"


def cpu_info():
    model = None
    for line in (read_text("/proc/cpuinfo") or "").splitlines():
        if line.lower().startswith(("model name", "hardware", "processor")):
            model = line.split(":", 1)[-1].strip()
            if model:
                break
    return {
        "architecture": platform.machine() or "unknown",
        "model": model or platform.processor() or "not-exposed"
    }


def memory_info():
    for line in (read_text("/proc/meminfo") or "").splitlines():
        if line.startswith("MemTotal:"):
            try:
                return {"total_kib": int(line.split()[1])}
            except (ValueError, IndexError):
                pass
    return {"total_kib": None}


def storage_info():
    try:
        usage = shutil.disk_usage(str(Path.home()))
        return {
            "path": str(Path.home()),
            "total_bytes": usage.total,
            "free_bytes": usage.free
        }
    except OSError:
        return {"path": str(Path.home()), "total_bytes": None,
                "free_bytes": None}


def network_info(skipped=None):
    skipped = skipped if skipped is not None else []
    interfaces = []
    for item in safe_children("/sys/class/net", skipped, "network_interfaces"):
        interfaces.append({
            "name": item.name,
            "type": read_text(item / "type"),
            "operstate": read_text(item / "operstate"),
            "address": read_text(item / "address")
        })

    # Fallback: use the host's interface listing when sysfs is restricted.
    if not interfaces:
        output = command(["ip", "-o", "link", "show"])
        if output:
            for line in output.splitlines():
                parts = line.split(":", 2)
                if len(parts) >= 2:
                    interfaces.append({
                        "name": parts[1].strip().split("@")[0],
                        "type": None,
                        "operstate": None,
                        "address": None,
                        "source": "ip-link"
                    })
    return interfaces


def usb_serial_info():
    patterns = ("/dev/ttyACM*", "/dev/ttyUSB*", "/dev/ttyAMA*",
                "/dev/serial/by-id/*")
    devices = []
    for pattern in patterns:
        try:
            devices.extend(glob.glob(pattern))
        except OSError:
            pass
    return sorted(set(devices))


def bluetooth_info(skipped=None):
    skipped = skipped if skipped is not None else []
    return [p.name for p in safe_children(
        "/sys/class/bluetooth", skipped, "bluetooth_controller"
    )]


def sensor_info(skipped=None):
    skipped = skipped if skipped is not None else []
    found = []
    for base in ("/sys/bus/iio/devices", "/sys/class/thermal",
                 "/sys/class/power_supply"):
        found.extend(str(p) for p in safe_children(
            base, skipped, "sensor_interfaces"
        ))
    return found


def android_info():
    if detect_platform() != "android-termux":
        return None
    return {
        "model": command(["getprop", "ro.product.model"]),
        "manufacturer": command(["getprop", "ro.product.manufacturer"]),
        "android_release": command(["getprop", "ro.build.version.release"]),
        "sdk": command(["getprop", "ro.build.version.sdk"]),
        "battery_percent": read_text(
            "/sys/class/power_supply/battery/capacity"
        )
    }


def router_info():
    if detect_platform() != "router-openwrt":
        return None
    return {
        "release": read_text("/etc/openwrt_release"),
        "board": command(["ubus", "call", "system", "board"]),
        "memory": memory_info()
    }


def build_report():
    skipped = []
    kind = detect_platform()
    network = network_info(skipped)
    bluetooth = bluetooth_info(skipped)
    sensors = sensor_info(skipped)
    serial = usb_serial_info()

    capabilities = {
        "usb_serial": bool(serial),
        "network_interfaces": bool(network),
        "bluetooth_controller": bool(bluetooth),
        "sensor_interfaces": bool(sensors),
        "android_properties": kind == "android-termux",
        "openwrt_environment": kind == "router-openwrt"
    }

    return {
        "schema": "chrono.hardware-assurance.v1",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "platform": kind,
        "host": {
            "hostname": platform.node(),
            "system": platform.system(),
            "release": platform.release(),
            "python": platform.python_version()
        },
        "cpu": cpu_info(),
        "memory": memory_info(),
        "storage": storage_info(),
        "network": network,
        "usb_serial_devices": serial,
        "bluetooth_controllers": bluetooth,
        "sensor_interfaces": sensors,
        "android": android_info(),
        "router": router_info(),
        "capabilities": capabilities,
        "skipped_capabilities": skipped,
        "assessment": {
            "result": "INVENTORIED",
            "meaning": "Discovery only; functional certification is separate."
        }
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output")
    parser.add_argument("--pretty", action="store_true")
    args = parser.parse_args()

    report = build_report()
    output = json.dumps(report, indent=2 if args.pretty else None,
                        sort_keys=True)

    if args.output:
        destination = Path(args.output)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(output + "\n", encoding="utf-8")
        print("CHRONO_REPORT=" + str(destination))
    else:
        print(output)

    print("CHRONO_PLATFORM=" + report["platform"], file=sys.stderr)
    print("CHRONO_HARDWARE_INVENTORY=PASS", file=sys.stderr)


if __name__ == "__main__":
    main()
