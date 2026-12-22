from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TargetStateRow:
    date: str
    time: int
    id_server: int
    id_target: int
    state: str
