"""Read-only check: can the free Groq keys take N more requests inside their rolling 24-hour window?

Each key has its own free daily request quota of 100 (recorded `request_limit` and a separate `remaining_requests` counter per
credential slot in the confirm-v1 feedback), and the root guard counts requests per key. Calls rotate over the key slots by the
number of accounted attempts. A campaign that starts without room is refused on its first call and, being single use, would be
closed. This check makes no provider call and writes nothing; run it before every live session.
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


def capacity(attempts: list[tuple[float, int | None]], now: float, calls: int, slots: tuple[int, ...],
             limit: int = PROVIDER_DAILY_REQUESTS) -> dict[str, Any]:
    """Pure arithmetic. `attempts` are (reserved_at, slot) of every accounted attempt (all projects); a missing slot counts
    against every key, like the guard. The next `calls` requests rotate over `slots` starting at the current attempt count."""
    if calls < 1 or not slots:
        raise ValueError("calls_and_slots_required")
    need = {slot: 0 for slot in slots}
    for index in range(calls):
        need[slots[(len(attempts) + index) % len(slots)]] += 1
    if max(need.values()) > limit:
        raise ValueError("calls_outside_daily_limit")
    per_key: dict[int, Any] = {}
    ready_at = 0.0
    for slot in slots:
        times = sorted(t for t, owner in attempts if t >= now - WINDOW_SECONDS and owner in (None, slot))
        short = len(times) + need[slot] - limit
        per_key[slot] = {"active": len(times), "needs": need[slot], "free_now": max(0, limit - len(times))}
        if short > 0:
            ready_at = max(ready_at, times[short - 1] + WINDOW_SECONDS)
    return {
        "calls_needed": calls, "daily_limit_per_key": limit, "keys": per_key, "ready": ready_at == 0.0,
        "ready_at_epoch": None if ready_at == 0.0 else ready_at,
    }


def read_attempts(lab: Path) -> tuple[list[tuple[float, int | None]], tuple[int, ...]]:
    sys.path.insert(0, str(lab / "scripts/harness"))
    from live_free_account import SharedAccount, numbered_key_slots

    policy = json.loads((lab / "shared/policies/groq-free-campaign.json").read_text(encoding="utf-8"))
    rows = SharedAccount(lab, policy)._history()
    return [(row["reserved_at"], row.get("slot")) for row in rows], tuple(slot for slot, _ in numbered_key_slots(lab))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--calls", type=int, required=True, help="requests the next session will make")
    parser.add_argument("--lab", type=Path, default=Path(__file__).resolve().parents[3])
    args = parser.parse_args(argv)
    now = time.time()
    attempts, slots = read_attempts(args.lab)
    result = capacity(attempts, now, args.calls, slots)
    if result["ready_at_epoch"] is not None:
        result["ready_at_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(result["ready_at_epoch"]))
        result["wait_hours"] = round((result["ready_at_epoch"] - now) / 3600, 2)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["ready"] else 3


if __name__ == "__main__":
    raise SystemExit(main())
