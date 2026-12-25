"""Smoke tests using synthetic inputs and the packaged inference files."""

import io
import unittest
from pathlib import Path

import numpy as np
from detect import SPEC, analyze, load_bundle
from PIL import Image
from screening import grid, score12


class ScreenTests(unittest.TestCase):
    @staticmethod
    def png(size):
        with io.BytesIO() as stream:
            Image.new("RGB", (size, size), (60, 100, 120)).save(stream, format="PNG")
            return stream.getvalue()

    def test_packaged_model_and_unsigned_image(self):
        data = self.png(256)
        result = analyze(data, load_bundle())
        screen = result["synthid_screen"]
        self.assertEqual(screen["status"], "scored")
        self.assertEqual(len(screen["regions"]), 15)
        self.assertEqual(len(screen["leave_one_out"]), 15)
        self.assertTrue(0 <= screen["score"] <= 1)
        self.assertEqual(screen["above_threshold"], screen["score"] > 0.5)
        self.assertEqual(result["c2pa"]["state"], "not_found")
        self.assertFalse(result["official_online_check"])
        self.assertEqual(
            analyze(data, load_bundle(), credentials=False)["synthid_screen"], screen
        )

    def test_small_image_still_checks_credentials(self):
        result = analyze(self.png(64), load_bundle())
        self.assertEqual(result["synthid_screen"]["status"], "unavailable")
        self.assertEqual(result["c2pa"]["state"], "not_found")

    def test_independent_checks(self):
        data = self.png(128)
        self.assertNotIn("synthid_screen", analyze(data))
        self.assertNotIn("c2pa", analyze(data, load_bundle(), credentials=False))
        self.assertEqual(
            analyze(data, model_error="missing")["c2pa"]["state"], "not_found"
        )

    def test_grid_and_score(self):
        rng = np.random.default_rng(42)
        im = Image.fromarray(rng.integers(0, 256, (320, 420, 3), dtype=np.uint8))
        x = grid(im)
        self.assertEqual(x.shape, (15, 476))
        dummy = {
            "mu": np.zeros(476),
            "sd": np.ones(476),
            "support": np.zeros((1, 476)),
            "dual": np.zeros(1),
            "bias": np.array(0.0),
        }
        output = score12((SPEC, dummy), x[None])
        self.assertEqual(output.shape, (1, 31))
        np.testing.assert_allclose(output, 0.5)

    def test_unsupported_size(self):
        with self.assertRaises(ValueError):
            grid(Image.new("RGB", (100, 100)))

    def test_wrong_weights(self):
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            load_bundle(Path(__file__))


if __name__ == "__main__":
    unittest.main()
