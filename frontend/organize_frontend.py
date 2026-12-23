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
