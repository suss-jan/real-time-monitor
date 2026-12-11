"""Failure event contract shared semantically with the .NET host."""
import time

# Classify only confirmed publication disconnects during marked teardown as expected.
def failure_event(operation,revision,exception,teardown=False,disconnected=False):
    return dict(epoch_ms=time.time_ns()/1e6,monotonic_ms=time.monotonic_ns()/1e6,
                operation=operation,revision=revision,transport="ws",
                exception_type=type(exception).__name__,teardown=teardown,
                expected=bool(teardown and operation=="publication" and disconnected))
