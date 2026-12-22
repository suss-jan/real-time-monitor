import argparse
import sqlite3
from contextlib import closing

from .config import CONFIG, load_config, resolve_scenario
from .scenario_runner import run_scenario
from .sqlite_writer import initialize_database


def execute(
    config_path=CONFIG,
    case_name=None,
    *,
    database_path=None,
    overrides=None,
    stop=None,
    progress=None,
):
    # Resolve paths relative to the scenario file
    config = load_config(config_path)
    case = resolve_scenario(config, case_name, overrides)
    csv_file = (config_path.parent / case["file"]).resolve()
    if (
        not csv_file.is_relative_to(config_path.parent.resolve())
        or csv_file.suffix.lower() != ".csv"
    ):
        raise ValueError("CSV must be inside the scenario directory")
    path = database_path or (config_path.parent / config["database"]).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)

    # Keep the connection on the calling worker
    with closing(sqlite3.connect(path)) as conn:
        initialize_database(conn)
        return run_scenario(
            conn,
            csv_file,
            interval_ms=case["intervalMs"],
            repeat=case["repeat"],
            generate_new_ids=case["generateNewIds"],
            batch_size=case["batchSize"],
            stop=stop,
            progress=progress,
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("case", nargs="?")
    print(f"Committed {execute(CONFIG, parser.parse_args().case)} events")
