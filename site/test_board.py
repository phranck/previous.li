"""Regression checks for the offline board artwork."""

import unittest
from pathlib import Path
from unittest.mock import patch

import board


class BoardTests(unittest.TestCase):
    def setUp(self):
        board.drawing.cache_clear()

    @patch("socket.socket.connect", side_effect=AssertionError("Unexpected network access"))
    def test_offline_drawings(self, _connect):
        for name in ("pi4", "cm4", "pi5", "cm5"):
            with self.subTest(name=name):
                self.assertIn("<svg ", board.drawing(name))
        self.assertEqual(board.drawing(), Path(__file__).with_name("board.svg").read_text())

    def test_modified_drawing_is_rejected(self):
        with (
            patch.object(Path, "read_bytes", return_value=b"<svg/>"),
            self.assertRaisesRegex(ValueError, "SHA-256"),
        ):
            board.drawing("pi5")


if __name__ == "__main__":
    unittest.main()
