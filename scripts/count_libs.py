"""Count distinct repositories and files for each Python import name.

The historical roster and archive are immutable. Later scans carry their own
provenance and outcomes. Both feed the same counts and coverage totals.
"""

import json
import keyword
import re
import sys
import tarfile
from collections import Counter, defaultdict
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path


def repo_key(name: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", name) or any(
        part in (".", "..") for part in name.split("/")
    ):
        raise ValueError(f"Invalid repository name {name!r}")
    return name.casefold()


def roster(path: Path) -> set[str]:
    names = {
        repo_key(line.strip()) for line in path.read_text().splitlines() if line.strip()
    }
    if not names:
        raise ValueError("No historical repository names")
    return names


def scans(path: Path) -> Iterator[dict]:
    if path.exists():
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                row = json.loads(line)
                status = row["status"]
                files = row["imports"]
                if status not in {"complete", "partial", "failed", "no_python"}:
                    raise ValueError("Unknown scan outcome")
                if not isinstance(files, dict) or bool(files) != (
                    status in {"complete", "partial"}
                ):
                    raise ValueError("Scan outcome disagrees with parsed files")
                if not isinstance(row["errors"], dict) or bool(row["errors"]) != (
                    status in {"failed", "partial"}
                ):
                    raise ValueError("Scan outcome disagrees with errors")
                if files.keys() & row["errors"].keys():
                    raise ValueError("A parsed file cannot also have failed")
                if repo_key(row["repo"]) != repo_key(row["selection"]["repo"]):
                    raise ValueError("Selected and scanned repositories differ")
                if files:
                    if not row["revision"] or len(files) + len(row["errors"]) != min(
                        row["eligible_files"], row["max_files"]
                    ):
                        raise ValueError("Incomplete file sample")
                    if not all(path.endswith(".py") for path in files):
                        raise ValueError("Expected Python files")
                yield row


def legacy_records(path: Path) -> Iterator[dict]:
    with tarfile.open(path, "r:gz") as archive:
        (member,) = archive.getmembers()
        if not member.isfile() or member.name != "imports.jsonl":
            raise ValueError("Expected a single imports.jsonl file")
        with archive.extractfile(member) as stream:
            for line in stream:
                yield json.loads(line)


def count_libraries(data: Path) -> tuple[list[tuple[str, int, int]], dict]:
    historical = roster(data / "processed_repos.txt")
    processed = historical.copy()
    raw_hits = set()
    by_library = defaultdict(set)
    seen_files = set()
    files = Counter()
    audit = Counter()
    dates = set()

    def record(name: str, repo: str, path: str) -> None:
        if not isinstance(path, str) or not path:
            raise ValueError("Missing file path")
        if not name.isidentifier() or keyword.iskeyword(name):
            audit["invalidNames"] += 1
            return
        if name in sys.stdlib_module_names:
            audit["standardLibrary"] += 1
            return
        # An import repeated within a file or in a retried record counts once.
        key = (repo, path, name)
        if key in seen_files:
            audit["duplicateFiles"] += 1
            return
        seen_files.add(key)
        files[name] += 1
        by_library[name].add(repo)

    for row in legacy_records(data / "imports.jsonl.tar.gz"):
        repo = repo_key(row["repo"])
        if repo not in historical:
            raise ValueError(f"Import outside the historical roster: {repo}")
        raw_hits.add(repo)
        record(row["library"], repo, row["file_path"])
        dates.add(row["fetch_date"][:10])
        audit["historicalRows"] += 1

    if not raw_hits:
        raise ValueError("Empty import archive")
    for row in scans(data / "scans.jsonl"):
        key = repo_key(row["repo"])
        audit[row["status"]] += 1
        datetime.fromisoformat(row["fetch_date"])
        if row["status"] in ("failed", "no_python"):
            continue
        if key in processed:
            raise ValueError(f"Duplicate successful scan: {key}")
        dates.add(row["fetch_date"][:10])
        processed.add(key)
        for path, names in row["imports"].items():
            if not isinstance(names, list):
                raise ValueError("Expected import names for each parsed file")
            for name in names:
                record(name, key, path)

    for day in dates:
        datetime.strptime(day, "%Y-%m-%d")
    counts = sorted(
        [(name, len(repos), files[name]) for name, repos in by_library.items()],
        key=lambda row: (-row[1], row[0]),
    )
    if not counts:
        raise ValueError("No usable imports")
    with_hits = {repo for repos in by_library.values() for repo in repos}
    stats = {
        "totalRepos": len(processed),
        "reposWithHits": len(with_hits),
        "historicalRepos": len(historical),
        "historicalUnknown": len(historical - raw_hits),
        "repoImports": sum(row[1] for row in counts),
        "fileImports": sum(files.values()),
        "uniquePackages": len(counts),
        "firstDate": min(dates),
        "lastDate": max(dates),
        "audit": dict(sorted(audit.items())),
    }
    return counts, stats
