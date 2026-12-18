"""Guest finder: a guest scans a QR code at the venue gate, types their name and sees their table.

Privacy: the finder stores only what a guest needs (names, table names, which tables are
warm or accessible). Ages, wheelchair needs, families and rules stay in the private plan,
and the finder only answers searches, a few matches at a time.
"""

from __future__ import annotations

import re

MAX_MATCHES = 5
MAX_TABLEMATES = 9
PLACEHOLDER = re.compile(r"\bguest \d+$", re.I)


def build(saved: dict, title: str) -> dict:
    """Reduce a saved plan to the public finder data."""
    tables = {t["id"]: t for t in saved.get("tables", [])}
    assignment = saved.get("plan", {}).get("assignment", {})
    seats = []
    for g in saved.get("guests", []):
        tid = assignment.get(g["id"])
        if tid in tables:
            seats.append([g["name"], tid])
    used = {tid for _, tid in seats}
    return {
        "title": (title or "").strip()[:80] or "Our wedding",
        "seats": seats,
        "tables": {tid: {"name": t.get("name", tid), "warm": t.get("warmth") == "warm",
                         "accessible": bool(t.get("accessible"))}
                   for tid, t in tables.items() if tid in used},
    }


def _norm(text: str) -> list[str]:
    return re.sub(r"[^a-z0-9\s]", " ", text.lower()).split()


def search(finder: dict, query: str) -> dict:
    """Find guests whose name contains every word of the query (as word starts)."""
    words = _norm(query)
    if not words or len("".join(words)) < 2:
        return {"title": finder["title"], "matches": [], "hint": "Type at least 2 letters of your name."}

    hits = []
    for name, tid in finder["seats"]:
        tokens = _norm(name)
        if all(any(t.startswith(w) for t in tokens) for w in words):
            exact = " ".join(tokens) == " ".join(words)
            hits.append((not exact, bool(PLACEHOLDER.search(name)), name, tid))
    hits.sort()

    matches = []
    for _, _, name, tid in hits[:MAX_MATCHES]:
        mates = [n for n, t in finder["seats"] if t == tid and n != name and not PLACEHOLDER.search(n)]
        table = finder["tables"][tid]
        matches.append({"name": name, "table": table["name"], "warm": table["warm"],
                        "accessible": table["accessible"], "tablemates": mates[:MAX_TABLEMATES]})
    result = {"title": finder["title"], "matches": matches}
    if len(hits) > MAX_MATCHES:
        result["hint"] = f"{len(hits)} guests match. Type your full name to narrow it down."
    elif not hits:
        result["hint"] = "No guest found with that name. Try your first name only, or ask the family at the gate."
    return result
