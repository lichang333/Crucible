"""Exercise PR review from a disposable repository with an offline agy fixture."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


REVIEW = Path(__file__).resolve().with_name("review_pr.py")
MODEL = "gemini-4-neon-high"


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.repo = root / "repo"
        self.repo.mkdir()
        self.env = {"HOME": str(root), "PATH": str(root) + os.pathsep + os.defpath,
                    "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}
        self.git("init", "-q")
        self.git("config", "user.email", "local@example.invalid")
        self.git("config", "user.name", "Fixture")
        self.fork = self.commit("old", b"original\n")
        self.git("checkout", "-qb", "feature")
        self.commit("old", b"first change\n")
        self.head = self.commit("new", b"second change\n")
        self.git("checkout", "-q", self.fork)
        self.base = self.commit("upstream", b"base branch only\n")

        self.calls = root / "calls"
        self.fake = root / "agy"
        self.init = {"event": "init", "conversation_id": "fixture",
                     "init": {"model": MODEL, "permission_mode": "request-review"}}
        self.answer = f"HEAD {self.head}\nVERDICT CLEAR\nBoth changes are covered."
        self.result = {"conversation_id": "fixture", "status": "SUCCESS", "response": self.answer}
        self.respond()

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, env=self.env, text=True).strip()

    def commit(self, name, data):
        (self.repo / name).write_bytes(data)
        self.git("add", name)
        self.git("commit", "-qm", name)
        return self.git("rev-parse", "HEAD")

    def respond(self, *, initial=None, result=None, code=0, steps=()):
        events = [self.init] if initial is None else initial
        events = events + [{"event": "step_update", "step_update": {
            "conversation_id": "fixture", "step_type": kind}} for kind in steps]
        events = events + [{"event": "result", "result": dict(self.result, **(result or {}))}]
        self.fake.write_text(f"""#!{sys.executable}
import json, sys
with open({str(self.calls)!r}, "a") as log:
    print(json.dumps([sys.argv[1:], sys.stdin.read()]), file=log)
for event in {events!r}:
    print(json.dumps(event))
sys.exit({code})
""")
        self.fake.chmod(0o700)

    def invoke(self, *args, base=None, head=None):
        return subprocess.run([sys.executable, str(REVIEW), "--base", base or self.base,
                               "--head", head or self.head, "--brief", "check both changes", *args],
                              cwd=self.repo, env=self.env, text=True, capture_output=True, timeout=15)

    def test_preview_is_local(self):
        for flags in (("--r",), ("--show-prompt", "--review")):
            self.assertNotEqual(self.invoke(*flags).returncode, 0)
        preview = self.invoke()
        self.assertEqual(preview.returncode, 0, preview.stderr)
        report = json.loads(preview.stdout)
        self.assertTrue(report["preview"])
        self.assertEqual(report["head"], self.head)
        self.assertEqual(report["merge_base"], self.fork)
        self.assertNotIn("verdict", report)
        self.assertFalse(self.calls.exists())

    def test_reviews_complete_three_dot_diff_only_once(self):
        self.respond(steps=("user_input", "system_message", "agent_response"))
        (self.repo / "old").write_text("private working copy\n")
        (self.repo / "untracked").write_text("private file\n")
        local = self.invoke("--show-prompt")
        self.assertEqual(local.returncode, 0, local.stderr)
        self.assertFalse(self.calls.exists())
        proc = self.invoke("--review")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        review = json.loads(proc.stdout)
        for key, value in dict(base=self.base, head=self.head, model=MODEL,
                               verdict="CLEAR", response=self.answer).items():
            self.assertEqual(review[key], value)
        args, payload = json.loads(self.calls.read_text())
        self.assertNotIn("--print", args)
        self.assertEqual(args[args.index("--input-format") + 1], "stream-json")
        self.assertEqual(len(payload.split("\n")), 2)
        self.assertTrue(payload.endswith("\n"))
        message = json.loads(payload)
        self.assertEqual(message, {"event": "user", "message": {"content": local.stdout}})
        prompt = message["message"]["content"]
        self.assertNotIn("--disable-slash-commands", args, "agy ignores --mode plan with this flag")
        for option, value in [("--mode", "plan"), ("--model", MODEL), ("--output-format", "stream-json")]:
            self.assertEqual(args[args.index(option) + 1], value)
        for text in (self.base, self.head, "check both changes", "-original", "+first change", "+second change"):
            self.assertIn(text, prompt)
        for excluded in ("base branch only", "private working copy", "private file"):
            self.assertNotIn(excluded, prompt)
        self.assertNotIn("first change", " ".join(args))

    def test_invalid_revisions_and_unreviewable_diff_never_dispatch(self):
        binary = self.commit("binary", b"\x00\x01\x02")
        for base, head in [(self.base, self.head[:8]), ("HEAD", self.head), (self.base, "0" * 40),
                           (self.base, self.fork), (self.base, binary)]:
            with self.subTest(base=base, head=head):
                self.assertNotEqual(self.invoke("--review", base=base, head=head).returncode, 0)
        self.assertFalse(self.calls.exists())

    def test_rejects_unverified_or_unsuccessful_review(self):
        cases = {
            "missing init": {"initial": []},
            "missing model": {"initial": [dict(self.init, init={"permission_mode": "request-review"})]},
            "model mismatch": {"initial": [dict(self.init, init=dict(self.init["init"], model="other"))]},
            "wrong mode": {"initial": [dict(self.init, init=dict(self.init["init"], permission_mode="auto"))]},
            "unexpected command": {"initial": [dict(self.init, init=dict(
                self.init["init"], expanded_commands=[{"name": "other", "type": "skill"}]))]},
            "tool activity": {"steps": ("user_input", "run_command", "agent_response")},
            "wrong session": {"result": {"conversation_id": "other"}},
            "failed status": {"result": {"status": "FAILED"}},
            "failed process": {"code": 1},
            "empty": {"result": {"response": ""}},
            "stale head": {"result": {"response": self.answer.replace(self.head, self.fork)}},
            "ambiguous": {"result": {"response": self.answer.replace("VERDICT CLEAR", "looks clear")}},
            "conflicting": {"result": {"response": self.answer + "\nVERDICT CHANGES_REQUESTED"}},
        }
        for name, response in cases.items():
            with self.subTest(name):
                self.respond(**response)
                self.assertNotEqual(self.invoke("--review").returncode, 0)
        self.assertEqual(len(self.calls.read_text().splitlines()), len(cases))

    def test_non_clear_verdict_preserves_findings_without_passing(self):
        for verdict in ("CHANGES_REQUESTED", "INCOMPLETE"):
            with self.subTest(verdict):
                response = f"HEAD {self.head}\nVERDICT {verdict}\nMissing coverage."
                self.respond(result={"response": response})
                review = self.invoke("--review")
                self.assertNotEqual(review.returncode, 0)
                report = json.loads(review.stdout)
                self.assertEqual(report["verdict"], verdict)
                self.assertEqual(report["response"], response)


if __name__ == "__main__":
    unittest.main()
