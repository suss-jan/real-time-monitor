"""Generate the portable bootstrap from committed benchmark sources, never edit the bundle by hand."""
import argparse
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

def main():
    """Read the tracked sources from a single commit and write a reproducible Python bundle."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--ref", default="HEAD")
    args = parser.parse_args()
    revision = subprocess.check_output(["git", "rev-parse", args.ref], cwd=ROOT, text=True).strip()
    files = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", revision], cwd=ROOT, text=True).splitlines()
    selected = [name for name in files if (
        name.startswith("experiments/matched-stack/") and name.rsplit("/", 1)[-1] not in
        {"bootstrap.py", "bootstrap_template.py.txt", "generate_bootstrap.py", ".gitignore", "README.md", "BOOTSTRAP.md", "CODE_MAP.md"}
        or name.startswith("frontend/benchmarks/matched/")
        or name in {"frontend/package.json", "frontend/package-lock.json", "pyproject.toml", "uv.lock"}
    )]
    contents = {}
    for name in sorted(selected):
        contents[name] = subprocess.check_output(["git", "show", revision + ":" + name], cwd=ROOT).decode("utf-8")
    template = (HERE / "bootstrap_template.py.txt").read_text(encoding="utf-8")
    # JSON string literals are valid Python strings; ensure_ascii escapes consistently.
    bundle = template.replace("__SOURCE_REVISION__", revision).replace("__EMBEDDED_FILES__", json.dumps(contents, ensure_ascii=False, indent=2))
    (HERE / "bootstrap.py").write_text(bundle, encoding="utf-8", newline="\n")

if __name__ == "__main__":
    main()
