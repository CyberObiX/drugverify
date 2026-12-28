"""Tests for DrugVerify."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from verifier import (  # noqa: E402
    check_recall,
    gtin_check_digit,
    lookup_registry,
    score_packaging,
    validate_gtin,
    validate_nafdac,
    verify,
)

HERE = Path(__file__).parent.parent


class TestNafdacFormat(unittest.TestCase):
    def test_valid_nafdac_format(self):
        valid, _detail = validate_nafdac("A4-1234")
        self.assertTrue(valid)

    def test_valid_nafdac_lowercase_is_accepted(self):
        valid, _detail = validate_nafdac("b7-0456")
        self.assertTrue(valid)

    def test_invalid_nafdac_wrong_shape(self):
        for bad in ("1234", "A-1234", "A4-123", "A4-12345", "AB-1234",
                    "A4/1234", "A4 1234", ""):
            with self.subTest(bad=bad):
                valid, _detail = validate_nafdac(bad)
                self.assertFalse(valid, bad)


class TestGtinCheckDigit(unittest.TestCase):
    def test_valid_gtin_13(self):
        valid, _detail = validate_gtin("8901234567890")
        self.assertTrue(valid)

    def test_valid_gtin_8(self):
        valid, _detail = validate_gtin("96385074")
        self.assertTrue(valid)

    def test_invalid_gtin_bad_check_digit(self):
        valid, detail = validate_gtin("8901234567891")
        self.assertFalse(valid)
        self.assertIn("expected 0", detail)

    def test_invalid_gtin_wrong_length(self):
        valid, _detail = validate_gtin("123456789")
        self.assertFalse(valid)

    def test_invalid_gtin_non_digits(self):
        valid, _detail = validate_gtin("890123456789A")
        self.assertFalse(valid)

    def test_check_digit_computation(self):
        self.assertEqual(gtin_check_digit("890123456789"), 0)
        self.assertEqual(gtin_check_digit("9638507"), 4)


class TestDemoRegistry(unittest.TestCase):
    def test_demo_registry_hit_by_nafdac(self):
        entry = lookup_registry(nafdac="A4-1234")
        self.assertIsNotNone(entry)
        self.assertEqual(entry.brand, "ReliefPlus")
        self.assertEqual(entry.generic, "Paracetamol")

    def test_demo_registry_hit_by_gtin(self):
        entry = lookup_registry(gtin="5901234123457")
        self.assertIsNotNone(entry)
        self.assertEqual(entry.brand, "VitaCee")

    def test_demo_registry_miss(self):
        self.assertIsNone(lookup_registry(nafdac="Z9-9999"))
        self.assertIsNone(lookup_registry(gtin="1111111111111"))


class TestRecall(unittest.TestCase):
    def test_recalled_batch_flagged(self):
        recall = check_recall("DC-2026-03")
        self.assertIsNotNone(recall)
        self.assertEqual(recall.product, "Dermaclear (DEMO)")

    def test_clean_batch_not_flagged(self):
        self.assertIsNone(check_recall("RP-2026-01"))

    def test_recall_drives_very_high_verdict(self):
        report = verify(nafdac="A2-9876", batch="DC-2026-03")
        self.assertIsNotNone(report.recall)
        self.assertEqual(report.verdict, "VERY HIGH")
        self.assertGreaterEqual(report.score, 60)
        checks = {f.check for f in report.findings}
        self.assertIn("recalled_batch", checks)


class TestPackagingChecklist(unittest.TestCase):
    def test_no_flags_scores_zero(self):
        points, findings = score_packaging([])
        self.assertEqual(points, 0)
        self.assertEqual(findings, [])

    def test_packaging_scoring_adds_points(self):
        points, findings = score_packaging(["broken_seal", "expired"])
        self.assertEqual(points, 55)
        self.assertEqual(len(findings), 2)

    def test_packaging_flags_raise_verdict(self):
        report = verify(packaging_flags=["no_nafdac_number", "expired"])
        self.assertGreaterEqual(report.score, 55)
        self.assertIn(report.verdict, ("HIGH", "VERY HIGH"))

    def test_unknown_flag_is_ignored_with_note(self):
        points, findings = score_packaging(["not_a_real_flag"])
        self.assertEqual(points, 0)
        self.assertEqual(findings[0].check, "packaging:unknown_flag")


class TestVerifyEndToEnd(unittest.TestCase):
    def test_clean_demo_product_scores_low(self):
        report = verify(nafdac="A4-1234", barcode="8901234567890",
                        batch="RP-2026-01")
        self.assertEqual(report.verdict, "LOW")
        self.assertEqual(report.score, 0)
        self.assertIsNotNone(report.registry_entry)
        self.assertIsNone(report.recall)

    def test_bad_format_and_unknown_product_scores(self):
        report = verify(nafdac="XYZ", barcode="1234567890123")
        self.assertFalse(report.nafdac_valid)
        self.assertFalse(report.barcode_valid)
        self.assertIsNone(report.registry_entry)
        self.assertGreaterEqual(report.score, 45)

    def test_score_is_capped_at_100(self):
        report = verify(
            nafdac="XYZ", barcode="1234567890123", batch="DC-2026-03",
            packaging_flags=["spelling_errors", "no_nafdac_number",
                             "broken_seal", "suspiciously_low_price",
                             "no_expiry_date", "expired",
                             "no_manufacturer_address", "blurry_printing",
                             "unusual_colour_smell",
                             "different_from_usual_pack"])
        self.assertLessEqual(report.score, 100)


class TestCliSmoke(unittest.TestCase):
    def test_cli_example_runs(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--example"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("Suspicion score: 0/100", result.stdout)
        self.assertIn("ReliefPlus", result.stdout)

    def test_cli_example_json_runs(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"), "--example", "--json"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        data = json.loads(result.stdout)
        self.assertEqual(data["verdict"], "LOW")
        self.assertTrue(data["registry_entry"]["demo"])

    def test_cli_recall_example_runs(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "cli.py"),
             "--nafdac", "A2-9876", "--batch", "DC-2026-03"],
            capture_output=True, text=True, cwd=HERE,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("VERY HIGH", result.stdout)
        self.assertIn("recalled_batch", result.stdout)


if __name__ == "__main__":
    unittest.main()
