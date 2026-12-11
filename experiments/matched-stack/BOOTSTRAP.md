# Single-file local setup

Use only in an approved environment. This script embeds the complete synthetic benchmark slice, not the reference application. It needs no Git checkout or network access to materialize source files. It does not circumvent network or software-installation controls. Package installation and .NET restore require permitted dependencies or caches.

For the 30-minute market-open replay, use `python bootstrap.py --root matched-market-open --run market-open --install` (new root on first setup; three sequential 30-minute trials). `--run market-open-smoke` is a short integration check.

Save bootstrap.py as a local Python file. Use Python 3.11 or newer, uv, .NET 10 SDK and Node 22.12+.

```bash
# Create sources only (no execution or dependency installation):
python bootstrap.py

# Create + approved package installation + build + parity + smoke + HTML:
python bootstrap.py --run smoke --install

# After a successful smoke, reuse identical extracted sources and run 36 trials:
python bootstrap.py --reuse --run full
```

For the AG Grid revision, use a new folder if you previously extracted the HTML-table bundle: `python bootstrap.py --root matched-stack-aggrid --run smoke --install`, then `python bootstrap.py --root matched-stack-aggrid --reuse --run full`. Use --root <new-folder> for a new output folder. If sources were already created, use --reuse only when their SHA-256 hashes still match. No arbitrary overwrite. Omit --install when dependencies are already provisioned in the project-local .venv and frontend node_modules. Build/restore still requires an approved package source or cache. The bundle embeds pyproject.toml and the npm lock. --install uses uv sync (with --locked if uv.lock already exists) and npm ci. The first approved uv resolution creates uv.lock; retain it for repeatability. No pre-generated Python lock is included in this revision. Platform-specific wheels and approved registries remain prerequisites; newer Python releases require compatible resolved dependencies. CI currently exercises Python 3.12. Reports include the embedded source commit and the bundle manifest records per-file SHA-256. Full mode runs 36 trials (30 sessions, four rates, three stacks, three seeds), retains raw observations and includes parity results. No publication is automatic. Windows support is designed but must be verified locally. Linux CI executes the extracted bundle itself via this single script; it does not validate Windows.

Conventional C# baseline: ab16ce1f71b14d46143409ae60ba1cea0523844f. Bundle source revision: 3ea0eff343e96620134e958be5cdfa139683d779. New C# cache uses compact value records. The shared benchmark UI now uses AG Grid Community 32.3.3 with stable row IDs, all target rows, viewport virtualization, 25 ms async transactions and actual visible-cell verification. This matches the reference blotter's update mechanism, not the full application's columns and interactions. Do not compare T4 directly against the prior HTML-table version.

Measurement revision 3 runs focused failure/clock tests (including early startup abort, missing clock endpoints and browser report rendering), .NET failure classification, exact-batch parity, and then a single 3-stack smoke. The smoke uses 30 sessions, one Chromium browser, 3 s warm-up, 6 s measurement and peak synthetic load. Clock-quality diagnostics are separate from correctness. Unknown failures are not waived. Do not pool with prior HTML-table results. Both .NET modes disable unused configuration reload. Use a fresh root when migrating from the previous pip-based bundle.

### Approved external Chromium (optional)

Set `MATCHED_CHROMIUM_EXECUTABLE` to the absolute path to an approved, installed Chromium executable before running the benchmark. All three browser entry points use the same override; the bootstrap skips Playwright's Chromium download when the executable exists. If unset, Playwright uses its bundled browser as before. The trial report records browser version and custom/bundled source, not the executable path. Browser compatibility and organizational approval must be verified locally; keep the same browser across candidates. Do not commit machine-specific paths.

## Direct execution after setup

From the extracted root, use the uv-managed .venv. Run `uv run --locked python experiments/matched-stack/run.py --config experiments/matched-stack/smoke.toml` or use `benchmark.toml`. CLI overrides are supported, for example `--poll-ms 50`. The runner reads the embedded source revision from the manifest when no explicit revision is supplied. Editing an embedded preset invalidates bootstrap's strict reuse check: copy it to a separate local TOML before customising if you want to reuse bootstrap later. See CODE_MAP.md for the modular runner.
