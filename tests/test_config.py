import os
import tempfile
import unittest
from deskpanel import config


class ConfigTests(unittest.TestCase):
    def test_default_config_is_valid(self):
        _, errs = config.clean_config(config.default_config())
        self.assertFalse(errs, errs)

    def test_rejects_bad_urls(self):
        for u in ("javascript:alert(1)", "file:///etc/passwd", "ftp://x"):
            cfg, errs = config.clean_config({"shortcuts": [{"label": "x", "type": "url", "url": u}]})
            self.assertTrue(errs, u)

    def test_rejects_option_injection(self):
        _, errs = config.clean_config({"shortcuts": [{"label": "x", "type": "cmd", "cmd": "--help"}]})
        self.assertTrue(errs)
        _, errs = config.clean_config({"shortcuts": [{"label": "x", "type": "app", "app": "-a"}]})
        self.assertTrue(errs)

    def test_accepts_good_url(self):
        cfg, errs = config.clean_config({"shortcuts": [{"label": "GH", "type": "url", "url": "https://github.com"}]})
        self.assertFalse(errs)
        self.assertEqual(cfg["shortcuts"][0]["url"], "https://github.com")

    def test_starter_has_requested_sites(self):
        labels = {s["label"] for s in config.STARTER_SHORTCUTS}
        for n in ("GitHub", "LeetCode", "LinkedIn", "X", "Substack", "Claude", "ChatGPT", "Notes"):
            self.assertIn(n, labels)

    def test_store_roundtrip_and_add(self):
        with tempfile.TemporaryDirectory() as d:
            st = config.ConfigStore(os.path.join(d, "c.json"))
            st.load(log=lambda *_: None)
            st.add_shortcut({"label": "AlgorithmXLR8", "type": "url", "url": "https://example.com", "icon": "AX", "group": "Dev"})
            st2 = config.ConfigStore(os.path.join(d, "c.json"))
            st2.load(log=lambda *_: None)
            self.assertIn("AlgorithmXLR8", [s["label"] for s in st2.config["shortcuts"]])

    def test_corrupt_config_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "c.json")
            with open(p, "w") as f:
                f.write("{not json")
            config.ConfigStore(p).load(log=lambda *_: None)
            with open(p) as f:
                self.assertEqual(f.read(), "{not json")

    def test_key_persists(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "k")
            a = config.load_key(p)
            self.assertEqual(a, config.load_key(p))
            if os.name != "nt":  # Windows has no Unix permission bits
                self.assertEqual(oct(os.stat(p).st_mode & 0o777), "0o600")


if __name__ == "__main__":
    unittest.main()
