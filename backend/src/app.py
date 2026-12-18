"""AWS Lambda entry point (API Gateway HTTP API, payload v2).

Routes
  POST /extract   {"image_base64"?, "image_type"?, "text"?}      -> guests
  POST /rules     {"text", "guests"}                             -> rules for the host to confirm
  POST /solve     {"guests", "tables", "rules"?, "previous"?}    -> seating plan
  POST /plans     {"plan": {...}}                                -> {"id"}   (saved in DynamoDB)
  GET  /plans/{id}                                               -> saved plan
"""

from __future__ import annotations

import base64
import json
import os
import uuid
from decimal import Decimal

from extract import extract_guests, parse_rules
from solver import solve

TABLE_NAME = os.environ.get("PLANS_TABLE")
_table = None


def _plans():
    global _table
    if _table is None:
        import boto3  # available in the Lambda runtime
        _table = boto3.resource("dynamodb").Table(TABLE_NAME)
    return _table


def _resp(status: int, body) -> dict:
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body, default=lambda o: int(o) if isinstance(o, Decimal) else str(o)),
    }


def route(method: str, path: str, body: dict) -> tuple[int, dict]:
    if method == "POST" and path == "/extract":
        return 200, extract_guests(body.get("image_base64"), body.get("image_type", "image/jpeg"),
                                   body.get("text"))
    if method == "POST" and path == "/rules":
        return 200, parse_rules(body["text"], body["guests"])
    if method == "POST" and path == "/solve":
        result = solve(body["guests"], body["tables"], body.get("rules"), body.get("previous"))
        return (200 if result["status"] == "ok" else 422), result
    if method == "POST" and path == "/plans":
        plan_id = uuid.uuid4().hex[:10]
        _plans().put_item(Item={"id": plan_id, "plan": json.dumps(body["plan"])})
        return 201, {"id": plan_id}
    if method == "GET" and path.startswith("/plans/"):
        item = _plans().get_item(Key={"id": path.rsplit("/", 1)[-1]}).get("Item")
        return (200, json.loads(item["plan"])) if item else (404, {"error": "Plan not found"})
    return 404, {"error": f"No route {method} {path}"}


def handler(event, context):
    method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
    path = event.get("rawPath", "/")
    raw = event.get("body") or "{}"
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode()
    try:
        status, body = route(method, path, json.loads(raw))
    except KeyError as e:
        status, body = 400, {"error": f"Missing field {e}"}
    except Exception as e:  # keep the demo alive and show the error in the UI
        status, body = 500, {"error": str(e)}
    return _resp(status, body)
