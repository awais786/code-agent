"""Tests for run.py, with a stand-in for Claude: nothing here costs money. Run: python3 -m unittest <this file>"""

import contextlib
import io
import json
import os
import stat
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run  # noqa: E402

FAKE = """#!/usr/bin/env python3
import json, sys
sys.stdin.read()
index = "codegraph_callers" in " ".join(sys.argv)
def say(o): print(json.dumps(o))
def use(i, name): say({"type": "assistant", "message": {"id": "m%d" % i, "content": [{"type": "tool_use", "id": "t%d" % i, "name": name, "input": {"file_path": "app/a.py"}}]}})
def got(i, text): say({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t%d" % i, "content": text}]}})
say({"type": "system", "subtype": "init", "tools": ["Read"]})
use(1, "Read"); got(1, "x" * 100)
if index: use(2, "mcp__codegraph__codegraph_callers"); got(2, [{"type": "text", "text": "y" * 30}])
say({"type": "result", "subtype": "success", "total_cost_usd": 0.5, "duration_ms": 2000, "usage": {"output_tokens": 7},
     "result": "see app/a.py:2 and a.py:99 and gone.py:1\\nThe code index was not used."})
"""


class Trial(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.trial = os.path.join(temp.name, "trial")
        for path in ("tickets/t1", "snapshots/t1/.codegraph", "cbm/t1", "snapshots/t1/app", "bin"):
            os.makedirs(os.path.join(self.trial, path))
        for path, text in (("tickets/t1/prompt.md", "p"), ("tickets/t1/key.md", "k"), ("snapshots/t1/app/a.py", "1\n2\n3\n"),
                           ("bin/claude", FAKE)):
            with open(os.path.join(self.trial, path), "w") as f:
                f.write(text)
        claude = os.path.join(self.trial, "bin", "claude")
        os.chmod(claude, os.stat(claude).st_mode | stat.S_IXUSR)
        path = mock.patch.dict(os.environ, {"PATH": os.path.join(self.trial, "bin") + os.pathsep + os.environ["PATH"]})
        path.start()
        self.addCleanup(path.stop)

    def go(self, budget, runs=2):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            run.run_all(self.trial, runs, 2, budget)
        return out.getvalue()

    def test_every_run_is_measured_and_not_repeated(self):
        self.go(100)
        done = run.results(self.trial)
        self.assertEqual(len(done), 8)
        by = {r["setup"]: r for r in done}
        self.assertEqual((by["B"]["read_chars"], by["B"]["steps"], by["B"]["usd"]), (100, 1, 0.5))
        self.assertEqual((by["C"]["read_chars"], by["C"]["calls"]), (130, {"Read": 1, "codegraph_callers": 1}))
        self.assertEqual((by["A"]["references"], by["A"]["bad_references"]), (3, ["a.py:99", "gone.py:1"]))
        self.assertEqual(run.todo(self.trial, 2), [])
        self.assertIn("| t1 | C | 2 of 2 | $0.50 ($0.50 to $0.50) | 130 | 2 | 2 | 1 | 1 (1) | 4 of 6 |", run.table(self.trial))

    def test_the_budget_is_never_passed(self):
        self.assertIn("not started, budget", self.go(2.0))
        self.assertLessEqual(sum(r["usd"] for r in run.results(self.trial)), 2.0)
        self.assertGreater(len(run.results(self.trial)), 0)

    def test_a_run_without_its_index_does_not_count(self):
        lines = [json.dumps({"type": "system", "subtype": "init", "mcp_servers": [{"name": "codegraph", "status": status}]})
                 for status in ("connected", "failed")]
        end = json.dumps({"type": "result", "subtype": "success", "total_cost_usd": 1, "result": ""})
        self.assertEqual([run.measure([line, end], self.trial)["ok"] for line in lines], [True, False])

    def test_blind_copies_do_not_name_the_setup(self):
        self.go(100, runs=1)
        self.assertEqual(run.blind(self.trial), 4)
        for name in os.listdir(os.path.join(self.trial, "blind")):
            with open(os.path.join(self.trial, "blind", name)) as f:
                self.assertNotIn("code index", f.read())


class Setups(unittest.TestCase):
    def test_each_setup_gets_its_own_index_and_nobody_gets_other_tools(self):
        for setup in "ABCD":
            args = run.command(setup)
            servers, allowed = args[args.index("--mcp-config") + 1], args[args.index("--allowedTools") + 1]
            self.assertEqual(args[args.index("--tools") + 1], "Read,Grep,Glob", setup)
            self.assertEqual('"codegraph": {' in servers, setup in "AC")
            self.assertEqual("mcp__codegraph__codegraph_callers" in allowed, setup in "AC")
            self.assertEqual("codebase-memory" in servers and "mcp__codebase-memory__trace_path" in allowed, setup == "D")
            self.assertEqual("CODEGRAPH_MCP_TOOLS" in servers, setup == "C")
            self.assertEqual("mcp__codegraph__codegraph_explore" in allowed, setup == "A")

    def test_the_setups_differ_only_in_how_to_look_things_up(self):
        texts = {s: run.agent(s)[3] for s in "ABCD"}
        for text in texts.values():
            self.assertEqual(text.split("## Report")[1], texts["A"].split("## Report")[1])
            self.assertEqual(text.split("## How to work")[1].split("## Keep it lean")[0],
                             texts["A"].split("## How to work")[1].split("## Keep it lean")[0])
        self.assertEqual(len({run.agent(s)[0] for s in "ABCD"}), 1)


if __name__ == "__main__":
    unittest.main()
