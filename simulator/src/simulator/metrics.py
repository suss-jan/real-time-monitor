from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Progress:
    events: int
    orders: int
    total: int
    elapsed: float
    committed_at: float

    @property
    def rate(self):
        return self.events / self.elapsed if self.elapsed else 0
