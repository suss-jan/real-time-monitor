from pathlib import Path

import yaml

CONFIG = Path(__file__).resolve().parents[2] / "scenarios" / "simulator.yaml"


def load_config(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def resolve_scenario(config, case_name=None, overrides=None):
    # Merge temporary overrides without modifying YAML
    case = case_name or config["defaultCase"]
    if case not in config["cases"]:
        raise ValueError(f"Unknown scenario {case}")
    settings = config["defaults"] | config["cases"][case] | (overrides or {})
    settings.setdefault("batchSize", 1 if settings["intervalMs"] else None)
    validate_scenario(settings)
    return settings


def validate_scenario(settings):
    # Validate counts and timings before starting a writer
    for field, minimum in (("repeat", 1), ("intervalMs", 0), ("batchSize", 1)):
        value = settings.get(field)
        if field == "batchSize" and value is None:
            continue
        if type(value) is not int or value < minimum:
            raise ValueError(f"{field} must be an integer >= {minimum}")
    if type(settings["generateNewIds"]) is not bool:
        raise ValueError("generateNewIds must be boolean")
    if not isinstance(settings.get("file"), str) or not settings["file"].strip():
        raise ValueError("Select a CSV file")


def database(config_path):
    return (config_path.parent / load_config(config_path)["database"]).resolve()
