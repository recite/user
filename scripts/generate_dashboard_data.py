"""Build all public outputs from one validated snapshot or check their contents."""

import argparse
import csv
import io
import json
import os
import tempfile
from pathlib import Path

from .count_libs import count_libraries

ROOT = Path(__file__).resolve().parents[1]
START = "<!-- rankings:start -->"
END = "<!-- rankings:end -->"


def ranked(rows: list[tuple[str, int, int]]) -> list[list]:
    result = []
    previous = None
    for position, (name, count, files) in enumerate(rows, 1):
        if count != previous:
            rank = position
        result.append([name, count, files, rank])
        previous = count
    return result


def readme(text: str, rows: list[list], stats: dict) -> str:
    if (
        text.count(START) != 1
        or text.count(END) != 1
        or text.index(END) < text.index(START)
    ):
        raise ValueError("Missing or repeated README markers")
    total = stats["totalRepos"]
    lines = [
        f'Latest scan date {stats["lastDate"]}. The denominator is {total:,} '
        f'distinct repositories. Of these, {stats["historicalUnknown"]:,} have '
        "no historical import records and an unknown scan outcome.",
        "",
        "| Rank | Import name | Repositories | Share of repositories | Files |",
        "|---:|:---|---:|---:|---:|",
    ]
    for name, n, files, rank in rows[:10]:
        lines.append(f"| {rank} | `{name}` | {n:,} | {n/total:.2%} | {files:,} |")
    return (
        text.split(START)[0]
        + START
        + "\n\n"
        + "\n".join(lines)
        + "\n\n"
        + END
        + text.split(END)[1]
    )


def outputs(root: Path) -> dict[Path, str]:
    counts, stats = count_libraries(root / "data")
    rows = ranked(counts)
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["library", "count", "file_count", "rank"])
    writer.writerows(rows)
    snapshot = json.dumps(
        {"stats": stats, "rows": rows}, separators=(",", ":"), ensure_ascii=False
    )
    source = root / "README.md"
    return {
        root / "data/library_counts.csv": stream.getvalue(),
        root / "docs/data/dashboard.json": snapshot + "\n",
        source: readme(source.read_text(encoding="utf-8"), rows, stats),
    }


def build(root: Path, check: bool) -> None:
    for path, text in outputs(root).items():
        if check:
            if path.read_bytes() != text.encode():
                raise ValueError(f"Regenerate {path} with make build")
        else:
            path.parent.mkdir(exist_ok=True, parents=True)
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as dest:
                dest.write(text.encode())
            os.chmod(dest.name, 0o644)
            os.replace(dest.name, path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    build(ROOT, parser.parse_args().check)
