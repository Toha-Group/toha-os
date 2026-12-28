"""The times personal Zalo was not connected and did not bring the messages back afterwards: what was said in a group then
may be missing from its notes. The connection itself keeps that log (toha-zalo's sync log); nobody can say whether
anything was written meanwhile, so the owner is told "may be missing", never "is missing"."""
from __future__ import annotations

from typing import Callable

SHORTEST = 600.0            # a shorter cut is not worth the owner's time
SETTLED = 300.0             # after a reconnect Zalo needs a moment to send what was missed
OLDEST = 14 * 86400.0
RING_WITHIN = 86400.0       # an older one shows on the page only: a new install must not ring for last week
MOST = 10


def find(config: dict, outages: Callable[[str], list], now: float) -> list[dict]:
    """[{"account_id", "from", "to", "groups": [names]}] the owner has not ticked off, the latest first. Only groups that
    were on before the connection came back count."""
    accounts: dict[str, list[dict]] = {}
    for entry in (config.get("groups") or {}).values():
        if entry.get("enabled") and entry.get("channel") == "zalo_personal":
            accounts.setdefault(entry["account_id"], []).append(entry)
    out = []
    for account, groups in accounts.items():
        seen = float(((config.get("gaps") or {}).get(account) or {}).get("seen") or 0)
        for start, end in outages(account):
            if end - start < SHORTEST or end <= seen or not now - OLDEST <= end <= now - SETTLED:
                continue
            names = [g.get("name") or g["chat_id"] for g in groups if float(g.get("on_from") or 0) < end]
            if names:
                out.append({"account_id": account, "from": start, "to": end, "groups": names})
    return sorted(out, key=lambda x: -x["to"])[:MOST]
