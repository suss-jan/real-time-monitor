"""Read-only, offline source integrity verification; no third-party dependencies."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import re

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "manifest.json"
ALGORITHM = "git-blob-sha1"
LOCAL_CONFIG = frozenset({"data-generator/config.yaml", "backend/src/Api/appsettings.json",
                          "benchmarks/profiles.yaml"})
GENERATED_DIRS = frozenset({".git", ".venv", ".vs", ".idea", ".vscode", "__pycache__",
                            "node_modules", "bin", "obj", "dist", "coverage", "playwright-report",
                            "test-results", "TestResults", ".run-logs", "benchmark-results",
                            "BenchmarkDotNet.Artifacts", ".pytest_cache", ".ruff_cache"})
GENERATED_FILES = frozenset({"package-lock.json", "packages.lock.json", ".DS_Store", "Thumbs.db"})
GENERATED_SUFFIXES = (".db", ".db-wal", ".db-shm", ".db-journal", ".sqlite", ".sqlite3",
                      ".simulator.lock", ".pyc", ".pyo", ".log", ".user")


def blob_hash(data: bytes) -> str:
    # Git blob identity is used for exact source comparison, not authentication.
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data,
                        usedforsecurity=False).hexdigest()


def hashes(data: bytes):
    yield blob_hash(data)
    # Windows editors often introduce CRLF or a UTF-8 BOM. Do not ignore other edits.
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return
    yield blob_hash(text.replace("\r\n", "\n").encode("utf-8"))


def in_scope(name, command):
    """Required input files for the requested local operation, not the whole repository."""
    if command == "all":
        return True
    if name in {"run.py", "scripts/verify.py", "pyproject.toml", "uv.lock",
                "backend/Directory.Build.props", "backend/Directory.Build.targets"}:
        return True
    if name.startswith("backend/src/"):
        return True
    if name.startswith(("frontend/src/", "frontend/public/")) or name in {
        "frontend/index.html", "frontend/package.json", "frontend/vite.config.ts",
        "frontend/tsconfig.json", "frontend/package-lock.json"}:
        return True
    if name in {"data-generator/config.yaml", "data-generator/config.py", "data-generator/generator.py",
                "data-generator/scheduler.py", "data-generator/storage.py", "data-generator/schema.sql"}:
        return True
    if command == "test":
        return (name == "backend/ExecutionMonitoring.slnx" or name.startswith(("backend/tests/", "frontend/tests/"))
                or name in {"frontend/vitest.config.ts", "data-generator/scenario.py", "scripts/test_verify.py"}
                or name.startswith("data-generator/test_"))
    if command == "benchmark":
        return name.startswith(("benchmarks/", "frontend/benchmarks/"))
    if command == "microbenchmark":
        return name.startswith("backend/benchmarks/")
    return False


def affects_run(name, command):
    # Untracked compilable/importable source files can be included by build tools.
    if command == "all" or in_scope(name, command):
        return True
    return (name.startswith("backend/") and not name.startswith(("backend/tests/", "backend/benchmarks/"))
            and name.endswith((".cs", ".csproj", ".props", ".targets", ".json")))
    

def safe_path(name):
    p = PurePosixPath(name)
    return bool(name) and not p.is_absolute() and p.as_posix() == name and all(
        part not in ("", ".", "..") and ":" not in part and "\\" not in part for part in p.parts)


def load_manifest(root):
    path = root / MANIFEST
    if path.is_symlink():
        raise ValueError("Manifest must not be a symlink")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("format_version") != 1 or data.get("algorithm") != ALGORITHM:
        raise ValueError("Unsupported manifest format")
    if not isinstance(data.get("source_revision"), str) or not re.fullmatch(r"[0-9a-f]{40}", data["source_revision"]):
        raise ValueError("Invalid manifest source revision")
    entries = data.get("files")
    if not isinstance(entries, dict) or not entries:
        raise ValueError("Empty or invalid file inventory")
    for name, digest in entries.items():
        if not safe_path(name) or name == MANIFEST or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{40}", digest):
            raise ValueError(f"Invalid manifest entry: {name!r}")
    return data


def unexpected_files(root, expected):
    # Explicitly ignore generated/local artifacts, but never exempt expected tracked files.
    for directory, dirs, files in os.walk(root, followlinks=False):
        base = Path(directory)
        for name in list(dirs):
            path = base / name
            if name in GENERATED_DIRS:
                dirs.remove(name)
            elif path.is_symlink():
                dirs.remove(name)
                yield path.relative_to(root).as_posix()
        for name in files:
            rel = (base / name).relative_to(root).as_posix()
            if rel in expected or rel == MANIFEST:
                continue
            if name in GENERATED_FILES or name == ".env" or name.startswith(".env.") or name.endswith(GENERATED_SUFFIXES):
                continue
            yield rel


def verify(root=ROOT, *, strict=False, command='start'):
    root = Path(root).resolve()
    try:
        manifest = load_manifest(root)
    except (OSError, ValueError, TypeError) as exc:
        print(f"Source verification FAILED: cannot read {MANIFEST}: {exc}")
        return False
    inventory = manifest["files"]
    scope = "all" if strict else command
    expected = {name: digest for name, digest in inventory.items() if in_scope(name, scope)}
    matches = 0
    errors = []
    warnings = []
    for name, digest in sorted(expected.items()):
        path = root / name
        if path.is_symlink() or any(p.is_symlink() for p in path.parents if p != root and root in p.parents):
            errors.append(("UNSAFE LINK", name))
        elif not path.is_file():
            errors.append(("MISSING", name))
        else:
            try:
                matched = digest in hashes(path.read_bytes())
            except OSError:
                errors.append(("UNREADABLE", name))
                continue
            if matched:
                matches += 1
            elif not strict and name in LOCAL_CONFIG:
                warnings.append(("LOCAL CONFIG MODIFIED", name))
            elif strict:
                errors.append(("MODIFIED", name))
            else:
                warnings.append(("SOURCE DIFFERS", name))
    errors.extend(("UNEXPECTED", name) for name in sorted(unexpected_files(root, inventory))
                  if affects_run(name, scope))
    print(f"Source revision: {manifest['source_revision']}")
    print(f"Scope: {scope}; {len(expected)} relevant files ({len(inventory)-len(expected)} outside scope).")
    print(f"Source check: {matches} matched; {len(warnings)} warning(s); {len(errors)} blocking issue(s).")
    for kind, name in warnings + errors:
        print(f"  {kind}: {name}")
    if errors:
        print("Source verification FAILED. Restore the matching source files or explicitly use --skip-verify for local development.")
    elif warnings:
        print("Preflight allows build with warnings; source differs from the reference. Behaviour is not verified.")
        if any(kind == "SOURCE DIFFERS" for kind, _ in warnings):
            print("SOURCE DIFFERS means file contents differ, not that the file is broken. Review against the reference revision; build/tests determine compatibility.")
    else:
        print("Source verification PASSED.")
    return not errors
