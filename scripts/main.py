"""Append one record per scan attempt to data/scans.jsonl.

Retry failed repositories once on the next monthly run. Never overwrite the
historical archive or count failed requests as successfully parsed files.
"""

import argparse
import json
import logging
import os
import random
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

from .analyze_imports import analyze_repo
from .count_libs import repo_key, roster, scans
from .find_repos import candidate, sample_hour


def collect(data: Path, count: int, max_files: int) -> None:
    if min(count, max_files) < 1:
        raise ValueError("Counts must be positive")
    log = data / "scans.jsonl"
    seen = roster(data / "processed_repos.txt")
    retries = {}
    for row in scans(log):
        key = repo_key(row["repo"])
        if row["status"] == "failed" and key not in seen:
            retries[key] = row["selection"]
        else:
            retries.pop(key, None)
        seen.add(key)

    rng = random.Random()
    attempted = 0
    deadline = time.monotonic() + 5 * 3600
    for _ in range(count * 3):
        if attempted == count or time.monotonic() >= deadline:
            break
        if retries:
            selection = retries.pop(next(iter(retries)))
        else:
            time.sleep(3)
            try:
                selection = candidate(sample_hour(datetime.now(UTC), rng), rng)
            except subprocess.SubprocessError:
                if not attempted:
                    raise
                logging.warning("Search interrupted. Saving completed attempts.")
                break
            if not selection or repo_key(selection["repo"]) in seen:
                continue
        key = repo_key(selection["repo"])
        seen.add(key)
        result = analyze_repo(key, max_files, rng)
        result["selection"] = selection
        with log.open("a", encoding="utf-8") as out:
            out.write(json.dumps(result) + "\n")
            out.flush()
            os.fsync(out.fileno())
        attempted += 1
        logging.info("%s %s (%d/%d)", key, result["status"], attempted, count)
    if not attempted:
        raise RuntimeError("No new repository scans")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--count", type=int, default=50)
    parser.add_argument("--max-files", type=int, default=5)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    collect(args.data, args.count, args.max_files)
