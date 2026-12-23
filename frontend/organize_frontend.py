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
Jo5K8UdacoEfuthe/ze7za+8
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
