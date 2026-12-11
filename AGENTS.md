# Benchmark-only branch instructions

Use only synthetic data. Never include private workplace data, credentials, proprietary code or internal URLs.
Preserve the matched workload, correctness gates, timing boundaries, and report schema unless an explicitly documented measurement revision is required.
Keep functions readable; document purpose, invariants, time units and concurrency. Prefer small modules and straightforward functions rather than speculative abstraction.
Changes to the source bundle must regenerate bootstrap.py and pass the matched-stack CI smoke and source-hash verification.
Never merge this test-only tree into the original application branches; preserve those branches and their history.
