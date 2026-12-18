"""Guest finder: QR link at the venue gate -> guest types their name -> sees their table."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import app  # noqa: E402
import finder  # noqa: E402

SAVED = {
    "guests": [
        {"id": "g1", "name": "Kamla Mehta", "family": "Mehta", "age_group": "elder", "wheelchair": True},
        {"id": "g2", "name": "Anil Mehta", "family": "Mehta", "age_group": "adult"},
        {"id": "g3", "name": "Kapoor ji", "family": "Kapoor", "age_group": "adult"},
        {"id": "g4", "name": "Kapoor guest 1", "family": "Kapoor", "age_group": "adult"},
        {"id": "g5", "name": "Raj Uncle", "family": "Raj Uncle (own group)", "age_group": "adult"},
    ],
    "tables": [
        {"id": "t1", "name": "Table 1", "capacity": 4, "warmth": "warm", "accessible": True},
        {"id": "t2", "name": "Table 2", "capacity": 4, "warmth": "normal", "accessible": False},
        {"id": "t3", "name": "Table 3", "capacity": 4, "warmth": "draughty", "accessible": False},
    ],
    "rules": [{"type": "apart", "guests": ["g2", "g3"]}],
    "plan": {"status": "ok", "assignment": {"g1": "t1", "g2": "t1", "g3": "t2", "g4": "t2", "g5": "t2"}},
}


@pytest.fixture
def data():
    return finder.build(SAVED, "Priya ki Shaadi")


# ---------- what the public finder stores ----------

def test_finder_keeps_only_names_and_tables(data):
    text = json.dumps(data)
    for private in ["elder", "wheelchair", "own group", "family", "apart", "age_group"]:
        assert private not in text
    assert data["title"] == "Priya ki Shaadi"
    assert ["Kamla Mehta", "t1"] in data["seats"]


def test_unused_tables_are_left_out(data):
    assert set(data["tables"]) == {"t1", "t2"}


def test_blank_title_gets_a_default():
    assert finder.build(SAVED, "  ")["title"] == "Our wedding"


# ---------- searching ----------

def test_first_name_finds_table_and_tablemates(data):
    m = finder.search(data, "kamla")["matches"]
    assert len(m) == 1 and m[0]["table"] == "Table 1" and m[0]["warm"] and m[0]["accessible"]
    assert m[0]["tablemates"] == ["Anil Mehta"]


def test_search_ignores_case_and_punctuation(data):
    assert finder.search(data, "  RAJ-uncle ")["matches"][0]["name"] == "Raj Uncle"


def test_surname_finds_family_named_guest_before_plus_ones(data):
    m = finder.search(data, "Kapoor")["matches"]
    assert [x["name"] for x in m] == ["Kapoor ji", "Kapoor guest 1"]


def test_plus_ones_are_not_listed_as_tablemates(data):
    m = finder.search(data, "raj")["matches"][0]
    assert m["tablemates"] == ["Kapoor ji"]


def test_exact_full_name_comes_first(data):
    assert finder.search(data, "anil mehta")["matches"][0]["name"] == "Anil Mehta"


def test_one_letter_is_not_enough(data):
    res = finder.search(data, "a")
    assert res["matches"] == [] and "2 letters" in res["hint"]


def test_unknown_name_gives_friendly_hint(data):
    res = finder.search(data, "Bobby")
    assert res["matches"] == [] and "No guest found" in res["hint"]


def test_too_many_matches_are_capped():
    many = {"title": "T", "tables": {"t1": {"name": "Table 1", "warm": False, "accessible": False}},
            "seats": [[f"Sharma {i}", "t1"] for i in range(20)]}
    res = finder.search(many, "sharma")
    assert len(res["matches"]) == finder.MAX_MATCHES and "20 guests match" in res["hint"]


# ---------- through the API ----------

@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(app, "_table", app.MemoryTable())


def call(method, path, body=None, query=""):
    event = {"requestContext": {"http": {"method": method}}, "rawPath": path, "rawQueryString": query}
    if body is not None:
        event["body"] = json.dumps(body)
    res = app.handler(event, None)
    return res["statusCode"], json.loads(res["body"])


def test_save_returns_private_and_public_ids(api):
    status, ids = call("POST", "/plans", {"plan": SAVED, "title": "Priya ki Shaadi"})
    assert status == 201 and ids["id"] != ids["finder_id"]


def test_guest_finder_end_to_end(api):
    _, ids = call("POST", "/plans", {"plan": SAVED, "title": "Priya ki Shaadi"})
    status, head = call("GET", f"/find/{ids['finder_id']}")
    assert status == 200 and head == {"title": "Priya ki Shaadi", "guests": 5}
    status, res = call("GET", f"/find/{ids['finder_id']}", query="q=Kamla")
    assert status == 200 and res["matches"][0]["table"] == "Table 1"


def test_finder_link_cannot_open_the_private_plan(api):
    _, ids = call("POST", "/plans", {"plan": SAVED})
    assert call("GET", f"/plans/{ids['finder_id']}")[0] == 404
    assert call("GET", f"/plans/find_{ids['finder_id']}")[0] == 404


def test_bad_finder_link_is_404(api):
    status, body = call("GET", "/find/0123456789ab")
    assert status == 404 and "not valid" in body["error"]


def test_late_rsvp_update_keeps_the_same_qr(api):
    _, ids = call("POST", "/plans", {"plan": SAVED, "title": "Priya ki Shaadi"})
    moved = json.loads(json.dumps(SAVED))
    moved["guests"].append({"id": "late1", "name": "Vikram Malhotra", "family": "Malhotra"})
    moved["plan"]["assignment"]["late1"] = "t2"
    status, again = call("POST", "/plans", {"plan": moved, "title": "Priya ki Shaadi", **ids})
    assert status == 201 and again == ids
    assert call("GET", f"/find/{ids['finder_id']}", query="q=vikram")[1]["matches"][0]["table"] == "Table 2"


def test_update_with_wrong_finder_id_is_refused(api):
    _, ids = call("POST", "/plans", {"plan": SAVED})
    status, _ = call("POST", "/plans", {"plan": SAVED, "id": ids["id"], "finder_id": "0" * 12})
    assert status == 403


def test_update_of_unknown_plan_is_refused(api):
    status, _ = call("POST", "/plans", {"plan": SAVED, "id": "abcdef1234", "finder_id": "0" * 12})
    assert status == 403
