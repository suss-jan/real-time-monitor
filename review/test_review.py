import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from review.run_review import prepare, normalize, model_env, MODEL

BASE, HEAD = "a"*40, "b"*40
MANIFEST = {"base_sha": BASE, "head_sha": HEAD, "reviewed_paths": ["simulator/src/simulator/foo.py"],
    "scope":"simulator-only","added_lines":{"simulator/src/simulator/foo.py":[5]},"excluded_paths":["secret.env"],"context_omitted":[]}
COVERAGE = {"total_chunks":1,"failed_chunks":0,"files_not_reviewed":[],"files_partially_reviewed":[]}
ISSUE = {"relevant_file":MANIFEST["reviewed_paths"][0],"start_line":5,"end_line":5,
         "issue_content":"Requirement: Stop between commits | Trigger: stop set | Expected: no further rows | Predicted: extra commit | Impact: unexpected events | Test: stop after first progress callback | Scope: changed line", "confidence":9}

class ReviewTests(unittest.TestCase):
    def test_never_marks_candidate_verified(self):
        out=normalize({"review":{"key_issues_to_review":[ISSUE]},"usage":{"prompt_tokens":1000,"completion_tokens":500},"coverage":COVERAGE}, MANIFEST)
        self.assertEqual(out["candidates"][0]["status"],"UNVERIFIED")
        self.assertFalse(out["merge_authorized"])
        self.assertEqual(out["estimated_hku_credits"],450)
    def test_empty_is_not_approval(self):
        result=normalize({"review":{"key_issues_to_review":[]},"coverage":COVERAGE},MANIFEST)
        self.assertEqual(result["status"],"NO_CANDIDATES_NOT_APPROVAL")
        self.assertFalse(result["merge_authorized"])
    def test_partial_coverage_is_inconclusive(self):
        result=normalize({"review":{"key_issues_to_review":[]},"coverage":{**COVERAGE,"files_not_reviewed":["x.py"]}},MANIFEST)
        self.assertEqual(result["status"],"INCONCLUSIVE")
    def test_bad_line_or_path_is_rejected(self):
        result=normalize({"review":{"key_issues_to_review":[{**ISSUE,"relevant_file":"secret.env"}]},"coverage":COVERAGE},MANIFEST)
        self.assertEqual(result["status"],"INCONCLUSIVE")
        self.assertEqual(result["candidates"],[])
    def test_missing_rubric_rejected(self):
        result=normalize({"review":{"key_issues_to_review":[{**ISSUE,"issue_content":"vague concern"}]},"coverage":COVERAGE},MANIFEST)
        self.assertEqual(result["status"],"INCONCLUSIVE")
        self.assertEqual(result["candidates"],[])
    def test_unchanged_line_rejected(self):
        result=normalize({"review":{"key_issues_to_review":[{**ISSUE,"start_line":9,"end_line":9}]},"coverage":COVERAGE},MANIFEST)
        self.assertEqual(result["status"],"INCONCLUSIVE")
        self.assertEqual(result["candidates"],[])
    def test_environment_pins_endpoint_and_no_fallback(self):
        env=model_env("fake-key",Path("/tmp/fixture.txt"))
        self.assertEqual(env["CONFIG__MODEL"],"openai/"+MODEL)
        self.assertEqual(env["CONFIG__FALLBACK_MODELS"],"[]")
        self.assertEqual(json.loads(env["LITELLM__EXTRA_HEADERS"]),{"api-key":"fake-key"})
        self.assertEqual(env["CONFIG__NUM_RETRIES"],"0")
    def test_prepare_reads_committed_fixtures_not_untracked_secrets(self):
        with tempfile.TemporaryDirectory() as td:
            repo=Path(td)/"repo";repo.mkdir()
            def git(*args):
                return subprocess.run(["git","-C",str(repo),*args],check=True,capture_output=True,text=True).stdout.strip()
            git("init","-q");git("config","user.name","Test");git("config","user.email","test@example.invalid")
            path=repo/MANIFEST["reviewed_paths"][0];path.parent.mkdir(parents=True)
            path.write_text("return_value = 1\n")
            fixture=repo/"simulator/scenarios/orders/normal.csv";fixture.parent.mkdir(parents=True);fixture.write_text("event\nA\n")
            git("add",".");git("commit","-qm","base");base=git("rev-parse","HEAD")
            path.write_text("return_value = 2\n");(repo/"secret.env").write_text("DO_NOT_SEND=secret\n")
            git("add",".");git("commit","-qm","head");head=git("rev-parse","HEAD")
            out=Path(td)/"output"; manifest=prepare(repo,base,head,out)
            self.assertEqual(manifest["status"],"PREPARED")
            self.assertIn("normal.csv",(out/"context.txt").read_text())
            self.assertNotIn("DO_NOT_SEND",(out/"context.txt").read_text())
            self.assertNotIn("DO_NOT_SEND",(out/"change.diff").read_text())
            self.assertIn("secret.env",manifest["excluded_paths"])
            self.assertEqual(manifest["added_lines"], {MANIFEST["reviewed_paths"][0]: [1]})

if __name__=="__main__":
    unittest.main()
