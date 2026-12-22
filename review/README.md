# Evidence-gated AI PR review — pilot

Scope: the public educational Python simulator, not employer-owned code,
production data, or the rest of the repository. Default mode is no network
model request and no posting. All model candidates are **UNVERIFIED**. This
pilot deliberately does not enable auto-fix, auto-publish, auto-approval or
any merge action.

## Local usage (no credentials)
Run from the root of a checkout of a trusted branch containing this pilot.
Use exact commit hashes. For a real PR, use its merge base and head:
```sh
BASE=$(git merge-base <target-ref> <head-ref>)
HEAD=$(git rev-parse <head-ref>)
python review/run_review.py --base "$BASE" --head "$HEAD" --out review/.local/packet
python -m unittest review.test_review -v
```
Inspect the manifest. It explicitly records the scope, excluded files and
omitted context. The context packet carries simulator code and fixture rows
including replay counts/requirements, not DB files, arbitrary dotfiles, or
environment values.

## Live model call (only after verifying scope and key)
Set HKU_API_KEY through an approved, secure host mechanism. Do not paste a key
in a command argument, commit, config file, or chat. On a trusted machine:
```sh
uv run --no-project --with 'pr-agent==0.51.0' python review/run_review.py \
  --base "$BASE" --head "$HEAD" --out review/.local/live --live
```
The adapter pins HKU's DeepSeek V4.1 Flash student route and api-key header and
disables fallback models, retries, telemetry and publishing to remote sinks.
It limits review to one chunk, 16k model window, 4096 output-token cap, and at
most five reported candidates. Very large diffs are refused. Incomplete
coverage is explicitly INCONCLUSIVE, not a pass. Credits are estimated from
reported token usage at the HKU rates observed on Dec 22, 2026, not guaranteed
actual billing. Output remains local: review.json/md and candidates.json.

## GitHub Actions
- quality.yml runs the existing Python pytest/Ruff and reviewer unit tests.
- review-preview.yml automatically prepares a packet at PR review readiness
  and updates; no HKU key or credits, uploads only the manifest.
- review-live.yml is a **manual** pilot, with no live request unless the owner
  explicitly dispatches it with live=true and the protected environment's
  variable HKU_REVIEW_ENABLED=true. Its workflow must exist on the default
  branch for manual dispatch. Never merge to main simply to activate it.
  Only owner-initiated, same-repository PRs; trusted workflow branch checkout;
  proposed code is fetched only as Git objects, not executed. Read-only GitHub
  token. No posting. The key is not configured here. Before enabling live
  hosted runs, confirm HKU permits protected GitHub Actions secrets; otherwise
  continue with local-only API use. Avoid public fork triggers and
  pull_request_target. Review each unique SHA once before enabling any
  automatic credit spending.

## Verification step is deliberately separate
1. Read candidates.json at the exact head SHA. Verify each claim against
   required behavior and actual code, with its proposed minimal regression.
2. Invoke Codex in a disposable, credential-free workspace with the precise
   base/head SHAs and candidate IDs; do not pass the HKU key or GitHub token to
   generated tests. Ask for the smallest test only, not implementation changes.
3. Run the same test against base and head. Capture command, exit codes, test
   name, actual assertion and output. An actual regression passes on base and
   fails on head for the claimed reason. Setup errors do not count.
4. Only confirmed material regressions get a proposed request for changes;
   unverified and existing unrelated defects are recorded separately. Human
   approval is required to publish a PR review. Automated Codex invocation and
   evidence posting will be enabled only after a safe verifier sandbox and a
   real Responses provider smoke test pass.

See rubric.md. PR-Agent adds a reusable context/LLM/output harness; its
findings are still model hypotheses. The deterministic verifier provides real
evidence. No changes to simulator/application logic.

## Pilot validation
- Real PR-Agent 0.51.0 installed and invoked against a local mock gateway.
- Asserted POST path, exact model id, fake api-key header, context artifact
  inclusion, one model request, JSON candidate/coverage/usage and Markdown.
- Run the offline integration smoke with `uv run --no-project --with 'pr-agent==0.51.0' python -m review.smoke_pr_agent`. It also executes a predefined synthetic regression against base and head (no generated test execution).
- Standard-library tests exercise scoped context, no fallback, coverage
  failure, and refusal to mark unverified output as merge approval.
- Real authenticated HKU Chat Completions verified separately on Dec 22; live
  PR-Agent credentials/hosted workflow and Codex Responses verifier have NOT
  been verified together. Do not call this production-ready.
