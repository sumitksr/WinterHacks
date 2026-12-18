"""The evaluator kit in try-it/: every list, table setting and rule in its guide must behave as promised.

Offline tests replay AI answers recorded from the live site (try_it_recorded.json) through the solver.
Live tests send the real files and sentences to the deployed API; they need SHAADI_LIVE_API.
"""

import base64
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend" / "src"))
from extract import parse_csv  # noqa: E402
from solver import solve  # noqa: E402

API = os.environ.get("SHAADI_LIVE_API", "").rstrip("/")
CASES = json.loads((ROOT / "try-it" / "cases.json").read_text(encoding="utf-8"))
RECORDED = json.loads((Path(__file__).parent / "try_it_recorded.json").read_text(encoding="utf-8"))
IDS = [f"test{c['id']}" for c in CASES]
FAILING = [pytest.param(c, i, id=f"test{c['id']}-fail{i + 1}") for c in CASES for i in range(5)]
live = pytest.mark.skipif(not API, reason="set SHAADI_LIVE_API to run live tests")
each_case = pytest.mark.parametrize("case", CASES, ids=IDS)


def venue(case):
    """The same tables the website builds from the 'Tables' step."""
    v = case["venue"]
    n = v["tables"]
    return [{"id": f"t{i + 1}", "name": f"Table {i + 1}", "capacity": v["seats_per_table"],
             "warmth": "warm" if i < v["warm_tables"] else "draughty" if i >= n - v["draughty_tables"] else "normal",
             "accessible": i % v["every_nth_accessible"] == 0} for i in range(n)]


def named(rules, guests):
    name = {g["id"]: g["name"] for g in guests}
    return {(r["type"], tuple(sorted(name[i] for i in r["guests"]))) for r in rules}


def expected(case):
    return {(r["type"], tuple(sorted(r["guests"]))) for p in case["passing"] for r in p["rules"]}


def check_plan(plan, case, guests, rules):
    seat, tables = plan["assignment"], {t["id"]: t for t in venue(case)}
    assert set(seat) == {g["id"] for g in guests}
    for t in tables.values():
        assert list(seat.values()).count(t["id"]) <= t["capacity"]
    for g in guests:
        assert not g["wheelchair"] or tables[seat[g["id"]]]["accessible"]
    for r in rules:
        used = {seat[i] for i in r["guests"]}
        assert len(used) == (1 if r["type"] == "together" else len(r["guests"])), r


# ---------- offline, on every push ----------

def test_guide_shows_every_file_and_rule():
    guide = (ROOT / "try-it" / "README.md").read_text(encoding="utf-8")
    for c in CASES:
        assert c["file"] in guide and (ROOT / "try-it" / c["file"]).exists()
        assert len(c["passing"]) == len(c["failing"]) == 5
        for r in c["passing"] + c["failing"]:
            assert r["text"] in guide


@pytest.mark.parametrize("case", [c for c in CASES if c["kind"] == "csv"], ids=["test4", "test5"])
def test_csv_head_count(case):
    assert len(parse_csv((ROOT / "try-it" / case["file"]).read_text(encoding="utf-8"))) == case["guests"]


@each_case
def test_five_passing_rules_give_a_valid_plan(case):
    rec = RECORDED[str(case["id"])]
    assert len(rec["guests"]) == case["guests"] and named(rec["passing"], rec["guests"]) == expected(case)
    plan = solve(rec["guests"], venue(case), rec["passing"], time_limit_s=3)
    assert plan["status"] == "ok", plan
    check_plan(plan, case, rec["guests"], rec["passing"])


@pytest.mark.parametrize("case,i", FAILING)
def test_each_failing_rule_is_refused_alone(case, i):
    rec = RECORDED[str(case["id"])]
    res = solve(rec["guests"], venue(case), rec["failing"][i], time_limit_s=3)
    assert res["status"] == "infeasible" and res["problems"]


# ---------- live: real file, real AI, real Lambda ----------

def post(path, body):
    req = urllib.request.Request(API + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


_guests = {}


def upload(case):
    if case["id"] not in _guests:
        raw = (ROOT / "try-it" / case["file"]).read_bytes()
        body = ({"text": raw.decode("utf-8")} if case["kind"] == "csv"
                else {"image_base64": base64.b64encode(raw).decode(), "image_type": "image/jpeg"})
        status, res = post("/extract", body)
        assert status == 200, res
        _guests[case["id"]] = res["guests"]
    return _guests[case["id"]]


@live
@each_case
def test_live_list_and_passing_rules(case):
    guests = upload(case)
    assert len(guests) == case["guests"]
    status, parsed = post("/rules", {"text": "\n".join(p["text"] for p in case["passing"]), "guests": guests})
    assert status == 200 and parsed["unmatched"] == [] and named(parsed["rules"], guests) == expected(case)
    status, plan = post("/solve", {"guests": guests, "tables": venue(case), "rules": parsed["rules"]})
    assert status == 200, plan
    check_plan(plan, case, guests, parsed["rules"])


@live
@pytest.mark.parametrize("case,i", FAILING)
def test_live_failing_rule(case, i):
    guests = upload(case)
    status, parsed = post("/rules", {"text": case["failing"][i]["text"], "guests": guests})
    assert status == 200 and parsed["unmatched"] == [] and parsed["rules"]
    status, res = post("/solve", {"guests": guests, "tables": venue(case), "rules": parsed["rules"]})
    assert status == 422 and res["problems"], res
