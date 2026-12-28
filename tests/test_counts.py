import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

from scripts.count_libs import count_libraries
from scripts.generate_dashboard_data import END, START, build, ranked
from scripts.verify_counts import verify


def scan(repo, status, imports=None):
    errors = {"x.py": "request"} if status in {"failed", "partial"} else {}
    return {
        "selection": {"repo": repo},
        "repo": repo,
        "revision": "aaa",
        "max_files": 5,
        "eligible_files": len(imports or {}) + len(errors),
        "fetch_date": "2026-01-01",
        "status": status,
        "errors": errors,
        "imports": imports or {},
    }


class Counts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root / "data"
        self.data.mkdir()
        (self.root / "README.md").write_text(f"Before\n{START}\n{END}\nAfter")
        (self.data / "processed_repos.txt").write_text("A/R\na/r\nb/r\nc/r\n")
        self.archive(
            ("A/r", "1.py", "torch"),
            ("a/r", "1.py", "torch"),
            ("a/r", "2.py", "torch"),
            ("a/r", "3.py", "torch"),
            ("a/r", "1.py", "pandas"),
            ("B/R", "1.py", "pandas"),
            ("b/r", "1.py", "Pandas"),
            ("b/r", "1.py", "os"),
            ("b/r", "1.py", "try"),
            ("b/r", "1.py", ""),
        )

    def archive(self, *rows):
        content = "".join(
            json.dumps(dict(repo=r, file_path=f, library=m, fetch_date="2025-01-01"))
            + "\n"
            for r, f, m in rows
        ).encode()
        info = tarfile.TarInfo("imports.jsonl")
        info.size = len(content)
        with tarfile.open(self.data / "imports.jsonl.tar.gz", "w:gz") as t:
            t.addfile(info, io.BytesIO(content))

    def log(self, *rows):
        (self.data / "scans.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in rows)
        )

    def test_distinct_units_and_case(self):
        counts, stats = count_libraries(self.data)
        self.assertEqual(counts, [("pandas", 2, 2), ("Pandas", 1, 1), ("torch", 1, 3)])
        self.assertEqual(stats["totalRepos"], 3)
        self.assertEqual(stats["historicalUnknown"], 1)
        self.assertEqual(stats["repoImports"], 4)
        self.assertEqual(stats["fileImports"], 6)
        self.assertEqual(
            stats["audit"],
            dict(
                duplicateFiles=1, invalidNames=2, standardLibrary=1, historicalRows=10
            ),
        )
        self.assertEqual(
            [r[3] for r in ranked([("a", 2, 2), ("b", 2, 3), ("c", 1, 8)])], [1, 1, 3]
        )

    def test_missing_repository(self):
        self.archive(("outside/repo", "file.py", "numpy"))
        with self.assertRaisesRegex(ValueError, "outside"):
            count_libraries(self.data)
        with self.assertRaisesRegex(ValueError, "outside"):
            verify(self.root)

    def test_attempts_and_genuine_zero(self):
        self.log(
            scan("x/r", "failed"),
            scan("z/r", "no_python"),
            scan("x/r", "complete", {"a.py": []}),
            scan("y/r", "partial", {"a.py": ["pandas"]}),
        )
        counts, stats = count_libraries(self.data)
        self.assertEqual(counts[0], ("pandas", 3, 3))
        self.assertEqual(stats["totalRepos"], 5)
        self.assertEqual(stats["reposWithHits"], 3)
        build(self.root, False)
        build(self.root, True)
        verify(self.root)
        readme = (self.root / "README.md").read_text()
        self.assertIn("60.00%", readme)
        self.assertTrue(readme.endswith("After"))
        (self.data / "library_counts.csv").write_text("library,count,file_count,rank\n")
        with self.assertRaises(ValueError):
            verify(self.root)
        with self.assertRaises(ValueError):
            build(self.root, True)

    def test_reject_inconsistent_logs(self):
        for attempt in [
            scan("B/r", "complete", {"a.py": []}),
            scan("d/r", "failed", {"a.py": []}),
            scan("d/r", "complete"),
            scan("d/r", "partial", {"x.py": []}),
        ]:
            with self.subTest(attempt=attempt):
                self.log(attempt)
                with self.assertRaises(ValueError):
                    count_libraries(self.data)
