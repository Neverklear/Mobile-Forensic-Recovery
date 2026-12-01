"""Headless tests for the persisted desktop appearance; no display needed."""
import json
from pathlib import Path
import tempfile
import unittest

from ui_themes import THEMES, palette, preference_theme, save_theme


def luminance(hex_value):
    channels=[int(hex_value[i:i+2],16)/255 for i in (1,3,5)]
    transformed=[c/12.92 if c<=0.04045 else ((c+0.055)/1.055)**2.4
                 for c in channels]
    return (0.2126*transformed[0]+0.7152*transformed[1]+
            0.0722*transformed[2])


def contrast(a,b):
    light, dark=sorted((luminance(a),luminance(b)),reverse=True)
    return (light+0.05)/(dark+0.05)


class DesktopThemeTests(unittest.TestCase):
    def test_all_three_themes_and_base_contrast(self):
        self.assertEqual(set(THEMES),{"Clean","Matrix","Cherry Blossom"})
        for name in THEMES:
            colors=palette(name)
            with self.subTest(name=name):
                self.assertGreaterEqual(contrast(colors["fg"],colors["panel"]),4.5)
                self.assertGreaterEqual(contrast(colors["fg"],colors["bg"]),4.5)
                self.assertGreaterEqual(contrast(colors["accent_fg"],colors["accent"]),4.5)

    def test_theme_prefs_contain_no_case_details(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"preferences"/"appearance.json"
            self.assertEqual(preference_theme(path),"Clean")
            save_theme("Cherry Blossom",path)
            self.assertEqual(preference_theme(path),"Cherry Blossom")
            self.assertEqual(json.loads(path.read_text()),{"theme":"Cherry Blossom"})
            save_theme("Matrix",path)
            self.assertEqual(preference_theme(path),"Matrix")

    def test_corrupted_and_unknown_prefs_fail_to_clean(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"ui.json"
            path.write_text('{"theme":"Other"}',encoding="utf-8")
            self.assertEqual(preference_theme(path),"Clean")
            path.write_text("not json",encoding="utf-8")
            self.assertEqual(preference_theme(path),"Clean")
            with self.assertRaises(ValueError):
                save_theme("Other",path)
