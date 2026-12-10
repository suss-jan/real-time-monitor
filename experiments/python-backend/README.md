# Python alert vertical slice (experimental)

This independent synthetic experiment compares a conventional CPython/FastAPI backend against the existing .NET base-source implementation, not two production applications.

- Same three source fact tables, positive append rowid offsets, source clock, 100 ms poll delay, 30 s reconciliation, schedule shortfall threshold, duplicate/correction behavior, per-target quantity cache, summary/detail/dashboard shape and bounded publication.
- Native WebSocket rather than SignalR; client receipt therefore compares complete candidate stacks, not language alone. HTTP snapshot endpoints are shared. No frontend integration; no metadata/price rule, external source, auth, durable delivery, operational deployment or production guarantees. Python send failure closes a client instead of the .NET retry policy.
- The benchmark runs a deterministic synthetic replay on the same host, one backend at a time, with identical fact batches. Inspect observed counts and correctness before comparing timings. Short pilot runs are not a capacity certification.

Run tests from this directory: `python -m unittest -v`. Install requirements in an approved virtual environment. Run `PY_MONITOR_DB=/absolute/path/demo.db python -m uvicorn app:app --host 127.0.0.1 --port 5080` from this directory. The database must already exist and contain the fictional schema. Do not point this at real or proprietary data.

Run the comparison from repository root with a .NET 10 SDK and installed experiment requirements: `python experiments/python-backend/compare.py`. Reports are written to ignored benchmark-results/compare/ and uploaded by experiment CI.
