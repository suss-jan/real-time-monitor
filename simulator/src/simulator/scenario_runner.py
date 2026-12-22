from itertools import islice
from threading import Event
from time import perf_counter

from .id_allocator import TargetIdAllocator
from .metrics import Progress
from .scenario_reader import read_target_states
from .sqlite_writer import append_rows, get_next_target_id


def run_scenario(
    conn,
    csv_file,
    *,
    interval_ms,
    repeat,
    generate_new_ids,
    batch_size=None,
    stop=None,
    progress=None,
):
    # Prepare a single replay stream
    rows = read_target_states(csv_file)
    allocator = TargetIdAllocator(get_next_target_id(conn)) if generate_new_ids else None
    size = batch_size or (1 if interval_ms else len(rows))
    stop = stop or Event()
    total = len(rows) * repeat
    stream = (row for _ in range(repeat) for row in (allocator.remap(rows) if allocator else rows))

    # Commit batches until completion or cancellation
    seen = set()
    count = 0
    start = perf_counter()
    while count < total and not stop.is_set():
        if count and interval_ms and stop.wait(interval_ms / 1000):
            break
        batch = list(islice(stream, min(size, total - count)))
        if stop.is_set():
            break
        append_rows(conn, batch)
        committed = perf_counter()
        count += len(batch)

        # Report only committed orders
        if progress:
            seen.update((row.id_server, row.id_target) for row in batch)
            progress(Progress(count, len(seen), total, committed - start, committed))
    return count
