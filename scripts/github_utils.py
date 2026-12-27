"""Read public metadata and files through the authenticated GitHub CLI."""

import json
import subprocess


def github(endpoint: str, **params: str) -> dict:
    command = ["gh", "api", "--method", "GET", endpoint]
    for key, value in params.items():
        command.extend(["-f", f"{key}={value}"])
    response = subprocess.run(command, capture_output=True, timeout=60, check=True)
    return json.loads(response.stdout)
