import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.vision import VisionScanner, imread_unicode
from core.config import load_config, save_config
from core.controller import InputController
from core.api_client import fetch_codes


class TestCodeTool(unittest.TestCase):
    def setUp(self):
        self.scanner = VisionScanner()
        self.controller = InputController()

    def test_templates_loaded(self):
        self.assertIn("menu_item", self.scanner.templates)
        self.assertIn("dialog_title", self.scanner.templates)
        self.assertIn("confirm_btn", self.scanner.templates)
        self.assertIn("input_icon", self.scanner.templates)

    def test_scan_menu_state(self):
        menu_path = os.path.join(self.scanner.assets_dir, "full_menu.png")
        img = imread_unicode(menu_path)
        self.assertIsNotNone(img, "Failed to load full_menu.png")
        res = self.scanner.scan_full_state(img)
        self.assertEqual(res["state"], "menu")
        self.assertTrue(res["menu_button"]["found"])
        self.assertGreater(res["menu_button"]["score"], 0.70)
        print(f"\n[PASS] Menu scan detected: {res['menu_button']['center']} (score: {res['menu_button']['score']:.2f})")

    def test_scan_dialog_state(self):
        dialog_path = os.path.join(self.scanner.assets_dir, "full_dialog.png")
        img = imread_unicode(dialog_path)
        self.assertIsNotNone(img, "Failed to load full_dialog.png")
        res = self.scanner.scan_full_state(img)
        self.assertEqual(res["state"], "dialog")
        self.assertTrue(res["input_box"]["found"])
        self.assertTrue(res["confirm_button"]["found"])
        print(f"[PASS] Dialog input detected: {res['input_box']['center']} (score: {res['input_box']['score']:.2f})")
        print(f"[PASS] Dialog confirm detected: {res['confirm_button']['center']} (score: {res['confirm_button']['score']:.2f})")

    def test_api_fetch_codes(self):
        res = fetch_codes(timeout=8)
        self.assertTrue(res["success"], f"API call failed: {res.get('error')}")
        self.assertGreater(len(res["active"]), 0)
        print(f"[PASS] API fetched successfully: {len(res['active'])} active codes available.")

    def test_history_tracking(self):
        from core.history import (
            mark_as_redeemed,
            unmark_as_redeemed,
            mark_multiple_as_redeemed,
            unmark_multiple_as_redeemed,
            is_redeemed,
            load_history,
            clear_history
        )
        test_codes = ["TEST_CODE_A", "TEST_CODE_B"]
        count = mark_multiple_as_redeemed(test_codes, status="manual")
        self.assertEqual(count, 2)
        self.assertTrue(is_redeemed("TEST_CODE_A"))
        self.assertTrue(is_redeemed("TEST_CODE_B"))

        unmark_as_redeemed("TEST_CODE_A")
        self.assertFalse(is_redeemed("TEST_CODE_A"))
        self.assertTrue(is_redeemed("TEST_CODE_B"))

        unmark_multiple_as_redeemed(["TEST_CODE_B"])
        self.assertFalse(is_redeemed("TEST_CODE_B"))
        print(f"[PASS] History tracking and manual mark/unmark function properly.")


if __name__ == "__main__":
    unittest.main()
