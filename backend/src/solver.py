"""Seating solver for Shaadi Seating Solver.

The AI never seats anyone. It only turns messy input into the structured data
below; this module does the seating with OR-Tools CP-SAT, so every hard rule
is guaranteed to hold.

Input
-----
guests: [{"id": "g1", "name": "Dadi", "family": "Sharma",
          "age_group": "elder" | "adult" | "child", "wheelchair": bool}]
tables: [{"id": "t1", "name": "Table 1", "capacity": 10,
          "warmth": "warm" | "normal" | "draughty", "accessible": bool}]
rules:  [{"type": "apart" | "together", "guests": ["g1", "g2", ...]}]
previous: {"g1": "t3", ...}   optional; the last plan, to keep changes small

Output
------
{"status": "ok", "assignment": {guest_id: table_id},
 "moved": [guest_id, ...], "reasons": {guest_id: [str, ...]}, "score": int}
or
{"status": "infeasible", "problems": [str, ...]}
"""

from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass, field

from ortools.sat.python import cp_model

# Soft-rule weights. Positive is good.
WARM_ELDER = 10
DRAUGHTY_ELDER = -15
FAMILY_SPLIT = -20
MOVED_GUEST = -8
LEFT_ALONE = -5
# Each table in use costs a little, so guests fill tables instead of sitting alone.
TABLE_USED = -6
# Anyone at a draughty table costs a little, so empty seats end up by the door.
DRAUGHTY_GUEST = -1

# Seat people one by one only when guests x tables is small enough to stay fast.
MAX_SPLIT_SIZE = 3000
# Lambda stops at 29 s, so stop looking for the guilty rule well before that.
DIAGNOSE_LIMIT_S = 9.0

WARMTH_SCORE = {"warm": WARM_ELDER, "normal": 0, "draughty": DRAUGHTY_ELDER}


@dataclass
class Unit:
    """A group of guests seated together: a family, or part of one."""

    id: int
    family: str
    guests: list[dict] = field(default_factory=list)

    @property
    def size(self) -> int:
        return len(self.guests)

    @property
    def needs_access(self) -> bool:
        return any(g.get("wheelchair") for g in self.guests)

    @property
    def elders(self) -> int:
        return sum(1 for g in self.guests if g.get("age_group") == "elder")


def _build_units(guests: list[dict], rules: list[dict], max_capacity: int, split: str = "") -> list[Unit]:
    """Group guests by family so the solver works with ~100 units, not 400 people.

    A guest who must sit apart from someone in their own family becomes a unit
    of their own. Families larger than the biggest table are split into chunks.

    `split` loosens families when whole ones do not fit: "named" frees guests in
    'apart' rules and wheelchair users, "all" frees everyone. Freed guests keep
    their family label, so the family-split penalty still pulls relatives together.
    """
    family_of = {g["id"]: g.get("family") or g["id"] for g in guests}
    loners: set[str] = set()
    for rule in rules:
        if rule.get("type") != "apart":
            continue
        ids = rule.get("guests", [])
        for a in ids:
            for b in ids:
                if a != b and family_of.get(a) == family_of.get(b):
                    loners.add(a)

    # A 'together' rule across families ties those guests, not their whole families:
    # they get their own unit, and the family-split penalty still pulls relatives near.
    linked: set[str] = set()
    for rule in rules:
        ids = rule.get("guests", [])
        if rule.get("type") == "together" and len({family_of.get(g) for g in ids}) > 1:
            linked.update(g for g in ids if g not in loners)

    freed: set[str] = set()
    if split == "all":
        freed = set(family_of)
    elif split == "named":
        freed = {g["id"] for g in guests if g.get("wheelchair")}
        freed.update(g for r in rules if r.get("type") == "apart" for g in r.get("guests", []))

    groups: dict[str, tuple[str, list[dict]]] = {}
    for g in guests:
        gid, fam = g["id"], family_of[g["id"]]
        if gid in loners:
            key, label = f"__solo__{gid}", f"__solo__{gid}"
        elif gid in linked or gid in freed:
            key, label = f"__tie__{gid}", fam
        else:
            key, label = fam, fam
        groups.setdefault(key, (label, []))[1].append(g)

    units: list[Unit] = []
    for family, members in groups.values():
        for start in range(0, len(members), max_capacity):
            units.append(Unit(len(units), family, members[start:start + max_capacity]))
    return units


def _precheck(guests, tables) -> list[str]:
    """Explain obvious impossibilities in plain words before solving."""
    problems = []
    seats = sum(t["capacity"] for t in tables)
    if len(guests) > seats:
        problems.append(f"{len(guests)} guests but only {seats} seats. Add {len(guests) - seats} more seats.")
    wheelchairs = sum(1 for g in guests if g.get("wheelchair"))
    access_seats = sum(t["capacity"] for t in tables if t.get("accessible"))
    if wheelchairs and not any(t.get("accessible") for t in tables):
        problems.append(f"{wheelchairs} wheelchair users but no accessible tables.")
    elif wheelchairs > access_seats:
        problems.append(f"{wheelchairs} wheelchair users but only {access_seats} seats at accessible tables.")
    return problems


def _rule_conflicts(guests, tables, rules) -> list[str]:
    """Spot rules that can never work, instantly and by name, before solving.

    'Together' rules chain into groups (A with B, B with C -> A, B, C at one table).
    A group bigger than any table, or an 'apart' rule inside a group, can't be met.
    """
    if not tables:
        return []
    name = {g["id"]: g["name"] for g in guests}
    wheel = {g["id"] for g in guests if g.get("wheelchair")}
    parent: dict[str, str] = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    together = [r for r in rules if r.get("type") == "together" and len(r.get("guests", [])) > 1]
    for r in together:
        for a, b in zip(r["guests"], r["guests"][1:]):
            parent[find(a)] = find(b)

    def people(ids):
        names = [name[g] for g in ids]
        return ", ".join(names) if len(names) <= 5 else f"{', '.join(names[:4])} and {len(names) - 4} more"

    def label(r):
        return f"'{r['type']}: {people(r['guests'])}'"

    groups: dict[str, list[str]] = defaultdict(list)
    for r in together:
        for g in r["guests"]:
            if g not in groups[find(g)]:
                groups[find(g)].append(g)

    problems = []
    biggest = max(t["capacity"] for t in tables)
    access = [t["capacity"] for t in tables if t.get("accessible")]
    for r in together:  # one wish that is too big on its own
        if len(set(r["guests"])) > biggest:
            problems.append(f"The rule {label(r)} puts {len(set(r['guests']))} people at one table, but the "
                            f"biggest table has {biggest} seats. Remove some names or make tables bigger.")
    flagged = {find(r["guests"][0]) for r in together if len(set(r["guests"])) > biggest}
    for root, members in groups.items():
        if root in flagged:
            continue
        if len(members) > biggest:
            problems.append(f"Your 'together' wishes link {len(members)} people ({people(members)}) to one "
                            f"table, but the biggest table has {biggest} seats.")
        elif set(members) & wheel and access and len(members) > max(access):
            problems.append(f"Your 'together' wishes link {len(members)} people ({people(members)}) to a "
                            f"wheelchair user, but accessible tables have only {max(access)} seats.")
    access_tables = len(access)
    for r in rules:  # apart wishes that need more tables than exist, or contradict 'together' wishes
        if r.get("type") != "apart":
            continue
        apart = set(r["guests"])
        if len(apart) > len(tables):
            problems.append(f"The rule {label(r)} needs {len(apart)} different tables, but there are only {len(tables)}.")
        elif access_tables and len(apart & wheel) > access_tables:
            who = people([g for g in dict.fromkeys(r["guests"]) if g in wheel])
            problems.append(f"The rule {label(r)} cannot be met: {who} use wheelchairs, but there "
                            f"{'is' if access_tables == 1 else 'are'} only {access_tables} accessible "
                            f"table{'' if access_tables == 1 else 's'}.")
        ids = [g for g in r["guests"] if g in parent]
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                if find(a) != find(b):
                    continue
                direct = [x for x in together if a in x["guests"] and b in x["guests"]]
                why = (f"the rule {label(direct[0])} seats them together" if direct
                       else "your 'together' wishes link them to the same table")
                problems.append(f"{name[a]} and {name[b]} must be apart, but {why}. Remove one of the two wishes.")
    return problems


def solve(guests: list[dict], tables: list[dict], rules: list[dict] | None = None,
          previous: dict[str, str] | None = None, time_limit_s: float = 8.0,
          diagnose: bool = True) -> dict:
    rules = rules or []
    previous = previous or {}
    guest_ids = {g["id"] for g in guests}
    table_ids = {t["id"] for t in tables}
    rules = [r for r in rules if all(gid in guest_ids for gid in r.get("guests", []))]

    problems = _precheck(guests, tables) or _rule_conflicts(guests, tables, rules)
    if problems:
        return {"status": "infeasible", "problems": problems}

    max_cap = max(t["capacity"] for t in tables)

    # Two steps: a quick solve for warmth, families and rules, then an improvement
    # pass that also prefers fuller tables, starting from the quick answer.
    quick_limit = min(3.0, time_limit_s / 3)
    # Families start whole. If that cannot work, let a few people sit away from their
    # family, and for small weddings anyone, before saying that no plan exists.
    levels = ["", "named"] + (["all"] if len(guests) * len(tables) <= MAX_SPLIT_SIZE else [])
    for split in levels:
        units = _build_units(guests, rules, max_cap, split)
        unit_of = {g["id"]: u.id for u in units for g in u.guests}
        status, placed, score = _solve_model(units, tables, rules, unit_of, previous, table_ids,
                                             packing=False, time_limit_s=quick_limit)
        if placed is not None:
            break
    if placed is not None:
        status2, placed2, score2 = _solve_model(units, tables, rules, unit_of, previous, table_ids,
                                                packing=True, time_limit_s=time_limit_s - quick_limit,
                                                hint=placed)
        if placed2 is not None:
            status, placed, score = status2, placed2, score2

    if placed is None:
        problems = _diagnose(guests, tables, rules) if diagnose else ["No valid plan."]
        return {"status": "infeasible", "problems": problems}

    table_by_id = {t["id"]: t for t in tables}
    name = {g["id"]: g["name"] for g in guests}
    assignment = {}
    for u in units:
        for g in u.guests:
            assignment[g["id"]] = placed[u.id]

    reasons = _explain(guests, table_by_id, assignment, rules, previous, name)
    moved = [gid for gid, tid in assignment.items() if gid in previous and previous[gid] != tid]
    return {
        "status": "ok",
        "optimal": status == cp_model.OPTIMAL,
        "assignment": assignment,
        "moved": moved,
        "reasons": reasons,
        "score": score,
    }



def _solve_model(units, tables, rules, unit_of, previous, table_ids, packing, time_limit_s, hint=None):
    """Build and solve the CP-SAT model. Returns (status, {unit_id: table_id}, score)."""
    model = cp_model.CpModel()
    x = {(u.id, t["id"]): model.NewBoolVar(f"x_{u.id}_{t['id']}") for u in units for t in tables}

    # Hard rule: every unit gets exactly one table.
    for u in units:
        model.AddExactlyOne(x[u.id, t["id"]] for t in tables)

    # Hard rule: tables are not over capacity.
    for t in tables:
        model.Add(sum(u.size * x[u.id, t["id"]] for u in units) <= t["capacity"])

    # Hard rule: wheelchair users only at accessible tables.
    for u in units:
        if u.needs_access:
            for t in tables:
                if not t.get("accessible"):
                    model.Add(x[u.id, t["id"]] == 0)

    # Hard rules from the user: apart / together.
    for rule in rules:
        ids = rule["guests"]
        rule_units = sorted({unit_of[g] for g in ids})
        if rule["type"] == "apart":
            for t in tables:
                model.AddAtMostOne(x[uid, t["id"]] for uid in rule_units)
        elif rule["type"] == "together":
            for a, b in zip(rule_units, rule_units[1:]):
                for t in tables:
                    model.Add(x[a, t["id"]] == x[b, t["id"]])

    objective = []

    # Soft rule: elders at warm tables, away from draughts.
    for u in units:
        if u.elders:
            for t in tables:
                objective.append(u.elders * WARMTH_SCORE.get(t.get("warmth", "normal"), 0) * x[u.id, t["id"]])

    # Soft rule: fewer, fuller tables, so nobody is left alone at an empty table.
    used = {}
    for t in (tables if packing else []):
        used[t["id"]] = model.NewBoolVar(f"used_{t['id']}")
        for u in units:
            model.AddImplication(x[u.id, t["id"]], used[t["id"]])
        objective.append(TABLE_USED * used[t["id"]])

    # Identical tables are interchangeable, so fill them in order. This removes
    # equivalent plans and lets the solver prove the best one quickly. Skipped
    # when replanning, where keeping old seats matters more than table order.
    if packing and not previous and not hint:
        kinds: dict[tuple, list[str]] = defaultdict(list)
        for t in tables:
            kinds[(t["capacity"], t.get("warmth"), bool(t.get("accessible")))].append(t["id"])
        for ids in kinds.values():
            for a, b in zip(ids, ids[1:]):
                model.AddImplication(used[b], used[a])
                model.Add(sum(u.size * x[u.id, a] for u in units)
                          >= sum(u.size * x[u.id, b] for u in units))

    # Soft rule: keep everyone out of the draught when there is room elsewhere.
    for t in tables:
        if t.get("warmth") == "draughty":
            objective.append(DRAUGHTY_GUEST * sum(u.size * x[u.id, t["id"]] for u in units))

    # Soft rule: parts of a split family sit with its biggest part when they can.
    # Leaving an elder or a wheelchair user away from the family costs more.
    chunks: dict[str, list[Unit]] = defaultdict(list)
    for u in units:
        if not u.family.startswith("__solo__"):
            chunks[u.family].append(u)
    for fam_units in chunks.values():
        a = max(fam_units, key=lambda u: u.size)
        for b in fam_units:
            if b is a:
                continue
            cost = FAMILY_SPLIT // 2 + (LEFT_ALONE if b.needs_access or b.elders else 0)
            for t in tables:
                differ = model.NewBoolVar("")
                model.Add(x[a.id, t["id"]] != x[b.id, t["id"]]).OnlyEnforceIf(differ)
                model.Add(x[a.id, t["id"]] == x[b.id, t["id"]]).OnlyEnforceIf(differ.Not())
                objective.append(cost * differ)

    # Soft rule: keep people where the last plan put them (late RSVPs).
    for u in units:
        for g in u.guests:
            prev = previous.get(g["id"])
            if prev in table_ids:
                # Losing the old seat costs MOVED_GUEST.
                objective.append(-MOVED_GUEST * x[u.id, prev])

    model.Maximize(sum(objective))
    if hint:
        for u in units:
            for t in tables:
                model.AddHint(x[u.id, t["id"]], hint[u.id] == t["id"])

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_s
    solver.parameters.num_workers = 8
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return status, None, 0
    placed = {u.id: next(t["id"] for t in tables if solver.Value(x[u.id, t["id"]])) for u in units}
    return status, placed, int(solver.ObjectiveValue())


def _diagnose(guests, tables, rules) -> list[str]:
    """Find which user rules make the plan impossible by dropping them one at a time."""
    culprits = []
    start = time.monotonic()
    for i, rule in enumerate(rules):
        if time.monotonic() - start > DIAGNOSE_LIMIT_S:
            break
        rest = rules[:i] + rules[i + 1:]
        if solve(guests, tables, rest, time_limit_s=2.0, diagnose=False)["status"] == "ok":
            names = {g["id"]: g["name"] for g in guests}
            who = ", ".join(names[g] for g in rule["guests"])
            culprits.append(f"The rule '{rule['type']}: {who}' cannot be met with these tables.")
    return culprits or ["No single rule is to blame: several rules clash together, or with the table sizes. "
                        "Remove rules one at a time to find the clash, or add tables."]


def _explain(guests, table_by_id, assignment, rules, previous, name) -> dict[str, list[str]]:
    """Plain-language reasons for each guest's seat, for the 'why here?' popup."""
    reasons: dict[str, list[str]] = {}
    tablemates = defaultdict(list)
    for gid, tid in assignment.items():
        tablemates[tid].append(gid)
    family_of = {g["id"]: g.get("family") for g in guests}

    for g in guests:
        gid, tid = g["id"], assignment[g["id"]]
        t = table_by_id[tid]
        why = []
        if g.get("age_group") == "elder":
            if t.get("warmth") == "warm":
                why.append("Elder guest, placed at a warm table near a heater.")
            elif t.get("warmth") == "draughty":
                why.append("Elder guest at a draughty table: warmer tables were full. Consider a shawl or heater.")
        if g.get("wheelchair"):
            why.append("Wheelchair user, placed at an accessible table.")
        fam = [m for m in tablemates[tid] if m != gid and family_of.get(m) == family_of.get(gid)]
        if fam:
            why.append(f"Sitting with family: {', '.join(name[m] for m in fam[:4])}"
                       + (" and others." if len(fam) > 4 else "."))
        for rule in rules:
            if gid in rule["guests"] and rule["type"] == "apart":
                others = [name[o] for o in rule["guests"] if o != gid]
                why.append(f"Kept at a different table from {', '.join(others)}.")
            if gid in rule["guests"] and rule["type"] == "together":
                others = [name[o] for o in rule["guests"] if o != gid]
                why.append(f"Seated together with {', '.join(others)}, as requested.")
        if gid in previous:
            if previous[gid] == tid:
                why.append("Kept in the same seat as the previous plan.")
            else:
                why.append(f"Moved from {table_by_id.get(previous[gid], {}).get('name', previous[gid])} to make room.")
        reasons[gid] = why or ["Placed where there was space."]
    return reasons
