"""Maintainer-only tool: build inventory from an exact committed Git tree."""
from pathlib import Path
import argparse
import json
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def generate(revision="HEAD"):
    commit = subprocess.check_output(["git", "rev-parse", "--verify", revision + "^{commit}"],
                                     cwd=ROOT, text=True).strip()
    tree = subprocess.check_output(["git", "ls-tree", "-r", "-z", commit], cwd=ROOT)
    files = {}
    for entry in tree.split(b"\0"):
        if not entry:
            continue
        metadata, name = entry.split(b"\t", 1)
        mode, kind, digest = metadata.decode("ascii").split()
        path = name.decode("utf-8")
        if path == "manifest.json":
            continue
        if kind != "blob" or mode not in ("100644", "100755"):
            raise ValueError(f"Unsupported tracked entry: {path}")
        files[path] = digest
    return {"format_version": 1, "algorithm": "git-blob-sha1",
            "source_revision": commit, "files": dict(sorted(files.items()))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default="HEAD")
    args = parser.parse_args()
    manifest = generate(args.revision)
    (ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                                        encoding="utf-8")
    print(f"Generated manifest for {manifest['source_revision']}: {len(manifest['files'])} files")
