# Independent synthetic source

## Continuous simulator (default)
Requires uv and Python 3.11+. From the repository root:

```sh
uv sync
uv run python data-generator/generator.py
```

Edit only `data-generator/config.yaml`. Relative paths resolve against that file; default `../demo.db` is the repository-root database used by the API. Stop the backend and generator before restarting a run. The simulator deletes and recreates a recognized disposable synthetic DB at the same path by default; it refuses foreign DBs, links, existing journal sidecars and concurrent simulator writers. It does not remove sidecars or overwrite arbitrary existing files. A stale .simulator.lock after abnormal termination must be inspected and removed manually only after confirming the old process has stopped. Reset is not hot replacement of an open database. Set reset_existing: false to refuse replacement. A fresh session ID is generated for each run. No resume of a partially generated run.

Parameters control initial Targets, independent arrivals per second, planned points, positive quantity split, child rate budget, children per point, early/late/missing children and visibility delay. The heap's eligibility time is internal, not a source release event. Source time advances with real UTC batch times. A transaction commits facts and the source clock together. available_at is the writer's batch timestamp immediately before commit, an approximation of commit visibility, not a measured network latency. WorkOrders are gross generation observations, never fills. Optional fictional reference/quote feeds are disabled by default. The requested rate is a cap: insufficient due work, deliberate omissions, or writer limitations can reduce achieved rate. Backlogs are reported, not silently hidden. The simulation aborts on transaction errors or pacing more than one second behind; the next run resets. duration_seconds: 0 runs until interrupted. At a finite stop pending generation/visibility work remains reported, not fabricated or drained beyond the duration.

## Deterministic regression scenario
```sh
uv run python data-generator/scenario.py --db scenario.db --mode stream --speed 60
uv run python -m unittest discover -s data-generator -v
```
The historical finite-session replay is retained for functional integration tests; it still requires a new DB path and has no reset behavior. The same independent schema is shared by both modes. No real source, proprietary schema, internal data, or production rate claims. The continuous simulator is used by the benchmark harness. One root uv project manages Python dependencies; run commands from repository root.
