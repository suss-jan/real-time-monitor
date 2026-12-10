# Single-file local setup

Use only in an approved environment. This script embeds the complete synthetic benchmark slice, not the reference application. It needs no Git checkout or network access to materialize source files. It does not circumvent network or software-installation controls. Package installation and .NET restore require permitted dependencies or caches.

Save bootstrap.py as a local Python file. Use Python 3.11–3.12, .NET 10 SDK and Node 22.12+.

```bash
# Create sources only (no execution or dependency installation):
python bootstrap.py

# Create + approved package installation + build + parity + smoke + HTML:
python bootstrap.py --run smoke --install

# After a successful smoke, reuse identical extracted sources and run 36 trials:
python bootstrap.py --reuse --run full
```

For the AG Grid revision, use a new folder if you previously extracted the HTML-table bundle: `python bootstrap.py --root matched-stack-aggrid --run smoke --install`, then `python bootstrap.py --root matched-stack-aggrid --reuse --run full`. Use --root <new-folder> for a new output folder. If sources were already created, use --reuse only when their SHA-256 hashes still match. No arbitrary overwrite. Omit --install when dependencies are already provisioned in the local virtualenv or active Python environment and frontend node_modules. Build/restore still requires an approved package source or cache. The package manifest uses exact direct dependency versions of the benchmark UI; transitive packages may differ unless a lockfile is supplied. Reports include the embedded source commit and the bundle manifest records per-file SHA-256. Full mode runs 36 trials (30 sessions, four rates, three stacks, three seeds), retains raw observations and includes parity results. No publication is automatic. Windows support is designed but must be verified locally. Linux CI runs the benchmark and validates extraction; it does not validate Windows.

Conventional C# baseline: ab16ce1f71b14d46143409ae60ba1cea0523844f. Bundle source revision: c25395bb9c795a53e001c4ff4985d91c5965ddfd. New C# cache uses compact value records. The shared benchmark UI now uses AG Grid Community 32.3.3 with stable row IDs, all target rows, viewport virtualization, 25 ms async transactions and actual visible-cell verification. This matches the reference blotter's update mechanism, not the full application's columns and interactions. Do not compare T4 directly against the prior HTML-table version.
