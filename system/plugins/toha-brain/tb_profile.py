"""The profile of one group chat: what the group is for, who holds which role, and what only the owner can answer.

It comes with every distilled batch (no extra AI call) and follows the rule of every other note: nothing without the
messages that show it, and it goes when they are recalled. People are named to the AI by a code (P1, P2...), so it cannot
invent one. What the owner says about a group ranks above all of it and is kept with the chat itself
(`conversations.taught_rules`), where the bot in that group reads it too.

The idea of a group profile with guessed roles and questions for the owner comes from Lucas Zalo Agent (MIT), written anew.
"""
from __future__ import annotations

from tb_text import norm_key, redact

KINDS = ("internal", "customers", "partners", "class", "family", "other")
MAX_PEOPLE = 60
MAX_ASK = 3

PROMPT_RULES = """
The group profile helps a new assistant talk to the right person about the right thing:
- "group": what this group is for, in 1-2 sentences, and its "kind", one of internal, customers, partners, class, family, other. Leave "about" empty when "Known profile" already says it right.
- "people": the job or role of a person in this group, by the code listed in "People". "sure" is false when you infer it. Do not repeat the known ones. Never write about health, private life or money troubles, and never judge a person.
- "ask_owner": at most 3 questions only the owner can answer, about what the group is for, who holds which role or who decides. Not about progress of work. Empty when known.
- "The owner says" is true and ranks above the messages and the known profile."""

PROMPT_FORM = (',"group":{"kind":"","about":"","source":[1]},"people":[{"who":"P1","role":"","sure":true,"source":[1]}],'
               '"ask_owner":[{"text":"","source":[1]}]}')


def codes(group: dict, messages: list[dict]) -> dict[str, dict]:
    """{"P1": {"id", "name"}} for everyone who wrote in this batch, then the people the profile already knows."""
    people: dict[str, str] = {}
    for msg in messages:
        pid = str(msg.get("sender_id") or "")
        if pid and not msg.get("by_bot"):
            people[pid] = str(msg.get("sender") or people.get(pid) or "")
    for pid, row in ((group.get("profile") or {}).get("people") or {}).items():
        people.setdefault(pid, str(row.get("name") or ""))
    return {f"P{n}": {"id": pid, "name": redact(name)[:80]} for n, (pid, name) in enumerate(people.items(), 1) if n <= MAX_PEOPLE}


def known(group: dict, who: dict[str, dict]) -> dict:
    """The profile as the prompt shows it."""
    p = group.get("profile") or {}
    code_of = {row["id"]: code for code, row in who.items()}
    return {"kind": p.get("kind") or "", "about": p.get("about") or "",
            "people": [{"who": code_of[pid], "role": row["role"], "sure": row["sure"]}
                       for pid, row in (p.get("people") or {}).items() if pid in code_of]}


def parse(data: dict, who: dict[str, dict], text, refs) -> dict:
    """The profile part of an answer, {} when it holds nothing usable. An extra to the notes: a bad line is left out and
    never makes the whole answer count as bad. `text(value, max)` and `refs(value)` are the cleaners of tb_distill."""
    def rows(key: str) -> list[dict]:
        value = data.get(key)
        return [x for x in value[:MAX_PEOPLE] if isinstance(x, dict)] if isinstance(value, list) else []

    out: dict = {}
    about = data.get("group")
    if isinstance(about, dict) and refs(about.get("source")):
        row = {"kind": about.get("kind") if about.get("kind") in KINDS else "", "about": text(about.get("about"), 400),
               "refs": refs(about.get("source"))}
        if row["kind"] or row["about"]:
            out["group"] = row
    people = [{"id": who[p["who"]]["id"], "name": who[p["who"]]["name"], "role": text(p.get("role"), 100),
               "sure": p.get("sure") is True, "refs": refs(p.get("source"))}
              for p in rows("people") if isinstance(p.get("who"), str) and p["who"] in who]
    people = [p for p in people if p["role"] and p["refs"]]
    if people:
        out["people"] = people
    if isinstance(data.get("ask_owner"), list):      # an empty list is an answer too: nothing left to ask
        ask = [{"text": text(q.get("text"), 250), "refs": refs(q.get("source"))} for q in rows("ask_owner")]
        out["ask"] = [q for q in ask if q["text"] and q["refs"]][:MAX_ASK]
    return out


def strip(result: dict, hit: set[int]) -> None:
    """Drop from a saved answer what rests on the messages numbered `hit`."""
    p = result.get("profile") or {}
    if hit.intersection((p.get("group") or {}).get("refs") or []):
        del p["group"]
    for key in ("people", "ask"):
        if key in p:
            p[key] = [row for row in p[key] if not hit.intersection(row["refs"])]


def merge(group: dict, new: dict, ids_of, links_of) -> bool:
    """Put a parsed answer into the group's profile. `ids_of(refs)` gives the archive ids, `links_of(refs)` the source
    links. True when something changed. A guess never replaces a role somebody stated."""
    if not new:
        return False
    before = repr(group.get("profile"))
    p = group.setdefault("profile", {})
    about = new.get("group")
    if about:
        if about["kind"]:
            p["kind"], p["kind_ids"] = about["kind"], ids_of(about["refs"])
        if about["about"]:
            p.update(about=about["about"], about_ids=ids_of(about["refs"]), about_links=links_of(about["refs"]))
    people = p.setdefault("people", {})
    for row in new.get("people") or []:
        old = people.get(row["id"])
        if old and old["sure"] and not row["sure"]:
            continue
        if old and norm_key(old["role"]) == norm_key(row["role"]) and old["sure"] == row["sure"]:
            old["name"] = row["name"]
            continue
        people[row["id"]] = {"name": row["name"], "role": row["role"], "sure": row["sure"],
                             "ids": ids_of(row["refs"]), "links": links_of(row["refs"])}
    for pid in list(people)[:-MAX_PEOPLE]:
        del people[pid]
    if "ask" in new:
        p["ask"] = [{"text": q["text"], "ids": ids_of(q["refs"])} for q in new["ask"]]
    return repr(p) != before


def forget(group: dict, ids: set[str]) -> bool:
    """Take out what rests on the archive ids `ids` (recalled or edited messages). True when something went."""
    p = group.get("profile") or {}
    before = repr(p)
    if ids.intersection(p.get("about_ids") or []):
        for key in ("about", "about_ids", "about_links"):
            p.pop(key, None)
    if ids.intersection(p.get("kind_ids") or []):
        p.pop("kind", None), p.pop("kind_ids", None)
    if p.get("people"):
        p["people"] = {pid: row for pid, row in p["people"].items() if not ids.intersection(row["ids"])}
    if p.get("ask"):
        p["ask"] = [q for q in p["ask"] if not ids.intersection(q["ids"])]
    return repr(p) != before


def for_bot(group: dict) -> str:
    """The profile as the bot in that very group gets it: facts only, no questions for the owner."""
    p = group.get("profile") or {}
    lines = [f"What this group is for: {p['about']}"] if p.get("about") else []
    if p.get("kind"):
        lines.append(f"Kind of group: {p['kind']}")
    lines += [f"- {row['name']}: {row['role']}{'' if row['sure'] else ' (a guess)'}" for row in (p.get("people") or {}).values()]
    return "\n".join(lines)
