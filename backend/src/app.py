"""AWS Lambda entry point (API Gateway HTTP API, payload v2).

Routes
  POST /extract   {"image_base64"?, "image_type"?, "text"?}      -> guests
  POST /rules     {"text", "guests"}                             -> rules for the host to confirm
  POST /solve     {"guests", "tables", "rules"?, "previous"?}    -> seating plan
  POST /plans     {"plan", "title"?, "id"?, "finder_id"?}        -> {"id", "finder_id"}  (DynamoDB)
  GET  /plans/{id}                                               -> saved plan (private id)
  GET  /find/{finder_id}?q=name                                  -> a guest's table (public QR link)
"""

from __future__ import annotations

import base64
import json
import os
import re
import uuid
from decimal import Decimal
from urllib.parse import parse_qs

import finder
from extract import extract_guests, parse_rules
from solver import solve

TABLE_NAME = os.environ.get("PLANS_TABLE")
FINDER_PREFIX = "find_"
ID_RE = re.compile(r"^[a-f0-9]{8,32}$")
_table = None


class MemoryTable:
    """Stand-in for DynamoDB when running locally without PLANS_TABLE."""

    def __init__(self):
        self.items = {}

    def put_item(self, Item):
        self.items[Item["id"]] = Item

    def get_item(self, Key):
        item = self.items.get(Key["id"])
        return {"Item": item} if item else {}


def _plans():
    global _table
    if _table is None:
        if TABLE_NAME:
            import boto3  # available in the Lambda runtime
            _table = boto3.resource("dynamodb").Table(TABLE_NAME)
        else:
            _table = MemoryTable()
    return _table


def _resp(status: int, body) -> dict:
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body, default=lambda o: int(o) if isinstance(o, Decimal) else str(o)),
    }


def _save(body: dict) -> tuple[int, dict]:
    """Save a plan and its public guest finder.

    Passing back the private id and finder_id from an earlier save updates both in place,
    so a QR poster that is already printed keeps working after a late RSVP.
    """
    plan_id, finder_id = body.get("id"), body.get("finder_id")
    if plan_id or finder_id:
        old = _plans().get_item(Key={"id": str(plan_id)}).get("Item") if ID_RE.match(str(plan_id)) else None
        if not old or old.get("finder_id") != finder_id:
            return 403, {"error": "That plan can't be updated. Save it as a new plan instead."}
    else:
        plan_id, finder_id = uuid.uuid4().hex[:10], uuid.uuid4().hex[:12]

    saved = body["plan"]
    _plans().put_item(Item={"id": plan_id, "plan": json.dumps(saved), "finder_id": finder_id})
    public = finder.build(saved, body.get("title", ""))
    _plans().put_item(Item={"id": FINDER_PREFIX + finder_id, "finder": json.dumps(public)})
    return 201, {"id": plan_id, "finder_id": finder_id}


def route(method: str, path: str, body: dict, query: dict | None = None) -> tuple[int, dict]:
    query = query or {}
    if method == "POST" and path == "/extract":
        return 200, extract_guests(body.get("image_base64"), body.get("image_type", "image/jpeg"),
                                   body.get("text"))
    if method == "POST" and path == "/rules":
        return 200, parse_rules(body["text"], body["guests"])
    if method == "POST" and path == "/solve":
        result = solve(body["guests"], body["tables"], body.get("rules"), body.get("previous"))
        return (200 if result["status"] == "ok" else 422), result
    if method == "POST" and path == "/plans":
        return _save(body)
    if method == "GET" and path.startswith("/plans/"):
        plan_id = path.rsplit("/", 1)[-1]
        item = _plans().get_item(Key={"id": plan_id}).get("Item") if ID_RE.match(plan_id) else None
        return (200, json.loads(item["plan"])) if item else (404, {"error": "Plan not found"})
    if method == "GET" and path.startswith("/find/"):
        finder_id = path.rsplit("/", 1)[-1]
        item = (_plans().get_item(Key={"id": FINDER_PREFIX + finder_id}).get("Item")
                if ID_RE.match(finder_id) else None)
        if not item:
            return 404, {"error": "This guest finder link is not valid. Please ask the family."}
        data = json.loads(item["finder"])
        if not query.get("q"):
            return 200, {"title": data["title"], "guests": len(data["seats"])}
        return 200, finder.search(data, query["q"])
    return 404, {"error": f"No route {method} {path}"}


def handler(event, context):
    method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
    path = event.get("rawPath", "/")
    query = {k: v[0] for k, v in parse_qs(event.get("rawQueryString", "")).items()}
    query.update(event.get("queryStringParameters") or {})
    raw = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode()
    try:
        status, body = route(method, path, json.loads(raw), query)
    except KeyError as e:
        status, body = 400, {"error": f"Missing field {e}"}
    except Exception as e:  # keep the demo alive and show the error in the UI
        status, body = 500, {"error": str(e)}
    return _resp(status, body)
