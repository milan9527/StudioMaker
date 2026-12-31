"""The page's API: who may see which project, and messages to its runtime session.

A new session needs half a minute to start, longer than a page may wait. So the API answers at once and hands the message to a second function (same code,
entry `session`), which also runs every five minutes to continue projects whose session has ended."""
import base64
import json
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import boto3
import kit
from boto3.dynamodb.conditions import Attr, Key
from botocore.config import Config
from botocore.exceptions import ReadTimeoutError

table = boto3.resource("dynamodb").Table(os.environ["TABLE"])
figures = boto3.resource("dynamodb").Table(os.environ["SERIES_TABLE"])          # people of the site's character library
runtime = boto3.client("bedrock-agentcore", config=Config(read_timeout=120, connect_timeout=5, retries={"total_max_attempts": 1}))
functions = boto3.client("lambda")
s3 = boto3.client("s3")
MAX_ACTIVE = 3
STALE = 420          # seconds without a sign of life while working
MODES = ("video", "drama", "model", "free")          # free: the creation agent (agent/creator.py), a runtime of its own
DEPTHS = {"none": "不搜集资料，只在必要时核对事实", "quick": "快速，约 10 分钟", "full": "全面，不赶时间"}
RESEARCH = {"history": "史料", "knowledge": "知识", "picture": "图片", "film": "视频"}
UPLOADS = {"pdf": "application/pdf", "txt": "text/plain", "md": "text/plain", "mp4": "video/mp4", "mov": "video/quicktime", "webm": "video/webm", "mp3": "audio/mpeg", "wav": "audio/wav", "m4a": "audio/mp4", "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
MAX_UPLOAD = 300_000_000
KINDS = ("building", "scene", "prop", "nature", "sculpture")          # and "person": made on another page
OWNED, PUBLIC = "#models", "#public-models"          # what the index calls the models of one user and those for everybody
SHOWN = ("pk", "title", "kind", "note", "version", "web", "pictures", "blend", "info", "sources", "created", "public", "project", "cast")


def number(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    raise TypeError


def reply(body, status=200):
    return {"statusCode": status, "headers": {"content-type": "application/json"}, "body": json.dumps(body, default=number, ensure_ascii=False)}


def runtime_of(meta):
    return os.environ["RUNTIME_FREE" if meta.get("mode") == "free" else "RUNTIME"]


def call(project, op, **data):
    meta = table.get_item(Key={"pk": project, "sk": "meta"}, ProjectionExpression="#m", ExpressionAttributeNames={"#m": "mode"}).get("Item") or {}
    r = runtime.invoke_agent_runtime(agentRuntimeArn=runtime_of(meta), runtimeSessionId=project, contentType="application/json", accept="application/json",
                                     payload=json.dumps({"op": op, "project": project, **data}).encode())
    return json.loads(r["response"].read())


def hand_over(project, op, **data):
    """The project counts as working from now on, so that the page does not show an answered question again. Changes of skills and tools go along with the next words."""
    if op == "message" and (news := (table.get_item(Key={"pk": project, "sk": "meta"}).get("Item") or {}).get("news")):
        data |= {"text": f"{data['text']}\n\n（用户刚调整了技能和工具，从现在起有效：{news}）", "refresh": True}
        table.update_item(Key={"pk": project, "sk": "meta"}, UpdateExpression="SET news = :n", ExpressionAttributeValues={":n": None})
    table.update_item(Key={"pk": project, "sk": "meta"}, UpdateExpression="SET #s = :w, heartbeat = :t, questions = :n", ExpressionAttributeNames={"#s": "status"},
                      ExpressionAttributeValues={":w": "working", ":t": Decimal(str(round(time.time(), 3))), ":n": None})
    functions.invoke(FunctionName=os.environ["SESSION"], InvocationType="Event", Payload=json.dumps({"project": project, "op": op, "data": data}).encode())


def session(event, context):
    if event.get("source") == "aws.events":
        return watch()
    project, op, data = event["project"], event["op"], event["data"]
    for attempt in range(3):
        try:
            return print(project, op, call(project, op, **data))
        except Exception as e:
            print("failed", project, op, repr(e)[:500])
            if isinstance(e, ReadTimeoutError) and op not in ("start", "resume"):          # it may have arrived: words must not be delivered twice
                return
            time.sleep(5 * (attempt + 1))
    log(project, "error", text="没有连上导演，请再发一条消息试试。")
    table.update_item(Key={"pk": project, "sk": "meta"}, UpdateExpression="SET #s = :w", ExpressionAttributeNames={"#s": "status"}, ExpressionAttributeValues={":w": "waiting"})


def log(project, kind, **data):
    """The user's own words, written before the runtime sees them. Its numbers go on from here."""
    last = table.query(KeyConditionExpression=Key("pk").eq(project) & Key("sk").begins_with("e#"), ScanIndexForward=False, Limit=1)["Items"]
    n = int(last[0]["n"]) + 1 if last else 1
    table.put_item(Item={"pk": project, "sk": f"u#{time.time():.3f}", "n": n, "kind": kind, "at": Decimal(str(round(time.time(), 3))), **data})


def watch():
    for meta in table.scan(FilterExpression=Attr("sk").eq("meta") & Attr("status").eq("working") & Attr("heartbeat").lt(Decimal(str(time.time() - STALE))))["Items"]:
        try:
            print("resume", meta["pk"], call(meta["pk"], "resume"))
        except Exception as e:          # the others must still get their turn
            print("failed", meta["pk"], repr(e)[:500])


# ---------------------------------------------------------------- the model library
def wishes(body):
    """What the user has set for a film besides the text, as stored with the project."""
    r = body.get("research") or {}
    links = [str(x).strip()[:500] for x in body.get("links") or [] if str(x).strip().startswith(("http://", "https://"))][:20]
    seconds = int(body.get("seconds") or 0)
    return {"research": {"depth": r["depth"], "kinds": [k for k in RESEARCH if k in (r.get("kinds") or [])] or list(RESEARCH), "review": bool(r.get("review", True))} if r.get("depth") in DEPTHS else None,
            "links": links, "seconds": seconds if 10 <= seconds <= 600 else None}


def spoken_wishes(w):
    """The same in words for the director."""
    r, lines = w.get("research"), []
    if r:
        lines.append(f"搜集资料：{DEPTHS[r['depth']]}" + ("" if r["depth"] == "none" else f"；范围：{'、'.join(RESEARCH[k] for k in r['kinds'])}；" + ("先用 propose_sources 给用户看资料卡，等用户选好再定方案" if r["review"] else "资料由你自己取舍")))
    if w.get("seconds"):
        lines.append(f"片长：约 {w['seconds']} 秒")
    if w.get("links"):
        lines.append("用户给的链接（先读这些）：\n" + "\n".join(w["links"]))
    return "\n\n（用户的设置）\n" + "\n".join(lines) if lines else ""


def picked(choice, note):
    """The user's choice among the source cards, in words."""
    use, drop = ([str(i)[:8] for i in (choice.get(k) or [])][:40] for k in ("use", "drop"))
    parts = [f"采用的资料：{'、'.join(use) or '无'}。"] + ([f"不采用：{'、'.join(drop)}。"] if drop else [])
    if choice.get("more"):
        parts.append("请继续找资料，找到后再给我看一次。")
    return "".join(parts) + (f"\n{note}" if note else "")


LOOKS = {"morning": "清晨", "noon": "正午", "late": "傍晚", "back": "逆光", "rake": "侧光", "dawn": "黎明", "dusk": "黄昏"}
MOVES = {"closer": "推近", "farther": "拉远", "left": "左移", "right": "右移", "higher": "升高", "lower": "降低", "around": "环绕", "still": "固定不动", "slower": "运动放慢", "faster": "运动加快"}


def point(p):
    return [round(max(-9999.0, min(9999.0, float(x))), 3) for x in p][:3] if isinstance(p, list) and len(p) == 3 else None


def view(v):
    """A camera chosen in the 3D view: place, target, lens in millimetres; metres, Z up."""
    if not isinstance(v, dict) or not point(v.get("p")) or not point(v.get("q")):
        return None
    return {"p": point(v["p"]), "q": point(v["q"]), "lens": round(max(12.0, min(200.0, float(v.get("lens") or 35))), 1)}


def edits(body):
    """The user's changes on the board, checked: (for the director as data, for the conversation in words)."""
    called = {str(k): str(v)[:12] for k, v in (body.get("names") or {}).items()}          # what the page calls the shots
    say = lambda i: called.get(i, i)
    out, words, name = {}, [], lambda i: "".join(c for c in str(i) if c.isalnum() or c in "_-")[:24]
    for id, e in list((body.get("shots") or {}).items())[:80]:
        shot, said = {}, []
        if e.get("seconds"):
            shot["seconds"] = round(max(.5, min(60.0, float(e["seconds"]))), 1)
            said.append(f"{shot['seconds']:g} 秒")
        if e.get("look") in LOOKS:
            shot["look"] = e["look"]
            said.append(LOOKS[e["look"]] + "光线")
        if moves := [m for m in e.get("moves") or [] if m in MOVES]:
            shot["moves"] = moves
            said.append("镜头" + "、".join(MOVES[m] for m in moves))
        if camera := {k: v for k in ("from", "to") if (v := view((e.get("camera") or {}).get(k)))}:
            shot["camera"] = camera
            said.append("用我选的机位")
        if lines := {name(k): str(v).strip()[:300] for k, v in (e.get("lines") or {}).items()}:
            shot["lines"] = lines
            said += [f"改词“{v}”" if v else "删掉一句词" for v in lines.values()]
        if note := str(e.get("note") or "").strip()[:1000]:
            shot["note"] = note
            said.append(note)
        if shot:
            out[name(id)] = shot
            words.append(f"{say(name(id))}：{'；'.join(said)}")
    data = {"board": int(body.get("board") or 0), **({"shots": out} if out else {})}
    if drop := [name(i) for i in body.get("drop") or []][:80]:
        data["drop"] = drop
        words.append(f"删掉{'、'.join(map(say, drop))}")
    if order := [name(i) for i in body.get("order") or []][:80]:
        data["order"] = order
        words.append(f"顺序改为 {' → '.join(map(say, order))}")
    if body.get("render") in ("draft", "final"):
        data["render"] = body["render"]
    if note := str(body.get("note") or "").strip()[:2000]:
        data["note"] = note
        words.append(note)
    if data.get("render") == "final":
        words.append("渲染正片" if not words else "改完后渲染正片")
    return (data, "\n".join(words)) if words else (None, "")


def begin(project, text, models, files, settings=None):
    log(project, "user", text=text, files=files, **({"links": settings["links"]} if settings and settings.get("links") else {}))
    text += spoken_wishes(settings or {})
    if picked_kit := [i for i in (settings or {}).get("kit") or [] if not (settings.get("flow") or {}).get("id") == i["id"]]:
        text += f"\n\n（用户从工具箱选了：\n{kit.spoken(picked_kit)}）"
    if models:
        text += f"\n\n（用户从模型库选了这些模型，请直接使用，用 library 命令取：\n{named(models)}）"
    if files:
        text += "\n\n（用户给了参考文件，用 uploads 命令取回：\n" + "\n".join(files) + "）"
    hand_over(project, "start", text=text)


def listed(owner):
    items = table.query(IndexName="by_owner", KeyConditionExpression=Key("owner").eq(owner), ScanIndexForward=False, Limit=300)["Items"]
    return [{k: m.get(k) for k in SHOWN} for m in items]


def model(id, owner):
    """A model this user may use: their own or a public one."""
    m = table.get_item(Key={"pk": str(id), "sk": "meta"}, ConsistentRead=True).get("Item") if str(id).startswith("m-") else None
    return m if m and (m["owner"] == owner + OWNED or m.get("public")) else None


def person(id, owner):
    """A character of the user from the character library, in the version they have chosen there."""
    f = figures.get_item(Key={"id": str(id), "sk": "meta"}, ConsistentRead=True).get("Item") if str(id).startswith("c") else None
    if not f or f["owner"] != owner + "#figures" or not f.get("character"):
        return None
    take = next((t for t in figures.query(KeyConditionExpression=Key("id").eq(f["id"]) & Key("sk").begins_with("take#figure#"))["Items"] if t.get("chosen") and t.get("status") == "ready"), None)
    return take and {"pk": f["id"], "title": f["name"], "kind": "person", "note": str(f.get("wish") or "")[:600], "version": take["number"], "blend": "/" + take["source"].lstrip("/"),
                     "pictures": [p for p in take.get("previews") or [] if p.endswith(".jpg")], "style": f["style_id"], "character": f["character"]}


def store(m):
    table.put_item(Item=m)
    if m.get("public"):          # a second entry under the name that everybody's list asks for
        table.put_item(Item={**{k: m.get(k) for k in SHOWN}, "sk": "public", "owner": PUBLIC})
    else:
        table.delete_item(Key={"pk": m["pk"], "sk": "public"})


def give(project, owner, ids):
    """Chosen models, and the list of what else there is, in the partition of the project: a session can read nothing else."""
    chosen = [m for m in (model(i, owner) or person(i, owner) for i in ids[:20]) if m]
    brief = lambda m: {k: m[k] for k in ("pk", "title", "kind", "note", "version", "blend", "pictures", "info", "sources", "style", "character", "cast") if m.get(k) is not None}
    for m in chosen:
        if m.get("character"):          # the session may only read its own folder
            key = f"media/director/{project}/library/{m['pk']}-{m['blend'].rsplit('/', 1)[1]}"
            s3.copy_object(Bucket=os.environ["MEDIA_BUCKET"], Key=key, CopySource={"Bucket": os.environ["MEDIA_BUCKET"], "Key": m["blend"].lstrip("/")})
            m["blend"] = "/" + key
        table.put_item(Item={**brief(m), "pk": project, "sk": f"lib#{m['pk']}", "id": m["pk"]})
    seen, everything = set(), []
    for m in listed(owner + OWNED) + listed(PUBLIC):
        if m["pk"] not in seen:
            seen.add(m["pk"])
            everything.append({"id": m["pk"], "title": m["title"], "kind": m["kind"], "note": (m.get("note") or "")[:160], "size": (m.get("info") or {}).get("size"), "blend": m.get("blend"), "cast": m.get("cast"), "picture": (m.get("pictures") or [""])[0]})
    table.put_item(Item={"pk": project, "sk": "catalog", "models": everything[:200]})
    return chosen


def named(models):
    return "\n".join(f"- {m['title']}（{m['pk']}）" for m in models)


def keep(project, meta, body):
    """A version of a project's model goes into the library. The same model kept again becomes its new version; films that use the old one have their own copy."""
    e = table.get_item(Key={"pk": project, "sk": f"e#{int(body.get('n') or 0):08d}"}).get("Item")
    if not e or e.get("kind") != "model":
        return reply({"error": "没有这个版本"}, 404)
    id = "m-" + uuid.uuid5(uuid.UUID(project.split("-")[1]), e["name"]).hex + project.split("-")[2]
    old, folder, bucket = table.get_item(Key={"pk": id, "sk": "meta"}).get("Item") or {}, f"media/models/{id}/{uuid.uuid4().hex[:8]}", os.environ["MEDIA_BUCKET"]

    def copy(path):
        key = f"{folder}/{path.rsplit('/', 1)[1]}"
        s3.copy_object(Bucket=bucket, Key=key, CopySource={"Bucket": bucket, "Key": path.lstrip("/")})
        return "/" + key
    with ThreadPoolExecutor(8) as pool:
        blend, web, *pictures = pool.map(copy, [e["blend"], e["web"], *e["pictures"]])
    m = {"pk": id, "sk": "meta", "owner": meta["owner"] + OWNED, "created": old.get("created") or Decimal(str(round(time.time(), 3))), "updated": Decimal(str(round(time.time(), 3))),
         "title": str(body.get("title") or old.get("title") or e["title"])[:40], "kind": e["type"] if e.get("type") in KINDS else meta.get("kind") or "prop", "note": str(e.get("about") or e.get("note") or "")[:600], "version": e["version"],
         "blend": blend, "web": web, "pictures": pictures, "info": e.get("info"), "sources": e.get("sources") or [], "public": bool(old.get("public")), "project": project}
    store(m)
    return reply({k: m.get(k) for k in SHOWN}, 201)


def library(method, path, owner, body):
    if len(path) == 1:
        return reply({"own": listed(owner + OWNED), "public": listed(PUBLIC)})
    m = model(path[1], owner)
    if not m:
        return reply({"error": "没有找到这个模型"}, 404)
    if method == "GET":
        return reply({**{k: m.get(k) for k in SHOWN}, "own": m["owner"] == owner + OWNED})
    if m["owner"] != owner + OWNED:
        return reply({"error": "只能修改自己的模型"}, 403)
    if path[2:] == ["delete"]:
        table.delete_item(Key={"pk": m["pk"], "sk": "public"})
        table.delete_item(Key={"pk": m["pk"], "sk": "meta"})          # its files stay a while: a project may be fetching them
        return reply({"deleted": True})
    m |= {k: str(body[k]).strip()[:n] for k, n in (("title", 40), ("note", 600)) if str(body.get(k) or "").strip()}
    if body.get("kind") in KINDS:
        m["kind"] = body["kind"]
    if "public" in body:
        m["public"] = bool(body["public"])
    store(m)
    return reply({**{k: m.get(k) for k in SHOWN}, "own": True})


def main(event, context):
    owner = event["requestContext"]["authorizer"]["jwt"]["claims"]["sub"]
    method, path = event["requestContext"]["http"]["method"], event["rawPath"].strip("/").split("/")
    query, body = event.get("queryStringParameters") or {}, json.loads(event.get("body") or "{}")
    box = kit.Kit(table, s3, owner)
    try:
        return route(owner, method, path, query, body, box)
    except kit.Wrong as e:
        return reply({"error": str(e)}, 400)


def choose(id, meta, body, box):
    """The skills and tools of a running project, as the user has ticked them. It costs no turn: the agent hears of it with the user's next words."""
    before, off = kit.switched_off(meta.get("off")), kit.switched_off(body.get("off"))
    flow, have = (meta.get("flow") or {}).get("name"), meta.get("kit") or []
    wanted = [str(k) for k in body.get("kit") or []]
    dropped = [k for k in have if k["type"] in ("skill", "tool") and k["id"] not in wanted and k["name"] != flow]
    added = box.give(id, [k for k in wanted if k not in {h["id"] for h in have}])
    for k in dropped:
        table.delete_item(Key={"pk": id, "sk": f"kit#{k['name']}"})
    titles = {str(k): str(v)[:30] for k, v in (body.get("titles") or {}).items()}          # what the page calls the built-in skills
    called = lambda now, then: [*(kit.SWITCHES[t] for t in now["tools"] if t not in then["tools"]), *(titles.get(s, s) for s in now["skills"] if s not in then["skills"])]
    parts = [f"{word}{'、'.join(names)}" for word, names in (("关掉", called(off, before)), ("打开", called(before, off)), ("加入", [a["title"] for a in added]), ("去掉", [d["title"] for d in dropped])) if names]
    if not parts:
        return reply({"changed": False})
    text, spoken = "；".join(parts), kit.spoken(added)
    table.update_item(Key={"pk": id, "sk": "meta"}, UpdateExpression="SET #o = :o, kit = :k, news = :n", ExpressionAttributeNames={"#o": "off"},
                      ExpressionAttributeValues={":o": off, ":k": [k for k in have if k not in dropped] + kit.brief(added), ":n": "。".join(x for x in (meta.get("news"), text + (f"\n{spoken}\n" if spoken else "")) if x)})
    log(id, "note", text=text)
    return reply({"changed": True})


def toolbox(method, path, body, box):
    if len(path) == 1:
        return reply(box.list()) if method == "GET" else reply(box.create(body), 201)
    if path[1] == "import":
        return reply(box.bring(body), 201)
    item = box.get(path[1])
    if not item:
        return reply({"error": "没有找到"}, 404)
    if path[2:] == ["delete"]:
        table.delete_item(Key={"pk": item["pk"], "sk": "meta"})
        return reply({"deleted": True})
    return reply(box.detail(item) if method == "GET" else box.change(item, body))


def route(owner, method, path, query, body, box):
    if path[0] == "kit":
        return toolbox(method, path, body, box)
    if path[0] == "models":
        return library(method, path, owner, body)
    if path == ["projects"]:
        mine = table.query(IndexName="by_owner", KeyConditionExpression=Key("owner").eq(owner), ScanIndexForward=False, Limit=50)["Items"]
        if method == "GET":
            return reply([{k: m.get(k) for k in ("pk", "title", "status", "mode", "kind", "created", "updated", "thumbnail", "video", "flow", "tasks")} for m in mine if m.get("status") != "draft" and not m.get("hidden")])
        text = str(body.get("text") or "").strip()[:6000]
        if not text:
            return reply({"error": "请先写下要求"}, 400)
        if sum(m.get("status") in ("working", "asking") for m in mine) >= MAX_ACTIVE:
            return reply({"error": f"最多同时进行 {MAX_ACTIVE} 个项目"}, 429)
        id = f"p-{uuid.uuid4().hex}-{uuid.uuid4().hex[:8]}"
        chosen, settings = give(id, owner, body.get("models") or []), wishes(body)
        added = box.give(id, body.get("kit") or []) if body.get("mode") == "free" else []
        if body.get("mode") == "free":
            way = kit.flow(box, body.get("flow"))
            if way and way.get("id") and all(i["pk"] != way["id"] for i in added):
                added += box.give(id, [way["id"]])
            team = [str(r)[:40] for r in body["team"]][:20] if way and isinstance(body.get("team"), list) else None
            settings |= {"flow": way, "team": team, "kit": kit.brief(added), "off": kit.switched_off(body.get("off"))}
        kind = body.get("kind") if body.get("kind") in KINDS else None
        table.put_item(Item={"pk": id, "sk": "meta", "owner": owner, "created": Decimal(str(round(time.time(), 3))), "title": str(body.get("title") or text)[:40], "status": "draft", "heartbeat": Decimal(str(round(time.time(), 3))),
                             "mode": body["mode"] if body.get("mode") in MODES else "video", "auto": bool(body.get("auto")), "kind": kind, "text": text, "models": [{"id": m["pk"], "title": m["title"]} for m in chosen], **settings})
        if not body.get("draft"):          # a draft waits for its pictures and then for "start"
            begin(id, text, chosen, [], settings)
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
        if action == "live":
            return reply({"url": kit.line(runtime_of(meta), id)}) if meta.get("mode") == "free" and meta.get("status") != "draft" else reply({"error": "not found"}, 404)
        if action == "material":
            return reply(kit.material(sorted(items, key=lambda i: i["at"])))
        return reply({"meta": {k: v for k, v in meta.items() if k not in ("owner", "session", "sk", "folder", "board_files", "news")}, "events": sorted(items, key=lambda i: i["at"])[:600]})
    if action == "upload_link":          # large files go straight to the bucket
        name = "".join(c for c in str(body.get("name", "file")) if c.isalnum() or c in "._-")[-80:]
        kind = UPLOADS.get(name.rsplit(".", 1)[-1].lower())
        if not kind:
            return reply({"error": "不支持这种文件"}, 415)
        key = f"media/director/{id}/user/{int(time.time())}-{name}"
        form = s3.generate_presigned_post(os.environ["MEDIA_BUCKET"], key, Fields={"Content-Type": kind}, Conditions=[{"Content-Type": kind}, ["content-length-range", 1, MAX_UPLOAD]], ExpiresIn=3000)
        return reply({"path": "/" + key, **form})
    if action == "upload":
        name = "".join(c for c in str(body.get("name", "file")) if c.isalnum() or c in "._-")[-80:]
        key = f"media/director/{id}/user/{int(time.time())}-{name}"
        data = base64.b64decode(str(body.get("data") or ""))
        if not data or len(data) > 4_400_000:
            return reply({"error": "文件太大，请压缩到 4 MB 以内"}, 413)
        s3.put_object(Bucket=os.environ["MEDIA_BUCKET"], Key=key, Body=data, ContentType="application/pdf" if name.lower().endswith(".pdf") else "image/jpeg")
        return reply({"path": "/" + key})
    if action == "borrow":
        return reply({"files": kit.borrowed(table, s3, owner, id, body.get("links") or [])})
    if action in ("rename", "hide"):
        title = " ".join(str(body.get("title") or "").split())[:40]
        table.update_item(Key={"pk": id, "sk": "meta"}, UpdateExpression="SET #k = :v", ExpressionAttributeNames={"#k": "hidden" if action == "hide" else "title"}, ExpressionAttributeValues={":v": True if action == "hide" else title or meta["title"]})
        return reply({"done": True})
    if action == "start" and meta.get("status") == "draft":
        prefix = f"/media/director/{id}/user/"
        begin(id, meta["text"], [{"pk": m["id"], "title": m["title"]} for m in meta.get("models") or []], [f for f in body.get("files") or [] if str(f).startswith(prefix)][:20], meta)
        return reply({"status": "working"})
    if meta.get("status") == "draft":
        return reply({"error": "这个项目还没有开始"}, 409)
    if action == "keep":
        return keep(id, meta, body)
    if action == "keep_kit":
        e = table.get_item(Key={"pk": id, "sk": f"e#{int(body.get('n') or 0):08d}"}).get("Item")
        return reply(box.keep(id, e), 201) if e and e.get("kind") == "kit" else reply({"error": "没有找到"}, 404)
    if action == "choose" and meta.get("mode") == "free":
        return choose(id, meta, body, box)
    if action == "add" and meta.get("mode") == "free":
        added, models, way = box.give(id, body.get("kit") or []), give(id, owner, body.get("models") or []) if body.get("models") else [], kit.flow(box, body.get("flow"))
        if way:
            if way.get("id") and all(i["pk"] != way["id"] for i in added):
                added += box.give(id, [way["id"]])
            team = [str(r)[:40] for r in body["team"]][:20] if isinstance(body.get("team"), list) else None
            table.update_item(Key={"pk": id, "sk": "meta"}, UpdateExpression="SET flow = :f, team = :t", ExpressionAttributeValues={":f": way, ":t": team})
        if not (added or models or way):
            return reply({"error": "还没有选"}, 400)
        have = {i["name"]: i for i in [*(meta.get("kit") or []), *kit.brief(added)]}
        table.update_item(Key={"pk": id, "sk": "meta"}, UpdateExpression="SET kit = :k", ExpressionAttributeValues={":k": list(have.values())})
        words = [f"改用流程「{way['title']}」" if way else "", "加入" + "、".join(f"「{i['title']}」" for i in [*(a for a in added if not way or a["pk"] != way.get("id")), *models]) if (models or [a for a in added if not way or a["pk"] != way.get("id")]) else ""]
        text = "；".join(w for w in words if w) + (f"\n{str(body['text']).strip()[:4000]}" if str(body.get("text") or "").strip() else "")
        log(id, "user", text=text)
        tail = "\n\n（用户从工具箱和素材库加入：\n" + "\n".join(x for x in (f"- 流程「{way['title']}」：先读 .claude/skills/{way['name']}/SKILL.md，之后按它做" if way else "", kit.spoken([a for a in added if not way or a["pk"] != way.get("id")]), "模型和人物，用 library 命令取：\n" + named(models) if models else "") if x) + "）"
        hand_over(id, "message", text=text + tail, refresh=True)
        return reply({"status": "working"})
    if action == "use":
        chosen = give(id, owner, body.get("models") or [])
        if not chosen:
            return reply({"error": "没有找到这个模型"}, 404)
        text = f"加入模型库里的模型：{'、'.join(m['title'] for m in chosen)}"
        log(id, "user", text=text)
        hand_over(id, "message", text=f"{text}\n用 library 命令取：\n{named(chosen)}")
        return reply({"status": "working"})
    if action == "edit":
        try:
            data, words = edits(body)
        except (TypeError, ValueError, AttributeError):
            return reply({"error": "修改内容有误"}, 400)
        if not data:
            return reply({"error": "还没有修改"}, 400)
        log(id, "user", text=words)
        hand_over(id, "message", text="[逐镜修改] 用户在镜头板上改的，照数据执行，见 skill board：\n" + json.dumps(data, ensure_ascii=False))
        return reply({"status": "working"})
    if action == "message":
        text = str(body.get("text") or "")[:12000]
        files = [f for f in body.get("files") or [] if str(f).startswith(f"/media/director/{id}/user/")][:20]
        if not text.strip() and not files:
            return reply({"error": "先写点什么"}, 400)
        log(id, "user", text=text, **({"files": files} if files else {}))
        if files:
            text += "\n\n（用户给了文件，用 uploads 命令取回：\n" + "\n".join(files) + "）"
        hand_over(id, "message", text=text)
        return reply({"status": "working"})
    if action == "answer":
        text = str(body.get("text") or "")[:6000]
        if isinstance(body.get("sources"), dict):
            text = picked(body["sources"], text)
        log(id, "answer", answers=body.get("answers") or {}, text=text)
        hand_over(id, "answer", answers=body.get("answers"), text=text)
        return reply({"status": "working"})
    if action == "stop":
        return reply(call(id, "stop"))
    return reply({"error": "not found"}, 404)
