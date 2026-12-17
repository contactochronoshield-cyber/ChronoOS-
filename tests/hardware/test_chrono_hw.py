import importlib.util
import json
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE = Path(__file__).resolve().parents[2] / "tools/chrono-hw/chrono_hw.py"
spec = importlib.util.spec_from_file_location("chrono_hw", MODULE)
hw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hw)


class HardwareAssuranceTests(unittest.TestCase):
    def test_platform_is_string(self):
        self.assertIsInstance(hw.detect_platform(), str)
        self.assertTrue(hw.detect_platform())

    def test_report_schema(self):
        report = hw.build_report()
        self.assertEqual(report["schema"], "chrono.hardware-assurance.v1")
        self.assertIn("cpu", report)
        self.assertIn("memory", report)
        self.assertIn("network", report)
        self.assertIn("capabilities", report)
        self.assertIn("skipped_capabilities", report)
        self.assertEqual(report["assessment"]["result"], "INVENTORIED")

    def test_report_is_json_serializable(self):
        json.dumps(hw.build_report())

    def test_serial_inventory_is_list(self):
        self.assertIsInstance(hw.usb_serial_info(), list)

    def test_network_inventory_is_list(self):
        self.assertIsInstance(hw.network_info(), list)

    def test_permission_denied_is_not_fatal(self):
        skipped = []
        with patch.object(
            hw.Path, "iterdir",
            side_effect=PermissionError("restricted by Android")
        ):
            result = hw.network_info(skipped)
        self.assertEqual(result, [])
        self.assertTrue(skipped)
        self.assertEqual(
            skipped[0]["reason"], "permission_denied_or_unavailable"
        )

    def test_full_report_survives_restricted_sysfs(self):
        with patch.object(
            hw.Path, "iterdir",
            side_effect=PermissionError("restricted")
        ):
            report = hw.build_report()
        self.assertEqual(report["schema"], "chrono.hardware-assurance.v1")
        json.dumps(report)
        self.assertTrue(report["skipped_capabilities"])


if __name__ == "__main__":
    unittest.main()
