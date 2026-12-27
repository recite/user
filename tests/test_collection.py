import base64
import random
import subprocess
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock, patch

from scripts.analyze_imports import analyze_repo, extract_imports
from scripts.count_libs import scans
from scripts.find_repos import candidate, sample_hour
from scripts.github_utils import github
from scripts.main import collect


class Sampling(unittest.TestCase):
    def test_relative_imports_and_bad_syntax(self):
        source = b"""import os, pandas as pd, pandas.api
from .local import x
from ..package.module import y
from PIL.Image import open
# import numpy
"""
        self.assertEqual(extract_imports(source), {"pandas", "PIL"})
        with self.assertRaises(SyntaxError):
            extract_imports("import invalid\n(")

    @patch("scripts.analyze_imports.github")
    def test_tree_and_blob(self, get):
        def tree(files):
            return dict(
                sha="rev",
                truncated=False,
                tree=[
                    dict(mode=mode, sha=path, path=path, size=size)
                    for path, size, mode in files
                ],
            )

        get.return_value = tree([("link.py", 0, "120000"), ("a.txt", 1, "100644")])
        rng = random.Random(1)
        self.assertEqual(analyze_repo("x/y", 1, rng)["status"], "no_python")
        get.return_value = tree([("big.py", 1000001, "100644")])
        self.assertEqual(analyze_repo("x/y", 1, rng)["status"], "failed")
        get.return_value = dict(sha="rev", truncated=True)
        self.assertEqual(analyze_repo("x/y", 1, rng)["errors"], {"tree": "truncated"})
        contents = {"a.py": b"import numpy", "b.py": b"(", "c.py": b""}

        def fetch(url, **params):
            if url.endswith("/HEAD"):
                return tree(
                    [(path, len(body), "100755") for path, body in contents.items()]
                )
            path = url.split("/")[-1]
            return dict(
                sha=path,
                encoding="base64",
                content=base64.b64encode(contents[path]).decode(),
            )

        get.side_effect = fetch
        result = analyze_repo("x/y", 5, rng)
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["imports"], {"a.py": ["numpy"], "c.py": []})
        self.assertEqual(result["errors"], {"b.py": "unreadable"})
        single = analyze_repo("x/y", 1, rng)
        self.assertEqual(len(single["imports"]) + len(single["errors"]), 1)

    @patch("scripts.find_repos.time.sleep")
    @patch("scripts.find_repos.github")
    def test_search(self, get, sleep):
        now = datetime(2026, 1, 1, 1, 30, tzinfo=UTC)
        rng = Mock()
        rng.randint.return_value = 1
        hour = sample_hour(now, rng)
        self.assertEqual(hour, datetime(2026, 1, 1, tzinfo=UTC))
        rng.randrange.return_value = 100
        item = dict(
            private=False,
            fork=False,
            language="Python",
            id=1,
            full_name="X/y",
            pushed_at="2026-01-01T00:00:00Z",
        )
        response = dict(incomplete_results=False, total_count=101, items=[item])
        get.return_value = response
        hit = candidate(hour, rng)
        self.assertEqual(hit["repo"], "X/y")
        self.assertIn("00:00:00Z..2026-01-01T00:59:59Z", hit["query"])
        self.assertEqual(get.call_args.kwargs["page"], "2")
        for bad in (
            dict(total_count=1001),
            dict(incomplete_results=True),
            dict(total_count=0),
        ):
            get.return_value = response | bad
            self.assertIsNone(candidate(hour, rng))
        get.side_effect = [response, response | {"total_count": 102}]
        self.assertIsNone(candidate(hour, rng))

    @patch("scripts.main.time.sleep")
    @patch("scripts.main.candidate")
    @patch("scripts.analyze_imports.github")
    def test_retry_once(self, get, choose, sleep):
        get.side_effect = subprocess.CalledProcessError(1, "gh")
        choose.side_effect = [{"repo": "a/r"}, {"repo": "b/r"}]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            (path / "processed_repos.txt").write_text("x/y\n")
            for _ in range(3):
                collect(path, 1, 2)
            attempts = list(scans(path / "scans.jsonl"))
            self.assertEqual([r["repo"] for r in attempts], ["a/r", "a/r", "b/r"])
            self.assertTrue(all(r["status"] == "failed" for r in attempts))

    @patch("scripts.github_utils.subprocess.run")
    def test_read_only(self, run):
        run.return_value.stdout = b'{"ok": true}'
        self.assertTrue(github("search/repositories", q="a b")["ok"])
        self.assertEqual(
            run.call_args.args[0],
            ["gh", "api", "--method", "GET", "search/repositories", "-f", "q=a b"],
        )
