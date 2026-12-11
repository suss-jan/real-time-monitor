"""Configuration regression checks: presets preserve the old bootstrap plans."""
import tempfile
import unittest
from pathlib import Path
from harness.config import parse_args

HERE = Path(__file__).resolve().parent

class ConfigTests(unittest.TestCase):
    def test_full_preset(self):
        args = parse_args(["--config", str(HERE / "benchmark.toml")])
        self.assertEqual((args.sessions, args.repetitions, args.seconds), ([30], 3, 60))
        self.assertEqual(len(args.profiles) * len(args.sessions) * args.repetitions * 3, 36)
        self.assertTrue(args.raw_samples)

    def test_smoke_preset_and_cli_override(self):
        args = parse_args(["--config", str(HERE / "smoke.toml"), "--poll-ms", "50", "--no-raw-samples"])
        self.assertEqual((args.profiles, args.repetitions, args.warmup, args.seconds), (["peak"], 1, 3, 6))
        self.assertEqual(args.poll_ms, 50)
        self.assertFalse(args.raw_samples)

    def test_unknown_setting(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.toml"
            path.write_text("[workload]\nunknown = 1\n")
            with self.assertRaises(SystemExit):
                parse_args(["--config", str(path)])
