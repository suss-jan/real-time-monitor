import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.verify import blob_hash, verify
import run


class IntegrityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.entries = {"backend/src/Example.cs": b"class Example {}\n",
                        "data-generator/config.yaml": b"rate: 10\n"}
        for name, data in self.entries.items():
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        (self.root / "manifest.json").write_text(json.dumps({
            "format_version": 1, "algorithm": "git-blob-sha1",
            "source_revision": "a"*40, "files": {k: blob_hash(v) for k,v in self.entries.items()}
        }), encoding="utf-8")

    def check(self, strict=False, command="start"):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            ok = verify(self.root, strict=strict, command=command)
        return ok, out.getvalue()

    def test_exact_and_windows_line_endings(self):
        self.assertTrue(self.check()[0])
        (self.root/"backend/src/Example.cs").write_bytes(b"\xef\xbb\xbfclass Example {}\r\n")
        self.assertTrue(self.check(strict=True)[0])

    def test_changed_missing_and_obsolete_source(self):
        (self.root/"backend/src/Example.cs").write_text("class Wrong {}")
        (self.root/"data-generator/config.yaml").unlink()
        (self.root/"backend/src/ReleaseRule.cs").write_text("obsolete")
        ok, report = self.check()
        self.assertFalse(ok)
        for expected in ("SOURCE DIFFERS: backend/src/Example.cs", "MISSING: data-generator/config.yaml",
                         "UNEXPECTED: backend/src/ReleaseRule.cs"):
            self.assertIn(expected, report)

    def test_config_warning_strict_failure_and_generated_files(self):
        (self.root/"data-generator/config.yaml").write_text("rate: 20")
        (self.root/"backend/src/bin").mkdir()
        (self.root/"backend/src/bin/compiled.dll").write_bytes(b"generated")
        (self.root/"demo.db").write_bytes(b"database")
        (self.root/"package-lock.json").write_text("{}")
        ok, report = self.check()
        self.assertTrue(ok)
        self.assertIn("LOCAL CONFIG MODIFIED", report)
        self.assertFalse(self.check(strict=True)[0])

    def test_runtime_scope_ignores_missing_docs_tests_and_unrelated_files(self):
        p = self.root/"manifest.json"
        data = json.loads(p.read_text())
        data["files"].update({"docs/README.md": blob_hash(b"docs"), "backend/tests/Example.cs": blob_hash(b"test")})
        p.write_text(json.dumps(data))
        (self.root/"notes.txt").write_text("local notes")
        ok, report = self.check()
        self.assertTrue(ok)
        self.assertNotIn("docs/README.md", report)
        self.assertNotIn("backend/tests/Example.cs", report)
        self.assertFalse(self.check(strict=True)[0])
        self.assertFalse(self.check(command="test")[0])

    def test_modified_runtime_source_warns_but_strict_blocks(self):
        (self.root/"backend/src/Example.cs").write_text("class Different {}")
        ok, report = self.check()
        self.assertTrue(ok)
        self.assertIn("SOURCE DIFFERS", report)
        self.assertFalse(self.check(strict=True)[0])

    def test_missing_manifest_fails_closed(self):
        (self.root/"manifest.json").unlink()
        self.assertFalse(self.check()[0])

    def test_path_traversal_rejected(self):
        p = self.root/"manifest.json"
        value = json.loads(p.read_text())
        value["files"]["../outside.cs"] = "0"*40
        p.write_text(json.dumps(value))
        self.assertFalse(self.check()[0])

    def test_launcher_blocks_before_start_and_skip_is_explicit(self):
        with patch("run.verify_source", return_value=False) as check, patch("run.run") as start:
            with self.assertRaises(SystemExit) as exc:
                run.main([])
            self.assertEqual(exc.exception.code, 1)
            check.assert_called_once()
            start.assert_not_called()
            run.main(["--skip-verify"])
            start.assert_called_once()
            self.assertEqual(check.call_count, 1)

    def test_standalone_verify_does_not_start_application(self):
        with patch("run.verify_source", return_value=True) as check, patch("run.run") as start:
            run.main(["verify", "--strict"])
            check.assert_called_once_with(strict=True, command="start")
            start.assert_not_called()


if __name__ == "__main__":
    unittest.main()
