# Repository instructions

This is a public, independent educational project. Never add actual company data, internal screenshots, proprietary code or documentation, credentials, internal URLs, personal information or confidential workload figures. Generate fictional sample identifiers, instruments and clients. Keep secrets in local configuration excluded from Git. If publication rights are uncertain, do not publish the material.

## Workflow
- Read the versioned design in docs/ before implementation.
- Work on the appropriate long-lived component branch: `backend`, `frontend`, or `data-simulator`. Use pull requests into `integrated-testing`, then into `main` after full CI and review. Never commit feature changes directly to `main`.
- Use small, coherent Conventional Commits and non-squash merges (or fast-forward updates where appropriate) to preserve shared ancestry. Avoid force pushes. Synchronize component branches from integrated-testing before starting new work; resolve contract changes jointly. Do not merge unreviewed changes.
- Include scope, testing evidence, assumptions, limitations and migration notes in PRs.
- Do not overwrite existing code or change upstream data without explicit agreement.

## Engineering
- Preserve dependency direction: API -> Application/Infrastructure, Infrastructure -> Application, Application -> Domain.
- Source access is read-only; synthetic fixture writers are separate tools.
- Domain rules and derived metrics belong in the backend; UI components own presentation only.
- Frontend modules are feature-based. Keep transport and contracts separate from UI. Use stable IDs, targeted updates and explicit unavailable values.
- Prefer straightforward, testable code to speculative abstractions. Comment reasons, invariants, units, timestamp conventions and concurrency decisions rather than obvious syntax.
- Keep alert and order lifecycle semantics explicit. Do not equate generated quantity with fills.
- Run relevant formatting, lint, type checks, builds and tests. Report unrun or failing checks truthfully.
- Keep telemetry separate from the business workspace except feed freshness.

## Algo Monitoring domain and change policy
- Use the [domain glossary](docs/domain/glossary.md) in code, tests and discussions. Distinguish source facts from monitoring interpretations; do not invent missing trading semantics.
- Alerts are a first-class domain module: keep detection rules and alert lifecycle independent of transport, read models and UI. Preserve stable identity; distinguish unavailable, recovered and no-longer-applicable conditions.
- Keep one modular application and one Infrastructure project. API hosts inbound HTTP/worker adapters; Application owns inbound and outbound ports. Outbound source reads and publication are implemented by Infrastructure. Do not create an interface for every class.
- For new business behaviour, write a deterministic failing test first, implement the minimum change, then refactor. For existing behaviour, add characterization tests before moving code. Prefer domain tests; use integration tests for SQLite and contract boundaries and a few browser journeys.
- Follow KISS and YAGNI. Add an abstraction only for a demonstrated independent change axis. Keep rules explicit while there are few, and do not add persistence, generic repositories, queues, microservices or a rule-engine framework without evidence.
- Preserve wire compatibility where practical; document additive fields and migration decisions. Acknowledge unverified behaviour and run CI before proposing a merge.

- The runtime frontend must remain backend-only. Use the separate data-generator for synthetic streams; test-only fixtures may model explicit API payloads but must not duplicate business rules or appear in the application bundle.

## Performance change policy
- Follow docs/performance/PERFORMANCE.md: record measured evidence, hypothesis, baseline commit and profile, change rationale, correctness tests, comparable after result, limitations and next decision. Keep selected JSON results, not generated DBs or large logs. Do not invent measurements or publish private workloads.
- Use the single root uv project for Python development commands (uv sync; uv run python ...). Spawn Python children using sys.executable to preserve the managed environment. Neither uv nor Python is required by the production runtime.

## Source integrity publication
- Update CHANGELOG.md for meaningful changes. Generate manifest.json from the committed, combined integration tree with python scripts/generate_manifest.py, then commit only the manifest. The source revision intentionally excludes that manifest-only commit. Run python run.py verify --strict in CI and never skip it. Intentional local source editing may use --skip-verify; do not report skipped verification as success.
