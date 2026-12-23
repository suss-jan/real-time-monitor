"""Copy into the repo root. Preview, --apply or --rollback. Python 3.10+."""
import argparse
import base64
import hashlib
import json
import zlib
from pathlib import Path

ROOT = Path.cwd() / "frontend"
BACKUP = ROOT.parent / ".frontend-backup"
# Compressed source data only. The installer never executes the payload.
DATA = """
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
BcYQbaU=
"""
known, files = json.loads(zlib.decompress(base64.b64decode(DATA)))
paths = set(known) | set(files)


def read(name):
    p = ROOT / name
    if p.is_symlink() or p.resolve() != p.absolute():
        raise SystemExit(f"Refusing linked path {p}")
    return p.read_bytes() if p.exists() else None


def digest(data):
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest() if data is not None else None


def planned():
    result = {k: v.encode() for k, v in files.items()}
    # Move local networking code intact, changing only the order model import.
    for name in ("connectionConfig", "liveOrders", "ordersApi"):
        old = f"src/{name}.ts"
        new = f"src/infrastructure/{name}.ts"
        if (data := read(old)) is not None:
            result[new] = data.replace(b"./orderModels", b"@/features/orders/orderModels")
    return result


def write(name, data):
    target = ROOT / name
    if data is None:
        target.unlink(missing_ok=True)
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def restore():
    manifest = json.loads((BACKUP / "changes.json").read_text())
    if not set(manifest) <= paths:
        raise SystemExit("Unknown backup entries")
    originals = {}
    for name, (before, after) in manifest.items():
        saved = BACKUP / name
        data = saved.read_bytes() if before else None
        if digest(data) != before or digest(read(name)) not in (before, after):
            raise SystemExit(f"Review local changes to {name} before rollback")
        originals[name] = data
    for name, data in originals.items():
        write(name, data)
    print("Original files restored. Keep or move .frontend-backup before applying again.")


def migrate(apply):
    result = planned()
    changes = {}
    for name in sorted(paths):
        before, after = read(name), result.get(name)
        if digest(before) == digest(after):
            continue
        if before is not None and digest(before) not in known.get(name, []):
            if name not in ("src/connectionConfig.ts","src/liveOrders.ts","src/ordersApi.ts"):
                raise SystemExit(f"Unrecognised local edits in {name}. Nothing written.")
        print("REMOVE" if after is None else "ADD" if before is None else "UPDATE", name)
        changes[name] = (before, after)
    if not apply or not changes:
        print("Preview only. Use --apply to install." if changes else "Already installed.")
        return
    if BACKUP.exists():
        raise SystemExit("Existing .frontend-backup found. Keep it safe before retrying.")
    BACKUP.mkdir()
    (BACKUP / ".gitignore").write_text("*\n")
    for name, (before, _) in changes.items():
        if before is not None:
            copy = BACKUP / name
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_bytes(before)
    manifest = {k:[digest(a),digest(b)] for k,(a,b) in changes.items()}
    (BACKUP / "changes.json").write_text(json.dumps(manifest,indent=2))
    try:
        for name, (_, data) in changes.items():
            write(name, data)
    except BaseException:
        for name, (data, _) in changes.items():
            write(name, data)
        raise
    print("Installed. Run npm test and npm run build inside frontend.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--apply",action="store_true")
    flags.add_argument("--rollback",action="store_true")
    args = parser.parse_args()
    if not (ROOT / "package.json").is_file() or BACKUP.is_symlink():
        raise SystemExit("Expected a project root with frontend/package.json and no linked backup")
    if args.rollback:
        restore()
    else:
        migrate(args.apply)
