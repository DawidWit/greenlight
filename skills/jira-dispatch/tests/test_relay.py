"""Offline CLI tests. No network, Jira credentials or Claude installation needed."""
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
from types import SimpleNamespace

SKILL = Path(__file__).resolve().parents[1]
KEY = "DEMO-17"
FAKE = """#!/usr/bin/env python3
import json, os, sys, time
args = sys.argv[1:]
if args == ["auth", "status"]:
    print(json.dumps({"loggedIn": True, "authMethod": os.getenv("AUTH", "claude.ai")}))
elif args == ["plugin", "list"]:
    print(os.getenv("PLUGIN", "greenlight@greenlight-marketplace"))
elif args == ["--version"]:
    print("fake")
else:
    if os.getenv("READ_DELAY"):
        time.sleep(float(os.environ["READ_DELAY"]))
    text = sys.stdin.read()
    if "spawn child" in text:
        import subprocess
        from pathlib import Path
        subprocess.Popen([sys.executable, "-c",
            "import signal, time; from pathlib import Path; "
            "signal.signal(signal.SIGTERM, signal.SIG_IGN); Path('ready').touch(); "
            "time.sleep(2); Path('escaped').touch()"])
        time.sleep(20)
    flag = "--resume" if "Reply from" in text else "--session-id"
    sid = args[args.index(flag) + 1]
    if "slow" in text:
        time.sleep(30)
    if "wrong session" in text:
        sid = "other"
    print(json.dumps({"session_id": sid, "result": text, "is_error": "failure" in text}))
"""


class RelayTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name).resolve()
        self.env = dict(os.environ, HOME=str(home), PATH=str(home) + os.pathsep + os.environ["PATH"],
                        GIT_CONFIG_NOSYSTEM="1")
        self.config = json.loads((SKILL / "config.example.json").read_text())
        self.path = home / ".config/jira-dispatch/config.json"
        self.path.parent.mkdir(parents=True)
        self.write_config()
        self.repo = home / "src/demo-web"
        self.repo.mkdir(parents=True)
        subprocess.run(["git", "init", "-q"], cwd=self.repo, env=self.env, check=True)
        subprocess.run(["git", "remote", "add", "origin", self.config["repositories"]["web"]["origin"]],
                       cwd=self.repo, env=self.env, check=True)
        (home / "claude").write_text(FAKE)
        (home / "claude").chmod(0o700)
        self.cmd = [sys.executable, str(SKILL / "scripts/relay.py")]

    def write_config(self):
        self.path.write_text(json.dumps(self.config))

    def call(self, *args, msg="test", fail=False):
        p = subprocess.run(self.cmd + list(args), env=self.env, cwd=self.repo,
                           input=msg, text=True, capture_output=True, timeout=8)
        self.assertEqual(p.returncode != 0, fail, p.stderr or p.stdout)
        if not fail:
            return json.loads(p.stdout)
        self.assertNotIn("Traceback", p.stderr)

    def test_check_and_origin(self):
        self.assertEqual(self.call("check")["repo"], "web")
        self.config["repositories"]["web"]["origin"] += "-other"
        self.write_config()
        self.call("check", fail=True)

    def test_unlisted_path(self):
        self.config["repositories"].pop("web")
        self.write_config()
        self.call("start", KEY, fail=True)

    def test_config_and_keys(self):
        for key in ["../other", "OTHER-1", "DEMO-0", "DEMO-7/8"]:
            self.call("start", key, fail=True)
        self.config["statuses"]["working"] = "To Do"
        self.write_config()
        self.call("check", fail=True)
        self.path.unlink()
        self.call("check", fail=True)

    def test_auth_and_plugin(self):
        self.env["AUTH"] = "api_key"
        self.call("check", fail=True)
        self.env.pop("AUTH")
        self.env["PLUGIN"] = "other-greenlight@test"
        self.call("check", fail=True)

    def test_resume_and_replay(self):
        self.assertEqual(self.call("status", KEY)["phase"], "new")
        a = self.call("start", KEY, msg="$(touch unsafe) 🔎")
        self.assertFalse((self.repo / "unsafe").exists())
        self.assertIn("🔎", a["result"])
        self.call("start", KEY, fail=True)
        self.call("reply", KEY, "--turn", "2", fail=True)
        b = self.call("reply", KEY, "--turn", "1", msg="next")
        self.assertEqual(a["session_id"], b["session_id"])
        self.assertEqual(b["turn"], 2)
        self.call("reply", KEY, "--turn", "1", fail=True)

    def test_other_site_has_no_session(self):
        self.call("start", KEY)
        self.config["site"] = "another.atlassian.net"
        self.write_config()
        self.assertEqual(self.call("status", KEY)["phase"], "new")
        self.call("reply", KEY, "--turn", "1", fail=True)

    def test_failure_is_visible(self):
        for key, msg in [(KEY, "wrong session"), ("DEMO-18", "failure")]:
            self.call("start", key, msg=msg, fail=True)
            self.assertEqual(self.call("status", key)["phase"], "error")

    def test_status_changes_are_opt_in(self):
        self.assertIs(self.call("check")["auto_transition"], False)
        del self.config["auto_transition"]
        self.write_config()
        self.assertIs(self.call("check")["auto_transition"], False)
        for setting in ["false", 1, None]:
            self.config["auto_transition"] = setting
            self.write_config()
            self.call("check", fail=True)
        self.config["auto_transition"] = True
        self.write_config()
        self.assertIs(self.call("check")["auto_transition"], True)

    def test_slow_reader_receives_entire_prompt(self):
        self.env["READ_DELAY"] = "1.25"
        text = "a" * (1024 * 1024) + "🔎"
        response = self.call("start", KEY, msg=text)
        self.assertEqual(json.loads(response["result"].split("\n", 1)[1]), text)

    def test_failed_spawn_does_not_consume_a_turn(self):
        spec = importlib.util.spec_from_file_location("relay", self.cmd[1])
        relay = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(relay)
        relay.CONFIG = self.path
        relay.STATE = Path(self.env["HOME"]) / ".local/state/jira-dispatch"
        info = dict(root=str(self.repo), repo="web")
        for action in ("start", "reply"):
            args = SimpleNamespace(action=action, key=KEY, turn=1)
            before = self.call("status", KEY)
            with mock.patch.object(relay, "check", return_value=info), \
                    mock.patch.object(sys, "stdin", io.StringIO("test")), \
                    mock.patch.object(subprocess, "Popen", side_effect=FileNotFoundError):
                with self.assertRaises(OSError):
                    relay.dispatch(args)
            self.assertEqual(self.call("status", KEY), before)
            result = self.call(action, KEY, "--turn", "1")
            self.assertEqual(result["phase"], "returned")

    def test_stop_reaches_child_ignoring_termination(self):
        with subprocess.Popen(self.cmd + ["start", KEY], cwd=self.repo, env=self.env,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as p:
            try:
                p.stdin.write("spawn child")
                p.stdin.close()
                for _ in range(100):
                    if (self.repo / "ready").exists():
                        break
                    time.sleep(0.05)
                self.assertTrue((self.repo / "ready").exists())
                self.call("stop", KEY, "--turn", "1")
                p.wait(timeout=6)
                time.sleep(2.1)
                self.assertFalse((self.repo / "escaped").exists())
                self.assertEqual(self.call("status", KEY)["phase"], "stopped")
            finally:
                if p.poll() is None:
                    p.terminate()

    def test_stop_only_the_running_turn(self):
        with subprocess.Popen(self.cmd + ["start", KEY], cwd=self.repo, env=self.env,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as p:
            try:
                p.stdin.write("slow")
                p.stdin.close()
                for _ in range(50):
                    if self.call("status", KEY)["phase"] == "running":
                        break
                    time.sleep(0.05)
                self.call("start", "DEMO-19", fail=True)
                self.call("stop", KEY, "--turn", "2", fail=True)
                self.call("stop", KEY, "--turn", "1")
                p.wait(timeout=6)
                self.assertEqual(self.call("status", KEY)["phase"], "stopped")
            finally:
                if p.poll() is None:
                    p.terminate()
