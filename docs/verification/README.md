# Offline source verification

The source manifest is a copy-integrity reference, not a digital signature or proof
that an application is secure or correct. Use only a trusted manifest from the
intended approved version. Do not regenerate it from a manually copied local tree.

From the project root, using installed Python 3.11+:

```sh
python run.py verify
python run.py verify --strict
python run.py --skip-verify
```

The verify command needs neither Git, uv, a network connection nor any additional
Python package. The normal development launcher checks the manifest before setup,
start, test and benchmark operations. Use the usual uv command for those operations.
Default verification covers only files used by the requested operation. Docs, CI files and unrelated tests are not required for start/setup. Missing or unexpected relevant files block execution; different existing source contents produce warnings and allow compilation. A content mismatch does not establish a functional problem. Strict mode checks the entire inventory and rejects all differences. --skip-verify prints a warning and bypasses
only this integrity preflight; it is not a test pass and must not be used for CI.

Three existing workload/host config files may intentionally differ:
data-generator/config.yaml, backend/src/Api/appsettings.json, benchmarks/profiles.yaml.
They must exist if relevant to the operation, and changes are reported as warnings. --strict fails on these differences too. Generated dependencies, build outputs, local environment files,
databases, logs and generated dependency lockfiles not listed in the manifest are
excluded from unexpected-file checks. Tracked files are always checked, even if their
names resemble generated files. CRLF and an added UTF-8 BOM are tolerated when the
canonical LF UTF-8 contents match. Other whitespace changes are not ignored.

For maintainers: update CHANGELOG.md, commit all source changes first, then run
`python scripts/generate_manifest.py` in a Git checkout and commit only manifest.json.
The script reads the exact committed Git tree (not local modified files), records
Git blob fingerprints and the source commit, and excludes manifest.json itself to
avoid self-reference. The manifest-only commit has a different ID from the referenced
source commit by design. The current repository uses Git's SHA-1 blob identity for
accidental copy/version mismatch detection, not security authentication. The verifier
never overwrites, deletes or repairs files. Local verification must still be followed
by build and functional tests; a manifest cannot verify which binary is already running.

Before merging to a published integration baseline, regenerate the inventory after
combining any concurrent source changes. CI verifies the final inventory in strict
mode. Component development branches may have a stale integration manifest until
regenerated; explicit local bypass is available during intentional editing.
