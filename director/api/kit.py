"""The free creation agent's side of the API: the user's toolbox (flows, skills, templates, connected tools), material from earlier projects, and the live line to a session."""
import base64
import io
import json
import os
import posixpath
import re
import tarfile
import time
import uuid
import zipfile
from decimal import Decimal
from urllib.parse import quote, urlparse

import boto3
from boto3.dynamodb.conditions import Key
from botocore.auth import SigV4QueryAuth
from botocore.awsrequest import AWSRequest

OWNED = "#kit"          # what the index calls the toolbox of one user
TYPES = {"flow": "流程", "skill": "技能", "template": "模版", "tool": "工具"}
SHOWN = ("pk", "type", "name", "title", "summary", "url", "size", "created", "updated", "roles")
TEXT = (".md", ".txt", ".py", ".sh", ".js", ".json", ".html", ".css", ".csv", ".yaml", ".yml", ".toml")
MAX_FILES, MAX_BYTES = 300, 30_000_000
NAME = re.compile(r"[a-z0-9][a-z0-9_\-]{0,47}")
BUILT_IN = ("short-video", "short-drama", "guofeng-drama", "team-production")          # flows every project carries


SWITCHES = {"search": "联网搜索", "gpu": "3D 和渲染", "voice": "配音", "library": "模型库", "board": "镜头板"}          # of the studio itself, see agent/creator.py


class Wrong(Exception):
    """A wish that cannot be fulfilled; its text is shown to the user."""


def now():
    return Decimal(str(round(time.time(), 3)))


def head(text):
    m = re.match(r"\s*---\s*\n(.*?)\n---\s*\n?(.*)", text, re.S)
    if not m:
        return {}, text
    return {k.strip(): v.strip().strip("\"'") for k, _, v in (line.partition(":") for line in m[1].splitlines()) if v}, m[2]


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")[:40]
    return s if NAME.fullmatch(s) else f"my-{uuid.uuid4().hex[:8]}"


def roles(files):
    """The roles a flow brings along in agents/."""
    out = []
    for path, body in sorted(files.items()):
        if re.fullmatch(r"agents/[A-Za-z0-9_\-]+\.md", path):
            f = head(body.decode(errors="replace"))[0]
            out.append({"name": path[7:-3], "title": f.get("title", path[7:-3])[:20], "description": f.get("description", "")[:200]})
    return out


def packed(files):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as t:
        for path, body in sorted(files.items()):
            i = tarfile.TarInfo(path)
            i.size, i.mode = len(body), 0o755 if path.endswith(".sh") else 0o644
            t.addfile(i, io.BytesIO(body))
    return out.getvalue()


def unpacked(raw):
    with tarfile.open(fileobj=io.BytesIO(raw)) as t:
        return {m.name: t.extractfile(m).read() for m in t if m.isfile()}


def from_upload(name, raw):
    """The files of an uploaded skill: one Markdown file, or a zip with SKILL.md at the top or in its only folder."""
    if not name.lower().endswith(".zip"):
        return {"SKILL.md": raw}
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile:
        raise Wrong("这个压缩包打不开")
    entries = [i for i in z.infolist() if not i.is_dir() and "__MACOSX" not in i.filename and not posixpath.basename(i.filename).startswith("._")]
    if len(entries) > MAX_FILES or sum(i.file_size for i in entries) > MAX_BYTES:
        raise Wrong(f"文件太多或太大：最多 {MAX_FILES} 个、{MAX_BYTES // 1_000_000} MB")
    tops = [i.filename for i in entries if posixpath.basename(i.filename) == "SKILL.md"]
    if any(posixpath.normpath(i.filename).startswith(("/", "..")) or "\\" in i.filename for i in entries):
        raise Wrong("压缩包里有不安全的路径")
    if not tops:
        raise Wrong("压缩包里没有 SKILL.md")
    base = posixpath.dirname(min(tops, key=lambda t: t.count("/")))
    files = {}
    for i in entries:
        path = posixpath.normpath(i.filename)
        if base and not path.startswith(base + "/"):
            continue
        files[path[len(base) + 1:] if base else path] = z.read(i)
    return files


class Kit:
    """One user's toolbox in the table; the files of an entry lie as one archive under kit/ in the bucket, which no web address reaches."""

    def __init__(self, table, s3, owner):
        self.table, self.s3, self.owner, self.bucket = table, s3, owner, os.environ["MEDIA_BUCKET"]

    def list(self):
        items = self.table.query(IndexName="by_owner", KeyConditionExpression=Key("owner").eq(self.owner + OWNED), ScanIndexForward=False, Limit=200)["Items"]
        return [{k: i.get(k) for k in SHOWN} for i in items]

    def get(self, id):
        i = self.table.get_item(Key={"pk": str(id), "sk": "meta"}, ConsistentRead=True).get("Item") if str(id).startswith("k-") else None
        return i if i and i["owner"] == self.owner + OWNED else None

    def files(self, item):
        return unpacked(self.s3.get_object(Bucket=self.bucket, Key=item["pack"])["Body"].read())

    def store(self, item, files=None):
        """Write an entry; the head of SKILL.md always agrees with its title and name."""
        if files is not None:
            if "SKILL.md" not in files:
                raise Wrong("缺少 SKILL.md")
            text = files["SKILL.md"].decode(errors="replace")
            fields, body = head(text)
            if not body.strip():
                raise Wrong("请写下具体做法")
            if len(text) > 60_000:
                raise Wrong("SKILL.md 太长，最多 6 万字，长的部分请放到旁边的文件里")
            said = fields.get("description") or item.get("summary") or item["title"]
            files["SKILL.md"] = f"---\nname: {item['name']}\ndescription: {' '.join(said.split())[:900]}\n---\n{body.lstrip()}".encode()
            item |= {"summary": item.get("summary") or said[:400], "roles": roles(files), "size": sum(map(len, files.values()))}
            item["pack"] = f"kit/{item['pk']}/{uuid.uuid4().hex}.tgz"
            self.s3.put_object(Bucket=self.bucket, Key=item["pack"], Body=packed(files), ContentType="application/gzip")
        item["updated"] = now()
        self.table.put_item(Item=item)
        return {k: item.get(k) for k in SHOWN}

    def fresh(self, type, title, name=None):
        if type not in TYPES:
            raise Wrong("请选类型")
        title = " ".join(str(title or "").split())[:40]
        if not title:
            raise Wrong("请起个名字")
        taken = {i["name"] for i in self.list()}
        name = name if name and NAME.fullmatch(str(name)) else slug(name or title)
        while name in taken or name in BUILT_IN:
            name = f"{name[:40]}-{uuid.uuid4().hex[:4]}"
        return {"pk": f"k-{uuid.uuid4().hex}", "sk": "meta", "owner": self.owner + OWNED, "created": now(), "type": type, "title": title, "name": name}

    def connection(self, item, body):
        """A tool is an MCP server on the web; its key is kept here and never shown again."""
        url = str(body.get("url") or item.get("url") or "").strip()[:500]
        host = urlparse(url).hostname or ""
        if not url.startswith("https://") or not host or host == "localhost" or re.fullmatch(r"[\d.]+|.*:.*", host) or host.endswith((".internal", ".local", ".amazonaws.com")):
            raise Wrong("请填 https:// 开头的公开 MCP 地址")
        item["url"] = url
        if "secret" in body:
            header, secret = str(body.get("header") or "Authorization").strip()[:60], str(body["secret"] or "").strip()[:4000]
            if secret and (not re.fullmatch(r"[A-Za-z0-9\-]+", header) or "\n" in secret):
                raise Wrong("密钥的写法有误")
            item["headers"] = {header: secret if " " in secret or header != "Authorization" else f"Bearer {secret}"} if secret else {}

    def create(self, body):
        item = self.fresh(body.get("type"), body.get("title"), body.get("name"))
        item["summary"] = str(body.get("summary") or "").strip()[:400]
        if item["type"] == "tool":
            self.connection(item, body)
            return self.store(item)
        return self.store(item, {"SKILL.md": str(body.get("body") or "").encode()})

    def bring(self, body):
        """From a file of the user's computer."""
        raw = base64.b64decode(str(body.get("data") or ""))
        if not raw or len(raw) > 4_400_000:
            raise Wrong("文件要小于 4 MB；更大的请让创作助手从网址下载后存成技能")
        files = from_upload(str(body.get("name") or ""), raw)
        fields = head(files["SKILL.md"].decode(errors="replace"))[0]
        plain = re.sub(r"\.(zip|md)$", "", str(body.get("name") or "技能"), flags=re.I)
        item = self.fresh(body.get("type") or "skill", body.get("title") or fields.get("title") or fields.get("name") or plain, fields.get("name"))
        return self.store(item, files)

    def keep(self, project, event):
        """What the agent has offered in a project (tool save_reusable)."""
        item = self.fresh(event["type"], event["title"], event["name"])
        old = next((i for i in self.list() if i["name"] == event["name"] and i["type"] == event["type"]), None)
        if old:          # the same thing again: its new version
            item = self.get(old["pk"])
        item |= {"summary": event["summary"], "title": event["title"]}
        raw = self.s3.get_object(Bucket=self.bucket, Key=event["pack"])
        if raw["ContentLength"] <= MAX_BYTES:
            return self.store(item, unpacked(raw["Body"].read()))
        item |= {"pack": f"kit/{item['pk']}/{uuid.uuid4().hex}.tgz", "size": event["size"], "roles": []}          # too large to look into here
        self.s3.copy_object(Bucket=self.bucket, Key=item["pack"], CopySource={"Bucket": self.bucket, "Key": event["pack"]})
        return self.store(item)

    def change(self, item, body):
        for k, n in (("title", 40), ("summary", 400)):
            if str(body.get(k) or "").strip():
                item[k] = str(body[k]).strip()[:n]
        if body.get("type") in ("flow", "skill", "template") and item["type"] != "tool":
            item["type"] = body["type"]
        if item["type"] == "tool":
            self.connection(item, body)
            return self.store(item)
        if not isinstance(body.get("files"), dict):
            return self.store(item)
        files = self.files(item)
        for path, text in list(body["files"].items())[:40]:
            path = posixpath.normpath(str(path))
            if path.startswith(("/", "..")) or not path.endswith(TEXT):
                raise Wrong("不能写这个文件")
            files.pop(path, None) if text is None and path != "SKILL.md" else files.__setitem__(path, str(text)[:200_000].encode())
        return self.store(item, files)

    def detail(self, item):
        out = {k: item.get(k) for k in SHOWN}
        if item["type"] == "tool":
            return {**out, "has_key": bool(item.get("headers"))}
        if int(item.get("size") or 0) > MAX_BYTES:
            return {**out, "files": []}
        files = self.files(item)
        return {**out, "files": [{"path": p, "size": len(b), **({"text": b.decode(errors="replace")} if p.endswith(TEXT) and len(b) < 120_000 else {})} for p, b in sorted(files.items())]}

    def give(self, project, ids):
        """Chosen entries, for the session of a project: it reads nothing but its own partition and folder."""
        chosen = [i for i in map(self.get, dict.fromkeys(ids[:20])) if i]
        for i in chosen:
            entry = {k: i[k] for k in ("type", "name", "title", "url", "headers") if i.get(k)}
            if i["type"] != "tool":
                entry["pack"] = f"work/director/{project}/kit/{i['name']}-{uuid.uuid4().hex[:8]}.tgz"
                self.s3.copy_object(Bucket=self.bucket, Key=entry["pack"], CopySource={"Bucket": self.bucket, "Key": i["pack"]})
            self.table.put_item(Item={**entry, "pk": project, "sk": f"kit#{i['name']}", "id": i["pk"]})
        return chosen


def switched_off(wish):
    """What the user does without, checked: names of built-in skills and of the studio's own tools."""
    wish = wish if isinstance(wish, dict) else {}
    names = lambda k, ok: sorted({str(n) for n in (wish.get(k) or [])[:80] if ok(str(n))})
    return {"skills": names("skills", NAME.fullmatch), "tools": names("tools", SWITCHES.__contains__)}


def brief(items):
    """What a project remembers of the entries it was given."""
    return [{"id": i["pk"], "title": i["title"], "type": i["type"], "name": i["name"]} for i in items]


def spoken(chosen):
    """What has been added, for the agent."""
    skills = [f"- {TYPES[i['type']]}「{i['title']}」：读 .claude/skills/{i['name']}/SKILL.md" for i in chosen if i["type"] != "tool"]
    tools = [f"- 工具「{i['title']}」：mcp__{i['name']}__…" for i in chosen if i["type"] == "tool"]
    return "\n".join(skills + tools)


def flow(kit, wanted, given=()):
    """The chosen flow: a built-in one by name, or an entry of the toolbox."""
    wanted = str(wanted or "")
    if wanted in BUILT_IN:
        return {"name": wanted, "title": {"short-video": "短视频", "short-drama": "短剧", "guofeng-drama": "国风 3D 短剧", "team-production": "团队制作"}[wanted]}
    i = kit.get(wanted)
    return {"name": i["name"], "title": i["title"], "id": i["pk"]} if i and i["type"] in ("flow", "template") else None


def material(events):
    """Everything of a project the user has seen, as material for another one."""
    out = []
    for e in events:
        if e.get("kind") == "show":
            out += [{"link": f, "text": e.get("caption", "")} for f in e.get("files", [])]
        elif e.get("kind") == "video":
            out.append({"link": e["video"], "text": e.get("title", ""), "poster": e.get("thumbnail")})
        elif e.get("kind") == "board":
            out.append({"link": e["film"], "text": f"镜头板第 {int(e['version'])} 版", "poster": (e.get("shots") or [{}])[0].get("poster")})
        elif e.get("kind") == "user":
            out += [{"link": f, "text": "我上传的"} for f in e.get("files") or []]
    seen, unique = set(), []
    for m in reversed(out):
        if m["link"] not in seen:
            seen.add(m["link"])
            unique.append(m)
    return unique[:120]


def borrowed(table, s3, owner, project, links):
    """Copies of files from the user's other projects in the upload folder of this one."""
    out = []
    for link in list(dict.fromkeys(map(str, links)))[:30]:
        m = re.fullmatch(r"/media/director/(p-[0-9a-f\-]+)/([\w\-./%]+)", link)
        source = m and table.get_item(Key={"pk": m[1], "sk": "meta"}).get("Item")
        if not source or source["owner"] != owner or ".." in link:
            continue
        key = f"media/director/{project}/user/{int(time.time() * 1000)}-{posixpath.basename(link)[-80:]}"
        s3.copy_object(Bucket=os.environ["MEDIA_BUCKET"], Key=key, CopySource={"Bucket": os.environ["MEDIA_BUCKET"], "Key": link.lstrip("/")})
        out.append("/" + key)
    return out


def line(runtime, session):
    """A signed address for the live line of one session, good for a minute to open it."""
    region = os.environ["AWS_REGION"]
    url = f"https://bedrock-agentcore.{region}.amazonaws.com/runtimes/{quote(runtime, safe='')}/ws?qualifier=DEFAULT&X-Amzn-Bedrock-AgentCore-Runtime-Session-Id={session}"
    request = AWSRequest(method="GET", url=url, headers={"host": f"bedrock-agentcore.{region}.amazonaws.com"})
    SigV4QueryAuth(boto3.Session().get_credentials().get_frozen_credentials(), "bedrock-agentcore", region, expires=60).add_auth(request)
    return request.url.replace("https://", "wss://", 1)
