"""Read-only check: can the free Groq account take N more requests inside its rolling 24-hour window?

The provider's recorded free daily request limit is 100 (`request_limit` in the feedback of the confirm-v1 calls), below the
1000 the policy file allows. A campaign that starts without room is refused by the root guard on its first call and, being
single use, would be closed. This check makes no provider call and writes nothing; run it before every live session.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

PROVIDER_DAILY_REQUESTS = 100
WINDOW_SECONDS = 86400


def capacity(reserved_at: list[float], now: float, calls: int, limit: int = PROVIDER_DAILY_REQUESTS) -> dict[str, Any]:
    """Pure arithmetic over the reservation times of every accounted attempt (all projects)."""
    if calls < 1 or calls > limit:
        raise ValueError("calls_outside_daily_limit")
    active = sorted(t for t in reserved_at if t >= now - WINDOW_SECONDS)
    short = len(active) + calls - limit
    ready = short <= 0
    return {
        "calls_needed": calls, "daily_limit": limit, "active_in_window": len(active),
        "free_now": max(0, limit - len(active)), "ready": ready,
        # The window rolls: the request that must age out is the `short`-th oldest one in the window.
        "ready_at_epoch": None if ready else active[short - 1] + WINDOW_SECONDS,
    }


def read_reserved_at(lab: Path) -> list[float]:
    sys.path.insert(0, str(lab / "scripts/harness"))
    from live_free_account import SharedAccount

    policy = json.loads((lab / "shared/policies/groq-free-campaign.json").read_text(encoding="utf-8"))
    return [row["reserved_at"] for row in SharedAccount(lab, policy)._history()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--calls", type=int, required=True, help="requests the next session will make")
    parser.add_argument("--lab", type=Path, default=Path(__file__).resolve().parents[3])
    args = parser.parse_args(argv)
    now = time.time()
    result = capacity(read_reserved_at(args.lab), now, args.calls)
    if result["ready_at_epoch"] is not None:
        result["ready_at_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(result["ready_at_epoch"]))
        result["wait_hours"] = round((result["ready_at_epoch"] - now) / 3600, 2)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["ready"] else 3


if __name__ == "__main__":
    raise SystemExit(main())
