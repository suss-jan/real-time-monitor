# Repository instructions

This is a public, independent educational project. Never add actual company data, internal screenshots, proprietary code or documentation, credentials, internal URLs, personal information or confidential workload figures. Generate fictional sample identifiers, instruments and clients. Keep secrets in local configuration excluded from Git. If publication rights are uncertain, do not publish the material.

## Workflow
- Read the versioned design in docs/ before implementation.
- Work on a topic branch; do not commit feature changes directly to main.
- Use small, coherent Conventional Commits. Avoid force pushes. Open pull requests and leave merging to review.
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
