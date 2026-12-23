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
ffVkwMHm8v8CoOKcTg==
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
