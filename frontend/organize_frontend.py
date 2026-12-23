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
oFWF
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
