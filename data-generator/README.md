# Independent source generator v2

This is a new synthetic schema and writer, not a modification of any existing source. It uses fictional instrument IDs, clients and accounts; all prices and times are invented. Python standard library only. The backend may open the database read-only while the generator is the sole writer.

```sh
cd data-generator
python -m unittest -v
python generator.py --db ../demo.db --orders 24
# Or continuously generate new facts into a DIFFERENT new path:
python generator.py --db ../stream.db --mode stream --speed 120
# With uv if preferred:
uv run python generator.py --db ../base.db --base-only
```

All outputs are new files; existing paths are rejected. Delete or rename a disposable demo database manually before recreating it. Do not point this tool at a real source. WAL is configured on the writer only.

## Data facts

- target: parent quantity, side, instrument and strategy.
- expected_schedule: per-point planned quantities sum to the parent quantity; generated upfront. The effective time is not a creation watermark.
- work_order: append-only gross child-generation facts. Some generation timestamps precede already-visible records. Status is illustrative New; no fill, cancellation or actual release claims.
- target_metadata and market_price: optional fictional enrichment; currency and reference price are explicit. Base-only mode leaves both tables empty.
- source_clock: atomic simulation clock and session identity; timestamp strings are fixed-width ISO 8601 UTC. Snapshot mode stops at the cutoff, while stream mode advances it.

Use generated_at for event semantics, available_at for independent simulator arrival measurements. A real source may not provide the latter. No derived alerts, shortfalls, executed quantity or dashboard aggregates are stored in the source. Schedule rules, reference semantics and lifecycle are demo assumptions.

The default workload is small and intentionally deterministic. A larger order count exercises record volume; this is not a calibrated events/second load generator. Stress profiles and session rollover remain future work.
