# Contributing

See [AGENTS.md](AGENTS.md) for repository-wide engineering and public-data rules.

## Branches and commits

Use short-lived branches from the current main: feature/<scope>, fix/<scope>, refactor/<scope>, docs/<scope>. Keep main stable. Example commit messages:

- feat(orders): add parent order grid
- fix(realtime): resnapshot after revision gap
- test(ingestion): cover late source arrivals
- docs(architecture): record source adapter decision

Prefer atomic, reviewable changes. Version design documents alongside implementation changes. The docs/design-baseline branch is for reviewing the initial design; after approval merge the docs into main so every feature branch can inherit them. Keep future versions in docs/ rather than maintaining an indefinitely divergent documentation branch.

## Pull request checklist

- What changed and why?
- Which design or contract is affected?
- What tests ran and what was not verified?
- Are business semantics, units and failure cases documented?
- Is the contribution entirely safe for public release?
- Are there screenshots using only invented demo data, when relevant?

Do not merge a PR with known build failures unless explicitly agreed and clearly documented.

## Quality gates to implement

Frontend: type-check, lint, format check, unit/component tests, production build, browser tests. Backend: restore, build, format check, unit/integration tests. Generator: deterministic fixture and schema checks. Add CI progressively with each component. These checks are planned, not yet configured.

## Business changes
Use [the glossary](docs/domain/glossary.md) and [current architecture](docs/architecture/v0.4.md). Demonstrate new domain behaviour with a failing test before the fix where practical; verify existing behaviour with characterization tests. Refactor in small commits and review each changed invariant. Add tests at the lowest appropriate layer, and only then use integration/browser tests for the boundaries. Preserve the simplest working design; avoid speculative patterns. Report expected red-test commits and final green status separately.
