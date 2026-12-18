"""Solver behaviour under many seating conditions."""

import random
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from solver import solve  # noqa: E402

FAST = 2.0  # seconds; small cases solve well within this


def G(gid, family="A", age="adult", wheelchair=False, name=None):
    return {"id": gid, "name": name or gid, "family": family, "age_group": age, "wheelchair": wheelchair}


def T(tid, cap=4, warmth="normal", accessible=False):
    return {"id": tid, "name": f"Table {tid}", "capacity": cap, "warmth": warmth, "accessible": accessible}


def check_valid(res, guests, tables):
    """Hard rules that must hold for every successful plan."""
    assert res["status"] == "ok", res
    a = res["assignment"]
    assert set(a) == {g["id"] for g in guests}, "every guest seated exactly once"
    caps = {t["id"]: t["capacity"] for t in tables}
    for tid, n in Counter(a.values()).items():
        assert tid in caps and n <= caps[tid], f"table {tid} over capacity"
    access = {t["id"] for t in tables if t.get("accessible")}
    for g in guests:
        if g.get("wheelchair"):
            assert a[g["id"]] in access


# ---------- basic placement ----------

def test_every_guest_seated_once_and_capacity_holds():
    guests = [G(f"g{i}", family=f"F{i // 3}") for i in range(12)]
    tables = [T("t1"), T("t2"), T("t3"), T("t4")]
    check_valid(solve(guests, tables, time_limit_s=FAST), guests, tables)


def test_exact_fit_uses_every_seat():
    guests = [G(f"g{i}", family=f"F{i}") for i in range(8)]
    tables = [T("t1"), T("t2")]
    res = solve(guests, tables, time_limit_s=FAST)
    check_valid(res, guests, tables)
    assert Counter(res["assignment"].values()) == {"t1": 4, "t2": 4}


def test_no_guests_gives_empty_plan():
    res = solve([], [T("t1")], time_limit_s=FAST)
    assert res["status"] == "ok" and res["assignment"] == {}


def test_no_tables_is_reported_not_crashed():
    res = solve([G("g1")], [], time_limit_s=FAST)
    assert res["status"] == "infeasible"
    assert any("seat" in p.lower() for p in res["problems"])


def test_zero_capacity_table_gets_nobody():
    guests = [G("g1"), G("g2")]
    tables = [T("t0", cap=0), T("t1", cap=4)]
    res = solve(guests, tables, time_limit_s=FAST)
    check_valid(res, guests, tables)
    assert "t0" not in res["assignment"].values()


def test_minimal_guest_fields_are_enough():
    guests = [{"id": "g1", "name": "A"}, {"id": "g2", "name": "B"}]
    res = solve(guests, [T("t1")], time_limit_s=FAST)
    check_valid(res, guests, [T("t1")])


# ---------- families ----------

def test_family_sits_together_when_it_fits():
    guests = [G(f"a{i}", "Sharma") for i in range(4)] + [G(f"b{i}", "Verma") for i in range(4)]
    tables = [T("t1"), T("t2"), T("t3")]
    a = solve(guests, tables, time_limit_s=FAST)["assignment"]
    assert len({a[f"a{i}"] for i in range(4)}) == 1
    assert len({a[f"b{i}"] for i in range(4)}) == 1


def test_family_bigger_than_largest_table_is_split_but_all_seated():
    guests = [G(f"g{i}", "Big") for i in range(10)]
    tables = [T("t1"), T("t2"), T("t3")]
    res = solve(guests, tables, time_limit_s=FAST)
    check_valid(res, guests, tables)
    assert len(set(res["assignment"].values())) == 3


def test_guest_without_family_is_own_group():
    guests = [G("g1", family=""), G("g2", family="")]
    res = solve(guests, [T("t1"), T("t2")], time_limit_s=FAST)
    check_valid(res, guests, [T("t1"), T("t2")])


def test_singles_are_not_left_alone_at_separate_tables():
    guests = [G(f"g{i}", family=f"solo{i}") for i in range(4)]
    tables = [T("t1"), T("t2"), T("t3"), T("t4")]
    a = solve(guests, tables, time_limit_s=FAST)["assignment"]
    assert len(set(a.values())) == 1


# ---------- elders and warmth ----------

def test_elders_get_the_warm_table():
    guests = [G("e1", "E", "elder"), G("e2", "E", "elder")] + [G(f"y{i}", "Y") for i in range(4)]
    tables = [T("warm", warmth="warm"), T("cold", warmth="draughty"), T("mid")]
    a = solve(guests, tables, time_limit_s=FAST)["assignment"]
    assert a["e1"] == a["e2"] == "warm"


def test_elders_avoid_draughty_when_other_seats_exist():
    guests = [G("e1", "E1", "elder"), G("e2", "E2", "elder")]
    tables = [T("cold", warmth="draughty"), T("mid")]
    a = solve(guests, tables, time_limit_s=FAST)["assignment"]
    assert "cold" not in a.values()


def test_elder_forced_to_draughty_gets_a_shawl_note():
    guests = [G("e1", "E", "elder")]
    res = solve(guests, [T("cold", warmth="draughty")], time_limit_s=FAST)
    assert any("shawl" in r for r in res["reasons"]["e1"])


def test_warm_reason_is_given():
    res = solve([G("e1", "E", "elder")], [T("warm", warmth="warm")], time_limit_s=FAST)
    assert any("warm table" in r for r in res["reasons"]["e1"])


# ---------- wheelchairs ----------

def test_wheelchair_user_at_accessible_table():
    guests = [G("w", "W", wheelchair=True)] + [G(f"g{i}", f"F{i}") for i in range(3)]
    tables = [T("t1"), T("t2", accessible=True)]
    res = solve(guests, tables, time_limit_s=FAST)
    check_valid(res, guests, tables)
    assert any("Wheelchair" in r for r in res["reasons"]["w"])


def test_wheelchair_user_pulls_family_to_accessible_table():
    guests = [G("w", "S", wheelchair=True), G("s1", "S"), G("s2", "S")]
    tables = [T("t1"), T("acc", accessible=True)]
    a = solve(guests, tables, time_limit_s=FAST)["assignment"]
    assert a["w"] == a["s1"] == a["s2"] == "acc"


def test_no_accessible_table_is_explained():
    res = solve([G("w", wheelchair=True)], [T("t1")], time_limit_s=FAST)
    assert res["status"] == "infeasible"
    assert "no accessible tables" in res["problems"][0]


def test_too_few_accessible_seats_is_explained():
    guests = [G(f"w{i}", f"F{i}", wheelchair=True) for i in range(3)]
    res = solve(guests, [T("acc", cap=2, accessible=True), T("t2")], time_limit_s=FAST)
    assert res["status"] == "infeasible"
    assert "only 2 seats at accessible tables" in res["problems"][0]


# ---------- capacity ----------

def test_too_many_guests_says_how_many_seats_to_add():
    guests = [G(f"g{i}", f"F{i}") for i in range(10)]
    res = solve(guests, [T("t1"), T("t2")], time_limit_s=FAST)
    assert res["status"] == "infeasible"
    assert "Add 2 more seats" in res["problems"][0]


# ---------- rules ----------

def test_apart_rule_across_families():
    guests = [G("raj", "R"), G("suresh", "S")]
    rules = [{"type": "apart", "guests": ["raj", "suresh"]}]
    a = solve(guests, [T("t1"), T("t2")], rules, time_limit_s=FAST)["assignment"]
    assert a["raj"] != a["suresh"]


def test_apart_rule_inside_one_family_keeps_rest_together():
    guests = [G("raj", "S"), G("suresh", "S"), G("s3", "S"), G("s4", "S")]
    rules = [{"type": "apart", "guests": ["raj", "suresh"]}]
    res = solve(guests, [T("t1"), T("t2")], rules, time_limit_s=FAST)
    a = res["assignment"]
    assert a["raj"] != a["suresh"]
    assert a["s3"] == a["s4"]


def test_apart_rule_with_three_people():
    guests = [G("a", "A"), G("b", "B"), G("c", "C")]
    rules = [{"type": "apart", "guests": ["a", "b", "c"]}]
    a = solve(guests, [T("t1"), T("t2"), T("t3")], rules, time_limit_s=FAST)["assignment"]
    assert len({a["a"], a["b"], a["c"]}) == 3


def test_together_rule_across_families():
    guests = [G("nani", "Iyer", "elder"), G("dadi", "Mehta", "elder"), G("x", "Iyer"), G("y", "Mehta")]
    rules = [{"type": "together", "guests": ["nani", "dadi"]}]
    res = solve(guests, [T("t1", cap=2), T("t2", cap=2), T("t3", cap=2)], rules, time_limit_s=FAST)
    assert res["assignment"]["nani"] == res["assignment"]["dadi"]
    assert any("Seated together" in r for r in res["reasons"]["nani"])


def test_together_group_too_big_for_any_table_is_infeasible():
    guests = [G(f"g{i}", f"F{i}") for i in range(5)]
    rules = [{"type": "together", "guests": [f"g{i}" for i in range(5)]}]
    res = solve(guests, [T("t1"), T("t2")], rules, time_limit_s=FAST)
    assert res["status"] == "infeasible"
    assert "together" in res["problems"][0]


def test_contradictory_rules_name_the_culprit():
    guests = [G("a", "A"), G("b", "B")]
    rules = [{"type": "apart", "guests": ["a", "b"]}, {"type": "together", "guests": ["a", "b"]}]
    res = solve(guests, [T("t1"), T("t2")], rules, time_limit_s=FAST)
    assert res["status"] == "infeasible"
    assert res["problems"]


def test_apart_impossible_with_one_table():
    guests = [G("a", "A"), G("b", "B")]
    rules = [{"type": "apart", "guests": ["a", "b"]}]
    res = solve(guests, [T("t1")], rules, time_limit_s=FAST)
    assert res["status"] == "infeasible"
    assert "apart: a, b" in res["problems"][0]


def test_rule_with_unknown_guest_is_ignored():
    guests = [G("a", "A"), G("b", "B")]
    rules = [{"type": "apart", "guests": ["a", "ghost"]}]
    res = solve(guests, [T("t1")], rules, time_limit_s=FAST)
    check_valid(res, guests, [T("t1")])


# ---------- late RSVPs / previous plan ----------

def test_same_input_with_previous_plan_moves_nobody():
    guests = [G(f"g{i}", f"F{i // 2}") for i in range(8)]
    tables = [T("t1"), T("t2"), T("t3")]
    first = solve(guests, tables, time_limit_s=FAST)
    again = solve(guests, tables, previous=first["assignment"], time_limit_s=FAST)
    assert again["moved"] == []


def test_late_guest_added_with_few_moves():
    guests = [G(f"g{i}", f"F{i // 2}") for i in range(8)]
    tables = [T("t1"), T("t2"), T("t3")]
    first = solve(guests, tables, time_limit_s=FAST)
    res = solve(guests + [G("late", "L")], tables, previous=first["assignment"], time_limit_s=FAST)
    check_valid(res, guests + [G("late", "L")], tables)
    assert len(res["moved"]) <= 2


def test_previous_plan_with_deleted_table_does_not_crash():
    guests = [G("g1", "A"), G("g2", "B")]
    res = solve(guests, [T("t1")], previous={"g1": "gone", "g2": "t1"}, time_limit_s=FAST)
    check_valid(res, guests, [T("t1")])


def test_previous_plan_with_removed_guest_is_ignored():
    guests = [G("g1", "A")]
    res = solve(guests, [T("t1")], previous={"g1": "t1", "old": "t1"}, time_limit_s=FAST)
    assert res["moved"] == []


# ---------- output shape ----------

def test_every_guest_gets_a_reason_and_score_is_int():
    guests = [G(f"g{i}", f"F{i}") for i in range(5)]
    res = solve(guests, [T("t1"), T("t2")], time_limit_s=FAST)
    assert set(res["reasons"]) == set(res["assignment"])
    assert all(res["reasons"][g] for g in res["reasons"])
    assert isinstance(res["score"], int)


# ---------- randomised weddings: hard rules always hold ----------

@pytest.mark.parametrize("seed", range(6))
def test_random_wedding_respects_every_hard_rule(seed):
    rnd = random.Random(seed)
    guests = []
    for f in range(rnd.randint(4, 10)):
        for k in range(rnd.randint(1, 6)):
            guests.append(G(f"f{f}g{k}", f"F{f}", rnd.choice(["elder", "adult", "adult", "child"]),
                            wheelchair=rnd.random() < 0.08))
    n_tables = len(guests) // 6 + 2
    tables = [T(f"t{i}", cap=8, warmth=rnd.choice(["warm", "normal", "draughty"]), accessible=i % 2 == 0)
              for i in range(n_tables)]
    a, b = rnd.sample(guests, 2)
    rules = [{"type": "apart", "guests": [a["id"], b["id"]]}]
    res = solve(guests, tables, rules, time_limit_s=FAST)
    check_valid(res, guests, tables)
    assert res["assignment"][a["id"]] != res["assignment"][b["id"]]


# ---------- rules that can never work are named instantly ----------

def test_together_group_too_big_is_named_with_sizes():
    guests = [G(f"g{i}", f"F{i}") for i in range(11)]
    rules = [{"type": "together", "guests": [f"g{i}" for i in range(11)]}]
    res = solve(guests, [T(f"t{i}", cap=10) for i in range(3)], rules, time_limit_s=FAST)
    assert res["status"] == "infeasible"
    assert "11 people at one table" in res["problems"][0] and "10 seats" in res["problems"][0]


def test_apart_inside_a_together_group_is_named():
    guests = [G("arjun", "A"), G("kabir", "K"), G("neha", "N")]
    rules = [{"type": "apart", "guests": ["arjun", "kabir"]},
             {"type": "together", "guests": ["arjun", "kabir", "neha"]}]
    res = solve(guests, [T("t1"), T("t2")], rules, time_limit_s=FAST)
    assert res["status"] == "infeasible"
    assert res["problems"][0] == ("arjun and kabir must be apart, but the rule 'together: arjun, kabir, neha' "
                                  "seats them together. Remove one of the two wishes.")


def test_clash_through_a_chain_of_together_rules():
    guests = [G(x, x) for x in "abc"]
    rules = [{"type": "together", "guests": ["a", "b"]}, {"type": "together", "guests": ["b", "c"]},
             {"type": "apart", "guests": ["a", "c"]}]
    res = solve(guests, [T("t1"), T("t2")], rules, time_limit_s=FAST)
    assert res["status"] == "infeasible" and "link them to the same table" in res["problems"][0]


def test_wheelchair_group_bigger_than_accessible_tables_is_named():
    guests = [G("w", "W", wheelchair=True)] + [G(f"g{i}", f"F{i}") for i in range(4)]
    rules = [{"type": "together", "guests": ["w", "g0", "g1", "g2", "g3"]}]
    tables = [T("acc", cap=3, accessible=True), T("big", cap=8)]
    res = solve(guests, tables, rules, time_limit_s=FAST)
    assert res["status"] == "infeasible" and "accessible table" in res["problems"][0]


def test_two_separate_problems_are_both_reported():
    guests = [G(f"g{i}", f"F{i}") for i in range(12)]
    rules = [{"type": "together", "guests": [f"g{i}" for i in range(11)]},
             {"type": "apart", "guests": ["g0", "g1"]}]
    res = solve(guests, [T(f"t{i}", cap=10) for i in range(3)], rules, time_limit_s=FAST)
    assert len(res["problems"]) == 2


# ---------- families split only when that is the only way ----------

def wheelchair_families():
    """Two families of 4, each with a wheelchair user, and one accessible table of 8."""
    guests = [G(f"a{i}", "A", wheelchair=i == 0) for i in range(4)] + \
             [G(f"b{i}", "B", wheelchair=i == 0) for i in range(4)]
    return guests, [T("acc", cap=8, accessible=True), T("t2", cap=8)]


def test_relatives_of_two_wheelchair_users_can_be_kept_apart():
    guests, tables = wheelchair_families()
    res = solve(guests, tables, [{"type": "apart", "guests": ["a1", "b1"]}], time_limit_s=FAST)
    check_valid(res, guests, tables)
    seat = res["assignment"]
    assert seat["a1"] != seat["b1"]
    assert sum(t != "acc" for t in seat.values()) == 1  # only one relative moves, not a family


def test_family_stays_whole_when_nothing_forces_a_split():
    guests, tables = wheelchair_families()
    res = solve(guests, tables, [], time_limit_s=FAST)
    assert set(res["assignment"].values()) == {"acc"}


def test_wheelchair_families_too_big_for_the_accessible_table():
    guests = [G(f"a{i}", "A", wheelchair=i == 0) for i in range(5)] + \
             [G(f"b{i}", "B", wheelchair=i == 0) for i in range(5)]
    tables = [T("acc", cap=6, accessible=True), T("t2", cap=6)]
    check_valid(solve(guests, tables, time_limit_s=FAST), guests, tables)


def test_exact_seats_split_a_family_if_needed():
    guests = [G(f"a{i}", "A") for i in range(5)] + [G(f"b{i}", "B") for i in range(5)]
    tables = [T("t1", cap=6), T("t2", cap=4)]
    check_valid(solve(guests, tables, time_limit_s=FAST), guests, tables)


def test_more_people_apart_than_tables_says_so():
    guests = [G(x, x) for x in "abc"]
    res = solve(guests, [T("t1"), T("t2")], [{"type": "apart", "guests": ["a", "b", "c"]}], time_limit_s=FAST)
    assert res["problems"] == ["The rule 'apart: a, b, c' needs 3 different tables, but there are only 2."]


def test_wheelchair_users_apart_with_one_accessible_table_says_so():
    guests, tables = wheelchair_families()
    res = solve(guests, tables, [{"type": "apart", "guests": ["a0", "b0"]}], time_limit_s=FAST)
    assert "wheelchair" in res["problems"][0] and "only 1 accessible" in res["problems"][0]
