# ADR 0006 — Read newly appended synthetic observations

The earlier smoke run read 69,483 source facts for 320 committed child observations. Counts include parents/schedules as well as repeated records. The former 180-second event-time overlap was far longer than the test window, and a nonempty parent query triggered a full schedule and metadata query on each poll.

Use independent positive SQLite rowid offsets for the five existing fact tables, with indexed rowid range reads and one consistent read transaction. Do not change the synthetic schema, business rules or wire contract. A late fact has a new append position even when its generated/observed timestamp is old or equal to another fact. Existing cursor timestamps remain diagnostics only. The application accepts cursor advancement only after successful state application. Idle polls still carry the source clock for time-dependent rules.

Initial/session reads and scheduled full reconciliation remain. Reconciliation recovers in-place amendments but is not immediate CDC; deleting source facts is not supported. The synthetic writer is append-only; positive stable rowids and no VACUUM, reuse, DELETE or hot file replacement are required during a run. This is an adapter-specific mechanism, not a proposed production database cursor. A production source requires verified sequence/ingestion watermark or another reliable change feed, and separate amendment semantics.

Track total, incremental and full-read fact counts separately. Benchmark before and after using the same smoke profile and retain correctness checks. No capacity claims based on the initial smoke run.
