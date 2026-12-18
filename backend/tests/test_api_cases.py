"""The Lambda handler: routing, status codes and error handling. DynamoDB and OpenAI are faked."""

import base64
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import app  # noqa: E402


class FakeTable:
    def __init__(self):
        self.items = {}

    def put_item(self, Item):
        self.items[Item["id"]] = Item

    def get_item(self, Key):
        item = self.items.get(Key["id"])
        return {"Item": item} if item else {}


@pytest.fixture(autouse=True)
def fake_db(monkeypatch):
    table = FakeTable()
    monkeypatch.setattr(app, "_table", table)
    return table


def call(method, path, body=None, b64=False):
    raw = json.dumps(body) if body is not None else None
    event = {"requestContext": {"http": {"method": method}}, "rawPath": path}
    if raw is not None:
        event["body"] = base64.b64encode(raw.encode()).decode() if b64 else raw
        event["isBase64Encoded"] = b64
    res = app.handler(event, None)
    return res["statusCode"], json.loads(res["body"])


GUESTS = [{"id": "g1", "name": "Dadi", "family": "S", "age_group": "elder", "wheelchair": True},
          {"id": "g2", "name": "Rohan", "family": "S", "age_group": "adult"}]
TABLES = [{"id": "t1", "name": "Table 1", "capacity": 4, "warmth": "warm", "accessible": True}]


def test_solve_ok_returns_200():
    status, body = call("POST", "/solve", {"guests": GUESTS, "tables": TABLES})
    assert status == 200 and body["assignment"] == {"g1": "t1", "g2": "t1"}


def test_solve_impossible_returns_422_with_reason():
    status, body = call("POST", "/solve", {"guests": GUESTS, "tables": [dict(TABLES[0], capacity=1)]})
    assert status == 422 and "seats" in body["problems"][0]


def test_base64_body_is_decoded():
    status, _ = call("POST", "/solve", {"guests": GUESTS, "tables": TABLES}, b64=True)
    assert status == 200


def test_missing_field_is_400():
    status, body = call("POST", "/solve", {"guests": GUESTS})
    assert status == 400 and "tables" in body["error"]


def test_unknown_route_is_404():
    status, body = call("DELETE", "/everything")
    assert status == 404 and "No route" in body["error"]


def test_invalid_json_is_500_not_a_crash():
    res = app.handler({"requestContext": {"http": {"method": "POST"}}, "rawPath": "/solve", "body": "{oops"}, None)
    assert res["statusCode"] == 500


def test_save_then_load_plan():
    status, body = call("POST", "/plans", {"plan": {"hello": "world"}})
    assert status == 201 and len(body["id"]) == 10
    status, plan = call("GET", f"/plans/{body['id']}")
    assert status == 200 and plan == {"hello": "world"}


def test_loading_missing_plan_is_404():
    status, body = call("GET", "/plans/nope123456")
    assert status == 404 and body["error"] == "Plan not found"


def test_extract_clean_csv_through_api():
    status, body = call("POST", "/extract", {"text": "name,family\nAmit,Gupta"})
    assert status == 200 and body["guests"][0]["family"] == "Gupta" and body["used_ai"] is False


def test_ai_failure_is_reported_as_500(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("OpenAI is down")
    monkeypatch.setattr(app, "parse_rules", boom)
    status, body = call("POST", "/rules", {"text": "x", "guests": GUESTS})
    assert status == 500 and body["error"] == "OpenAI is down"


def test_responses_are_json():
    res = app.handler({"requestContext": {"http": {"method": "GET"}}, "rawPath": "/"}, None)
    assert res["headers"]["Content-Type"] == "application/json"
