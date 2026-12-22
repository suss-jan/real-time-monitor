from csv import DictReader
from datetime import date, time

from .models import TargetStateRow


def read_target_states(path):
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in DictReader(stream):
            # Preserve the source clock as milliseconds since midnight
            t = time.fromisoformat(row["time"])
            ms = ((t.hour * 60 + t.minute) * 60 + t.second) * 1000 + t.microsecond // 1000
            server, target = int(row["id_server"]), int(row["id_target"])
            if not all(0 < key <= 2147483647 for key in (server, target)):
                raise ValueError("Invalid order key")
            rows.append(
                TargetStateRow(
                    date.fromisoformat(row["date"]).isoformat(),
                    ms,
                    server,
                    target,
                    row["state"] or "",
                )
            )
    if not rows:
        raise ValueError("Empty scenario")
    return rows
