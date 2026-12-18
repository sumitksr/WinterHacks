"""End-to-end checks against the deployed API: photo -> guests -> rules -> seating.

These call the real OpenAI model through the live Lambda, so they are skipped
unless SHAADI_LIVE_API is set:

    SHAADI_LIVE_API=https://sgajrm0gf6.execute-api.ap-south-1.amazonaws.com pytest tests/test_live_photos.py
"""

import base64
import json
import os
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

import pytest

API = os.environ.get("SHAADI_LIVE_API", "").rstrip("/")
SAMPLE = Path(__file__).resolve().parents[2] / "sample"

pytestmark = pytest.mark.skipif(not API, reason="set SHAADI_LIVE_API to run live tests")


def post(path, body):
    req = urllib.request.Request(API + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def read_photo(name):
    b64 = base64.b64encode((SAMPLE / name).read_bytes()).decode()
    status, body = post("/extract", {"image_base64": b64, "image_type": "image/jpeg"})
    assert status == 200, body
    return body["guests"]


def by_name(guests):
    return {g["name"]: g for g in guests}


def rules_for(text, guests):
    status, body = post("/rules", {"text": text, "guests": guests})
    assert status == 200, body
    names = {g["id"]: g["name"] for g in guests}
    return body, [(r["type"], sorted(names[i] for i in r["guests"])) for r in body["rules"]]


TABLES = [{"id": f"t{i}", "name": f"Table {i}", "capacity": 8,
           "warmth": "warm" if i <= 2 else ("draughty" if i == 5 else "normal"),
           "accessible": i % 2 == 1} for i in range(1, 6)]


@pytest.fixture(scope="module")
def priya():
    return read_photo("priya-guest-list.jpg")


@pytest.fixture(scope="module")
def sharma():
    return read_photo("handwritten-list.jpg")


# ---------- priya-guest-list.jpg (notebook page, Hinglish notes) ----------

def test_priya_head_count(priya):
    assert len(priya) == 18


def test_priya_families(priya):
    fam = Counter(g["family"] for g in priya)
    assert fam["Mehta"] == 4 and fam["Kapoor"] == 3 and fam["Iyer"] == 5


def test_priya_family_of_3_is_three_seats(priya):
    assert sum(g["family"] == "Kapoor" for g in priya) == 3
    assert "Kapoor ji" in by_name(priya)


def test_priya_plus_one_gets_a_seat_in_same_family(priya):
    g = by_name(priya)
    assert g["Karthik guest 1"]["family"] == g["Karthik"]["family"] == "Iyer"


def test_priya_relation_words_kept(priya):
    g = by_name(priya)
    assert g["Lakshmi Iyer"]["relation"] == "Nani"
    assert g["Kamla Mehta"]["relation"] == "Dadi"


def test_priya_elders_and_wheelchair(priya):
    g = by_name(priya)
    assert {n for n, x in g.items() if x["age_group"] == "elder"} >= {"Ramesh Mehta", "Kamla Mehta", "Lakshmi Iyer"}
    assert [n for n, x in g.items() if x["wheelchair"]] == ["Ritu aunty"]


def test_priya_friends_are_adults_in_own_groups(priya):
    g = by_name(priya)
    for n in ["Arjun", "Neha", "Zoya", "Kabir"]:
        assert g[n]["age_group"] == "adult" and g[n]["family"] == f"{n} (own group)"


def test_priya_note_rules_from_the_photo(priya):
    body, rules = rules_for("Anil & Kapoor ji ko alag rakhna. Nani aur Dadi saath baithengi", priya)
    assert ("apart", ["Anil Mehta", "Kapoor ji"]) in rules
    assert ("together", ["Kamla Mehta", "Lakshmi Iyer"]) in rules
    assert body["unmatched"] == []


def test_priya_full_plan_obeys_the_rules(priya):
    body, _ = rules_for("Anil & Kapoor ji ko alag rakhna. Nani aur Dadi saath baithengi", priya)
    status, plan = post("/solve", {"guests": priya, "tables": TABLES, "rules": body["rules"]})
    assert status == 200, plan
    a, g = plan["assignment"], {x["name"]: x["id"] for x in priya}
    assert a[g["Anil Mehta"]] != a[g["Kapoor ji"]]
    assert a[g["Lakshmi Iyer"]] == a[g["Kamla Mehta"]]
    acc = {t["id"] for t in TABLES if t["accessible"]}
    assert a[g["Ritu aunty"]] in acc


# ---------- handwritten-list.jpg (Sharma family list) ----------

def test_sharma_head_count(sharma):
    assert len(sharma) == 17


def test_sharma_families(sharma):
    fam = Counter(g["family"] for g in sharma)
    assert fam["Verma"] == 4 and fam["Gupta"] == 4
    # Bua ji is on the last line beside Meera aunty; the page does not say whose family she is in.
    assert {g["name"] for g in sharma if g["family"] == "Sharma"} - {"Bua ji"} == {
        "Dadi", "Ramesh", "Sunita", "Rohan", "Rohan guest 1"}


def test_sharma_uncles_are_their_own_groups(sharma):
    g = by_name(sharma)
    assert g["Raj Uncle"]["family"] == "Raj Uncle (own group)"
    assert g["Suresh Uncle"]["family"] == "Suresh Uncle (own group)"


def test_sharma_dadi_needs_wheelchair(sharma):
    assert by_name(sharma)["Dadi"]["wheelchair"] is True


@pytest.mark.parametrize("text", [
    "Raj Uncle and Suresh Uncle must not sit together",
    "Raj Uncle aur Suresh Uncle ko door rakhna",
    "keep raj & suresh uncle apart, they fight",
])
def test_sharma_feud_rule_in_different_wordings(sharma, text):
    _, rules = rules_for(text, sharma)
    assert ("apart", ["Raj Uncle", "Suresh Uncle"]) in rules


def test_unknown_person_goes_to_unmatched(sharma):
    body, rules = rules_for("Keep Bobby Deol away from Rohan", sharma)
    assert rules == [] and body["unmatched"]
