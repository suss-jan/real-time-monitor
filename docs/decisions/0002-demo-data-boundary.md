# ADR 0002: Independent synthetic source and derived-first design

Status: proposed, pending generator and backend implementation.

Retain an independent, read-only source boundary. Separate fictional parent records, expected schedule points and append-only generated child orders. Add timestamped fictional reference/market-price records as an optional enrichment. Do not encode Late, price breaches or dashboard totals as input facts. Treat child generation as a proxy rather than a fill until an explicit execution-report contract exists.

Use source timestamps plus a bounded overlap and identity-based deduplication; reconcile periodically. Expected schedule effective time does not imply insertion order. Test identical timestamps, delayed records, snapshot recovery and session reset. No real data, firm identifiers, credentials, internal schemas or connections are required.

Future alert acknowledgement belongs in application-owned persistence, not source tables.
