import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sample import make_wedding  # noqa: E402
from solver import solve  # noqa: E402


def small():
    guests = [
        {"id": "g1", "name": "Dadi", "family": "A", "age_group": "elder", "wheelchair": True},
        {"id": "g2", "name": "Raj", "family": "A", "age_group": "adult"},
        {"id": "g3", "name": "Suresh", "family": "B", "age_group": "adult"},
        {"id": "g4", "name": "Meera", "family": "B", "age_group": "adult"},
    ]
    tables = [
        {"id": "t1", "name": "Warm", "capacity": 3, "warmth": "warm", "accessible": True},
        {"id": "t2", "name": "Cold", "capacity": 3, "warmth": "draughty", "accessible": False},
    ]
    return guests, tables


def test_hard_rules_hold():
    guests, tables = small()
    rules = [{"type": "apart", "guests": ["g2", "g3"]}]
    r = solve(guests, tables, rules)
    assert r["status"] == "ok"
    a = r["assignment"]
    assert a["g1"] == "t1"  # wheelchair -> accessible
    assert a["g2"] != a["g3"]  # feud
    for t in tables:
        assert sum(1 for v in a.values() if v == t["id"]) <= t["capacity"]


def test_feud_inside_family_splits_it():
    guests, tables = small()
    r = solve(guests, tables, [{"type": "apart", "guests": ["g3", "g4"]}])
    assert r["status"] == "ok"
    assert r["assignment"]["g3"] != r["assignment"]["g4"]


def test_not_enough_seats_is_explained():
    guests, tables = small()
    r = solve(guests, tables[:1])
    assert r["status"] == "infeasible"
    assert "seats" in r["problems"][0]


def test_impossible_rule_is_named():
    guests, tables = small()
    rules = [{"type": "together", "guests": ["g1", "g3"]},
             {"type": "apart", "guests": ["g1", "g3"]}]
    r = solve(guests, tables, rules)
    assert r["status"] == "infeasible"
    assert any("Dadi" in p for p in r["problems"])


def test_400_guests_and_late_rsvp_moves_few():
    guests, tables, rules = make_wedding()
    t0 = time.time()
    first = solve(guests, tables, rules)
    assert first["status"] == "ok", first
    assert time.time() - t0 < 30
    a = first["assignment"]
    raj, suresh = rules[0]["guests"]
    assert a[raj] != a[suresh]
    wheel = {g["id"] for g in guests if g.get("wheelchair")}
    access = {t["id"] for t in tables if t["accessible"]}
    assert all(a[g] in access for g in wheel)

    late = [{"id": f"late{i}", "name": f"Late {i}", "family": "Kapoor late", "age_group": "adult"}
            for i in range(6)]
    second = solve(guests + late, tables, rules, previous=a)
    assert second["status"] == "ok", second
    assert len(second["moved"]) <= 20, len(second["moved"])


def test_messy_text_is_not_treated_as_csv():
    from extract import parse_csv
    assert parse_csv("mehmaan:\nSharma ji (Ramesh) + wife Sunita, unki maa\nNani") is None
    clean = parse_csv("name,family,age_group,wheelchair\nDadi,Sharma,elder,yes\nRohan,Sharma,adult,no")
    assert [g["wheelchair"] for g in clean] == [True, False]


def test_single_guests_are_not_left_alone():
    guests = [{"id": f"f{i}", "name": f"Fam {i}", "family": "Big", "age_group": "adult"} for i in range(4)]
    guests += [{"id": "raj", "name": "Raj Uncle", "family": "Raj"},
               {"id": "sur", "name": "Suresh Uncle", "family": "Suresh"},
               {"id": "mee", "name": "Meera", "family": "Meera"}]
    tables = [{"id": f"t{i}", "name": f"T{i}", "capacity": 6,
               "warmth": "draughty" if i >= 3 else "normal", "accessible": False} for i in range(6)]
    r = solve(guests, tables, [{"type": "apart", "guests": ["raj", "sur"]}])
    assert r["status"] == "ok"
    used = set(r["assignment"].values())
    assert len(used) == 2  # the feud needs 2 tables; no more
    assert used <= {"t0", "t1", "t2"}  # nobody by the door


def test_head_counts_become_real_seats():
    from extract import _expand

    def e(name, line, family="", heading="", relation="", age="adult"):
        return {"name": name, "family": family, "age_group": age, "wheelchair": False,
                "relation": relation, "line": line, "heading": heading}

    raw = [
        e("Anil Mehta", "Anil Mehta + wife Sunita", "Mehta", "Mehta family (ladkewale)"),
        e("Sunita", "Anil Mehta + wife Sunita", "", "Mehta family (ladkewale)"),
        e("Kapoor ji", "Kapoor ji - family of 3", "Mehta", "Mehta family (ladkewale)"),
        e("Lakshmi Iyer", "Lakshmi Iyer (Nani)", "Iyer", "Iyer side", "Nani", "elder"),
        e("Karthik", "Karthik + 1", "", "Iyer side"),
        e("Verma ji", "Verma ji - family of 4", "", "Sharma family:"),
        e("Zoya", "Arjun, Neha, Zoya, Kabir", "", "Friends"),
        e("Raj Uncle", "Raj Uncle", "", ""),
    ]
    g = _expand(raw)
    names = [x["name"] for x in g]
    assert names == ["Anil Mehta", "Sunita", "Kapoor ji", "Kapoor guest 1", "Kapoor guest 2",
                     "Lakshmi Iyer", "Karthik", "Karthik guest 1",
                     "Verma ji", "Verma guest 1", "Verma guest 2", "Verma guest 3", "Zoya", "Raj Uncle"]
    fam = {x["name"]: x["family"] for x in g}
    assert fam["Sunita"] == "Mehta"
    assert fam["Kapoor ji"] == fam["Kapoor guest 2"] == "Kapoor"  # own surname beats the heading
    assert fam["Karthik"] == fam["Karthik guest 1"] == "Iyer"
    assert fam["Verma guest 3"] == "Verma"
    assert fam["Zoya"] == "Zoya (own group)" and fam["Raj Uncle"] == "Raj Uncle (own group)"
    assert g[5]["relation"] == "Nani"
    assert _expand([e("Bua ji", "Bua ji")])[0]["age_group"] == "elder"
    assert _expand([e("Raj Uncle", "Raj Uncle", "Sharma", "Sharma family:")])[0]["family"] == "Raj Uncle (own group)"
    assert [x["id"] for x in g] == [f"g{i}" for i in range(1, len(g) + 1)]
