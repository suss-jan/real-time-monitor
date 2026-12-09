# ADR 0003: Lightweight DDD, alert lifecycle and explicit ports

Status: proposed implementation, pending review.

## Context
The earlier service combined domain decisions, alert DTO state, orchestration and read models. Missing inputs could be confused with healthy conditions and cross-target child identities were not protected. Alerts are a central business capability.

## Decision
- Use Algo Monitoring as the product name and the domain glossary as the common language.
- Keep MonitoredTarget as an entity for observed facts; the session index validates identity across entities before applying a batch.
- Place detection rules and AlertLifecycle in a first-class Domain/Alerts module. Separate rule outcome from alert state; preserve stable identity and explicit clear reasons.
- AlgoMonitoringService coordinates; ReadModelProjector maps results into UI DTOs. Keep existing endpoints and add only the optional clearReason field.
- Split ingestion and query ports, with a single shared implementation. SQLite and SignalR implement outbound ports inside one Infrastructure project. API hosts inbound adapters and wiring.
- Write behaviour tests before changes when possible. Use simple concrete classes and explicit rule calls; add abstractions only when necessary.

## Consequences
Additional ownership indexes and an alert read-model cache cost memory but make invalid observations explicit and avoid remapping unchanged alerts. Snapshot array copies and time-boundary scans remain measurement-driven optimization candidates. Persistent invalid source batches currently block ingestion and mark data stale; no silent skip. Alert lifecycle is current/latest state, not history. The provisional terminal and price-eligibility policies must be validated before production use.

## Alternatives deferred
Separate Alert microservice, distributed CQRS, event sourcing, repositories without persistence, generic rule framework, interface for every class, multiple Infrastructure assemblies. None is required to make the current change safely.
