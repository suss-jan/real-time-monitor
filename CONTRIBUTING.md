# Contributing

See [AGENTS.md](AGENTS.md) for repository-wide engineering and public-data rules.

## Branches and commits

Maintain five long-lived branches in a single monorepo:

| Branch | Primary responsibility |
| --- | --- |
| backend | backend/ and its domain, application, adapter and unit/integration tests |
| frontend | frontend/ and UI tests |
| data-simulator | data-generator/ and deterministic simulation tests |
| integrated-testing | combined application, integration CI, shared contracts and cross-component changes |
| main | reviewed, green integrated baseline |

All branches retain the entire monorepo; these boundaries describe ownership, not separate file trees. Synchronize from integrated-testing before new work (merge, not reset or force-push). Keep component changes focused on their owned directories. Shared contract changes are coordinated in the integration branch and merged back into components before dependent changes; documentation may accompany the relevant component. Open PRs from components to integrated-testing, then from integrated-testing to main. Use regular merge commits, not squash or rebase merges, for long-lived branches to keep ancestry. Temporary branches only if concurrent work genuinely needs isolation. Do not merge main into a component to bypass integration review.

Example commit messages:

- feat(orders): add parent order grid
- fix(realtime): resnapshot after revision gap
- test(ingestion): cover late source arrivals
- docs(architecture): record source adapter decision

Prefer atomic, reviewable changes. Version design documents alongside implementation changes in docs/; no permanent documentation branch is needed. Preserve historical prototype versions and ADRs.

## Pull request checklist

- What changed and why?
- Which design or contract is affected?
- What tests ran and what was not verified?
- Are business semantics, units and failure cases documented?
- Is the contribution entirely safe for public release?
- Are there screenshots using only invented demo data, when relevant?

Do not merge a PR with known build failures unless explicitly agreed and clearly documented.

## Quality gates

Component CI runs type-check, lint, unit tests, production build and browser tests for frontend; restore, build and tests for backend; deterministic fixture tests and schema generation for data-simulator. Integrated-testing runs the full pipeline and live browser test on every push, and main PRs run the same checks. Formatting verification, dependency lockfiles and performance regression gates remain outstanding. Do not claim they are enforced.

## Business changes
Use [the glossary](docs/domain/glossary.md) and [current architecture](docs/architecture/v0.4.md). Demonstrate new domain behaviour with a failing test before the fix where practical; verify existing behaviour with characterization tests. Refactor in small commits and review each changed invariant. Add tests at the lowest appropriate layer, and only then use integration/browser tests for the boundaries. Preserve the simplest working design; avoid speculative patterns. Report expected red-test commits and final green status separately.
