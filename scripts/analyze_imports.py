"""Parse a sample of tracked Python files without executing repository code."""

import ast
import base64
import random
import subprocess
import sys
from datetime import UTC, datetime

from .count_libs import repo_key
from .github_utils import github

MAX_BYTES = 1_000_000


def extract_imports(content: bytes | str) -> set[str]:
    """Keep absolute import roots once per file. Propagate parse failures."""
    modules = set()
    for node in ast.walk(ast.parse(content)):
        if isinstance(node, ast.Import):
            modules.update(alias.name.partition(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            modules.add(node.module.partition(".")[0])
    return modules - sys.stdlib_module_names


def analyze_repo(repo: str, max_files: int, rng: random.Random) -> dict:
    if max_files < 1:
        raise ValueError("At least one file must be requested")
    root = f"repos/{repo_key(repo)}/git"
    result = {
        "repo": repo,
        "fetch_date": datetime.now(UTC).isoformat(),
        "max_files": max_files,
        "status": "failed",
        "imports": {},
        "errors": {},
    }
    try:
        tree = github(f"{root}/trees/HEAD", recursive="1")
    except subprocess.SubprocessError:
        result["errors"]["tree"] = "request"
        return result
    result["revision"] = tree["sha"]
    if tree["truncated"]:
        result["errors"]["tree"] = "truncated"
        return result

    python = [
        item
        for item in tree["tree"]
        if item["mode"] in ("100644", "100755") and item["path"].endswith(".py")
    ]
    eligible = [item for item in python if item["size"] <= MAX_BYTES]
    result.update(python_files=len(python), eligible_files=len(eligible))
    if not python:
        result["status"] = "no_python"
        return result
    if not eligible:
        result["errors"]["files"] = "all_oversized"
        return result

    chosen = rng.sample(eligible, min(max_files, len(eligible)))
    for item in chosen:
        path = item["path"]
        try:
            blob = github(f'{root}/blobs/{item["sha"]}')
            if blob["encoding"] != "base64" or blob["sha"] != item["sha"]:
                raise ValueError("Unexpected Git blob")
            content = base64.b64decode("".join(blob["content"].split()), validate=True)
            if len(content) != item["size"]:
                raise ValueError("Incomplete Git blob")
            result["imports"][path] = sorted(extract_imports(content))
        except subprocess.SubprocessError:
            result["errors"][path] = "request"
        except (SyntaxError, ValueError, RecursionError):
            result["errors"][path] = "unreadable"
    if result["imports"]:
        result["status"] = "partial" if result["errors"] else "complete"
    return result
