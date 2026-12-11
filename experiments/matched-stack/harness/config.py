"""Optional TOML presets with explicit CLI overrides; retain the original CLI defaults."""
import argparse
import time
import tomllib
from pathlib import Path
from .constants import ROOT, RATES, PROFILES, MARKET_OPEN, MARKET_RATES, MARKET_BURST_COUNT, MARKET_BURST_MS, STEP

# Map human-readable configuration keys to argparse destinations.
SECTIONS = {
    "workload": {"profiles": "profiles", "seed": "seed", "repetitions": "repetitions", "exception_rate": "exception_rate", "opening_burst_orders": "opening_burst_orders", "opening_burst_ms": "opening_burst_ms", "rate_profile": "rate_profile"},
    "execution": {"warmup_seconds": "warmup", "measurement_seconds": "seconds", "recovery_seconds": "recovery", "poll_interval_ms": "poll_ms"},
    "clients": {"sessions": "sessions", "browsers": "browsers"},
    "output": {"raw_samples": "raw_samples", "live_monitor": "monitor"},
}

def load_config(path: Path) -> dict:
    """Load only supported sections and options; reject typos rather than silently ignoring them."""
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    defaults = {}
    for section, options in data.items():
        if section not in SECTIONS or not isinstance(options, dict):
            raise ValueError(f"Unknown config section: {section}")
        for key, value in options.items():
            if key not in SECTIONS[section]:
                raise ValueError(f"Unknown config option: {section}.{key}")
            defaults[SECTIONS[section][key]] = value
    return defaults

def parse_args(argv=None):
    """Read the preset first, then apply CLI overrides and validate the complete test plan."""
    preliminary = argparse.ArgumentParser(add_help=False)
    preliminary.add_argument("--config", type=Path)
    known, _ = preliminary.parse_known_args(argv)
    parser = argparse.ArgumentParser(description="Matched three-stack live benchmark", parents=[preliminary])
    parser.add_argument("--profiles", nargs="+", choices=list(PROFILES), default=list(RATES))
    parser.add_argument("--sessions", nargs="+", type=int, default=[20, 30])
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--warmup", type=int, default=20)
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--recovery", type=int, default=60)
    parser.add_argument("--poll-ms", type=int, choices=[50, 100], default=100)
    parser.add_argument("--browsers", type=int, default=1)
    parser.add_argument("--exception-rate", type=float, default=.1)
    parser.add_argument("--opening-burst-orders", type=int, default=MARKET_BURST_COUNT)
    parser.add_argument("--opening-burst-ms", type=int, default=MARKET_BURST_MS)
    parser.add_argument("--rate-profile", type=int, nargs="+", default=list(MARKET_RATES),
                        help="market-open background rates at equally spaced time knots")
    parser.add_argument("--monitor", action=argparse.BooleanOptionalAction, default=False,
                        help="sample live progress/RSS once per second")
    parser.add_argument("--raw-samples", action=argparse.BooleanOptionalAction, default=False,
                        help="retain gzip JSON latency samples")
    parser.add_argument("--parity-report", help="optional existing parity-report.json")
    parser.add_argument("--output", default=str(ROOT / "benchmark-results" / ("matched-" + time.strftime("%Y%m%d-%H%M%S"))))
    if known.config:
        try:
            parser.set_defaults(**load_config(known.config))
        except (OSError, ValueError) as error:
            parser.error(str(error))
    args = parser.parse_args(argv)
    integer_fields = (args.repetitions, args.seed, args.warmup, args.seconds, args.recovery, args.poll_ms, args.browsers)
    if (any(type(value) is not int for value in integer_fields)
            or not isinstance(args.sessions, list) or not args.sessions
            or any(type(value) is not int or value < 1 for value in args.sessions)
            or not isinstance(args.profiles, list) or not args.profiles
            or any(not isinstance(value, str) or value not in PROFILES for value in args.profiles)
            or type(args.exception_rate) not in (int, float)
            or type(args.monitor) is not bool or type(args.raw_samples) is not bool
            or min(args.repetitions, args.seconds, args.browsers) <= 0
            or args.warmup < 0 or args.recovery < 0 or args.poll_ms not in (50, 100)
            or args.browsers > min(args.sessions) or not 0 <= args.exception_rate <= 1):
        parser.error("invalid test parameters")
    if any(RATES[profile] * args.seconds % 60 for profile in args.profiles if profile in RATES):
        parser.error("duration must yield an integer offered child count")
    if MARKET_OPEN in args.profiles:
        if (type(args.opening_burst_orders) is not int or args.opening_burst_orders < 1
                or type(args.opening_burst_ms) is not int or not STEP <= args.opening_burst_ms <= args.seconds * 1000
                or args.opening_burst_ms % STEP
                or not isinstance(args.rate_profile, list) or len(args.rate_profile) < 2
                or any(type(x) is not int or x < 0 for x in args.rate_profile)
                or args.warmup < 2):
            parser.error("invalid market-open burst or rate profile; at least two seconds of warmup required")
    return args
