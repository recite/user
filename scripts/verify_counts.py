"""Independently reconstruct the public CSV with SQLite distinct counts.

This check reads the source files directly, including the attempted-scan
ledger when present. It shares no aggregation or filtering code with the build.
"""

import csv
import json
import keyword
import sqlite3
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SCHEMA = """
CREATE TABLE roster (repo TEXT COLLATE NOCASE PRIMARY KEY);
CREATE TABLE hits (module TEXT, repo TEXT COLLATE NOCASE, path TEXT);
CREATE TABLE excluded (module TEXT PRIMARY KEY);
"""

DEDUPLICATE = """
CREATE TEMP TABLE unique_files AS
  SELECT DISTINCT module, lower(repo) AS repo, path
  FROM hits WHERE identifier(module)
    AND module NOT IN (SELECT module FROM excluded);
"""

RANKINGS = """
SELECT module, COUNT(DISTINCT repo) AS n, COUNT(*),
       RANK() OVER (ORDER BY COUNT(DISTINCT repo) DESC)
FROM unique_files GROUP BY module ORDER BY n DESC, module
"""


def verify(root: Path) -> None:
    data = root / "data"
    db = sqlite3.connect(":memory:")
    db.executescript(SCHEMA)
    db.executemany(
        "INSERT INTO excluded VALUES (?)",
        [(m,) for m in sys.stdlib_module_names.union(keyword.kwlist)],
    )
    db.create_function("identifier", 1, str.isidentifier)
    with (data / "processed_repos.txt").open() as roster:
        db.executemany(
            "INSERT OR IGNORE INTO roster VALUES (?)",
            ((s.strip(),) for s in roster if s.strip()),
        )
    with tarfile.open(data / "imports.jsonl.tar.gz") as archive:
        records = map(json.loads, archive.extractfile("imports.jsonl"))
        db.executemany(
            "INSERT INTO hits VALUES (?,?,?)",
            ((r["library"], r["repo"], r["file_path"]) for r in records),
        )
    if db.execute(
        "SELECT 1 FROM hits WHERE repo NOT IN (SELECT repo FROM roster) LIMIT 1"
    ).fetchone():
        raise ValueError("Import outside the historical roster")
    historical_unknown = db.execute(
        "SELECT COUNT(*) FROM roster WHERE repo NOT IN (SELECT repo FROM hits)"
    ).fetchone()[0]
    log = data / "scans.jsonl"
    if log.exists():
        with log.open() as stream:
            for scan in map(json.loads, stream):
                if scan["imports"]:
                    db.execute("INSERT INTO roster VALUES (?)", (scan["repo"],))
                    for path, modules in scan["imports"].items():
                        db.executemany(
                            "INSERT INTO hits VALUES (?,?,?)",
                            [(name, scan["repo"], path) for name in modules],
                        )
    db.executescript(DEDUPLICATE)
    expected = db.execute(RANKINGS).fetchall()
    total = db.execute("SELECT COUNT(*) FROM roster").fetchone()[0]
    covered = db.execute("SELECT COUNT(DISTINCT repo) FROM unique_files").fetchone()[0]
    db.close()
    with (data / "library_counts.csv").open(encoding="utf-8") as stream:
        csv_rows = [
            (r["library"], int(r["count"]), int(r["file_count"]), int(r["rank"]))
            for r in csv.DictReader(stream)
        ]
    dashboard = json.loads(
        (root / "docs/data/dashboard.json").read_text(encoding="utf-8")
    )
    stats = dashboard["stats"]
    if csv_rows != expected or list(map(tuple, dashboard["rows"])) != expected:
        raise ValueError("Import names, repository counts, file counts or ranks differ")
    if (stats["totalRepos"], stats["reposWithHits"], stats["historicalUnknown"]) != (
        total,
        covered,
        historical_unknown,
    ):
        raise ValueError("Repository denominators differ")
    print(f"SQLite verified {len(expected):,} import names and {total:,} repositories.")
    print(f"{covered:,} with hits, {historical_unknown:,} unknown outcomes.")
    print(*expected[:5], sep="\n")


if __name__ == "__main__":
    verify(ROOT)
