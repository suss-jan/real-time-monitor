"""Validate reporting and one extracted-bundle smoke; never rerun the market benchmark.

Run with the existing approved dotnet, node, uv and Chromium environment on PATH.
Usage: .venv/bin/python scripts/validate_market_report.py --root /tmp/new-validation-root
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

repo=Path(__file__).resolve().parents[1]
work=repo/'experiments/matched-stack'

def run(*args):
    subprocess.run([str(x) for x in args],cwd=repo,check=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--results',type=Path,default=repo/'docs/performance/results/market-open-local')
    args=parser.parse_args()
    root=args.root.resolve()
    if root.exists():raise SystemExit('Choose a new validation root; existing evidence is never overwritten.')
    run(sys.executable,work/'report.py','--results',args.results)
    run(sys.executable,work/'check_report.py',args.results/'report.html')
    run(sys.executable,work/'bootstrap.py','--root',root)
    manifest=json.loads((root/'bundle-manifest.json').read_text())
    for name,digest in manifest['files_sha256'].items():
        assert hashlib.sha256((repo/name).read_bytes()).hexdigest()==digest,name
        assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest,name
    # Reuse installed dependencies, but run against freshly extracted source files.
    shutil.copytree(repo/'.venv',root/'.venv',symlinks=True)
    shutil.copytree(repo/'frontend/node_modules',root/'frontend/node_modules',symlinks=True)
    run(sys.executable,work/'bootstrap.py','--root',root,'--reuse','--run','smoke')
    print('PASS: report regression, embedded source hashes, extracted-bundle tests/parity/one smoke.')

if __name__=='__main__':main()
