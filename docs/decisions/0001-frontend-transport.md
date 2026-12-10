# ADR 0001: Contract-first mock and live transports

Status: accepted for the educational prototype.

## Context
The visual direction is agreed, but source data availability, order lifecycle semantics and reference price rules are provisional. Building the business UI directly against the first database schema would couple it to an incomplete backend.

## Decision
Use React and TypeScript with AG Grid Community, feature-based modules and a transport-independent external store. The initial deterministic mock transport owns demo calculations. The browser applies revisioned snapshots and changes; a later HTTP + SignalR implementation will implement the same transport boundary. No global event handler may execute or cancel a trade. Use native dialog for accessible centred investigation. Technical metrics are exported separately.

## Trade-offs
The mock implementation includes all detail records and uses simple full-array projections. The eventual service should deliver scoped detail and incremental aggregate updates; the current implementation is not a performance benchmark. Stable row references, async transactions and separate row subscriptions limit grid replacement. The mock does not model network delay or authenticate users.

## Alternatives
- Direct component fetches: rejected because reconnect and revision logic would be duplicated.
- Enterprise grid features: deferred until a demonstrated requirement.
- Distributed backend state or separate query database: unnecessary for the initial demo.
- A full external state library: deferred until complexity justifies it.

## Verification
Unit tests cover mock contracts and revision recovery; browser tests exercise navigation, filtering, modal and simulated updates. Full execution requires package installation. Dependency lock and security review are required before merge.
