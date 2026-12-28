"""Select a public Python repository within a randomly chosen UTC push hour."""

import random
import time
from datetime import UTC, datetime, timedelta

from .github_utils import github


def sample_hour(now: datetime, rng: random.Random) -> datetime:
    current = now.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    return current - timedelta(hours=rng.randint(1, 10 * 365 * 24))


def candidate(hour: datetime, rng: random.Random) -> dict | None:
    """Draw within a search result. Hours and repositories have different weights."""
    start = hour.strftime("%Y-%m-%dT%H:00:00Z")
    end = hour.strftime("%Y-%m-%dT%H:59:59Z")
    query = (
        "is:public fork:false language:python stars:>=1 size:>=100 "
        f"pushed:{start}..{end}"
    )

    def search(page: int) -> dict:
        return github("search/repositories", q=query, per_page="100", page=str(page))

    result = search(1)
    count = result["total_count"]
    # GitHub exposes at most 1,000 results. Never sample a truncated ranking.
    if result["incomplete_results"] or not 0 < count <= 1000:
        return None
    page, offset = divmod(rng.randrange(count), 100)
    if page:
        time.sleep(3)
        result = search(page + 1)
    if (
        result["incomplete_results"]
        or result["total_count"] != count
        or len(result["items"]) <= offset
    ):
        return None
    item = result["items"][offset]
    if item["private"] or item["fork"] or item["language"] != "Python":
        return None
    return {
        "repo": item["full_name"],
        "repo_id": item["id"],
        "pushed_at": item["pushed_at"],
        "query": query,
        "matches": count,
        "position": page * 100 + offset,
    }
