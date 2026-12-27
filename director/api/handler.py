"""The page's API: who may see which project, and messages to its runtime session. Also called every five minutes to continue projects whose session has ended."""
import base64
import json
import os
import time
import uuid
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Attr, Key
from botocore.config import Config

table = boto3.resource("dynamodb").Table(os.environ["TABLE"])
runtime = boto3.client("bedrock-agentcore", config=Config(read_timeout=25, connect_timeout=5, retries={"total_max_attempts": 2}))
s3 = boto3.client("s3")
MAX_ACTIVE = 3
STALE = 420          # seconds without a sign of life while working


def number(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    raise TypeError


def reply(body, status=200):
    return {"statusCode": status, "headers": {"content-type": "application/json"}, "body": json.dumps(body, default=number, ensure_ascii=False)}


def call(project, op, **data):
    r = runtime.invoke_agent_runtime(agentRuntimeArn=os.environ["RUNTIME"], runtimeSessionId=project, contentType="application/json", accept="application/json",
                                     payload=json.dumps({"op": op, "project": project, **data}).encode())
    return json.loads(r["response"].read())


def log(project, kind, **data):
    """The user's own words, written before the runtime sees them. Its numbers go on from here."""
    last = table.query(KeyConditionExpression=Key("pk").eq(project) & Key("sk").begins_with("e#"), ScanIndexForward=False, Limit=1)["Items"]
    n = int(last[0]["n"]) + 1 if last else 1
    table.put_item(Item={"pk": project, "sk": f"u#{time.time():.3f}", "n": n, "kind": kind, "at": Decimal(str(round(time.time(), 3))), **data})


def watch():
    for meta in table.scan(FilterExpression=Attr("sk").eq("meta") & Attr("status").eq("working") & Attr("heartbeat").lt(Decimal(str(time.time() - STALE))))["Items"]:
        print("resume", meta["pk"], call(meta["pk"], "resume"))


def main(event, context):
    if event.get("source") == "aws.events":
        return watch()
    owner = event["requestContext"]["authorizer"]["jwt"]["claims"]["sub"]
    method, path = event["requestContext"]["http"]["method"], event["rawPath"].strip("/").split("/")
    query, body = event.get("queryStringParameters") or {}, json.loads(event.get("body") or "{}")
    if path == ["projects"]:
        mine = table.query(IndexName="by_owner", KeyConditionExpression=Key("owner").eq(owner), ScanIndexForward=False, Limit=50)["Items"]
        if method == "GET":
            return reply([{k: m.get(k) for k in ("pk", "title", "status", "mode", "created", "thumbnail", "video")} for m in mine])
        text = str(body.get("text") or "").strip()[:6000]
        if not text:
            return reply({"error": "请写下要做的视频"}, 400)
        if sum(m.get("status") in ("working", "asking") for m in mine) >= MAX_ACTIVE:
            return reply({"error": f"最多同时进行 {MAX_ACTIVE} 个项目"}, 429)
        id = f"p-{uuid.uuid4().hex}-{uuid.uuid4().hex[:8]}"
        table.put_item(Item={"pk": id, "sk": "meta", "owner": owner, "created": Decimal(str(round(time.time(), 3))), "title": text[:40], "status": "working", "heartbeat": Decimal(str(round(time.time(), 3))),
                             "mode": "drama" if body.get("mode") == "drama" else "video", "auto": bool(body.get("auto"))})
        log(id, "user", text=text)
        call(id, "start", text=text)
        return reply({"id": id}, 201)
    if len(path) < 2 or path[0] != "projects":
        return reply({"error": "not found"}, 404)
    meta = table.get_item(Key={"pk": path[1], "sk": "meta"}, ConsistentRead=True).get("Item")
    if not meta or meta["owner"] != owner:
        return reply({"error": "not found"}, 404)
    id, action = path[1], path[2] if len(path) > 2 else ""
    if method == "GET":
        after = float(query.get("after") or 0)
        items, start = [], None
        while True:
            r = table.query(KeyConditionExpression=Key("pk").eq(id), FilterExpression=Attr("at").gt(Decimal(str(after))), **({"ExclusiveStartKey": start} if start else {}))
            items += r["Items"]
            start = r.get("LastEvaluatedKey")
            if not start:
                break
        for i in items:
            i.pop("pk")
        return reply({"meta": {k: v for k, v in meta.items() if k not in ("owner", "session", "sk")}, "events": sorted(items, key=lambda i: i["at"])[:600]})
    if action == "upload":
        name = "".join(c for c in str(body.get("name", "file")) if c.isalnum() or c in "._-")[-80:]
        key = f"media/director/{id}/user/{int(time.time())}-{name}"
        data = base64.b64decode(str(body.get("data") or ""))
        if not data or len(data) > 4_400_000:
            return reply({"error": "文件太大，请压缩到 4 MB 以内"}, 413)
        s3.put_object(Bucket=os.environ["MEDIA_BUCKET"], Key=key, Body=data, ContentType="application/pdf" if name.lower().endswith(".pdf") else "image/jpeg")
        return reply({"path": "/" + key})
    if action == "message":
        text = str(body.get("text") or "")[:6000]
        log(id, "user", text=text)
        return reply(call(id, "message", text=text))
    if action == "answer":
        log(id, "answer", answers=body.get("answers") or {}, text=str(body.get("text") or ""))
        return reply(call(id, "answer", answers=body.get("answers"), text=body.get("text")))
    if action == "stop":
        return reply(call(id, "stop"))
    return reply({"error": "not found"}, 404)
