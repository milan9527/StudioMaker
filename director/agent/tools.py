"""What the director can do beyond the built-in tools: search, keep sources, show things to the user, publish. Runs in the supervisor, so every path is checked."""
import asyncio
import hashlib
import json
import mimetypes
import os
import re
import tarfile
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import archives
import boto3
from claude_agent_sdk import create_sdk_mcp_server, tool

REGION, BUCKET = os.environ.get("AWS_REGION", "us-east-1"), os.environ["MEDIA_BUCKET"]
AGENT = {"User-Agent": "StudioDirector/1.0 (reference research for films)"}
_s3 = boto3.client("s3", region_name=REGION)
_agentcore = boto3.client("bedrock-agentcore", region_name=REGION)


def _text(value) -> dict:
    return {"content": [{"type": "text", "text": value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=1)}]}


def _fail(message: str) -> dict:
    return {**_text(message), "is_error": True}


def _get(url: str, timeout: int = 40) -> tuple[bytes, str]:
    if not re.match(r"https?://", url):
        raise ValueError("only http(s) links")
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=timeout) as r:
        return r.read(80_000_000), r.headers.get("Content-Type", "")


def _commons(query: str, count: int) -> list[dict]:
    q = urllib.parse.urlencode(dict(action="query", format="json", generator="search", gsrsearch=query, gsrnamespace=6, gsrlimit=count, prop="imageinfo",
                                    iiprop="url|size|extmetadata", iiurlwidth=1600, iiextmetadatafilter="LicenseShortName|Artist|ImageDescription"))
    for wait in (2, 5, 10, 0):
        r = json.loads(_get("https://commons.wikimedia.org/w/api.php?" + q)[0])
        if "error" not in r:
            break
        time.sleep(wait)
    else:
        raise RuntimeError(r["error"].get("info", "")[:160])
    pages = r.get("query", {}).get("pages", {}).values()
    strip = lambda s: re.sub(r"<[^>]+>|\s+", " ", s or "").strip()[:200]
    out = []
    for p in sorted(pages, key=lambda p: p.get("index", 0)):
        i = (p.get("imageinfo") or [None])[0]
        if i:
            m = i.get("extmetadata", {})
            out.append(dict(title=p["title"], image=i.get("thumburl") or i["url"], original=i["url"], size=f"{i['width']}x{i['height']}", page=i.get("descriptionurl"),
                            license=m.get("LicenseShortName", {}).get("value"), author=strip(m.get("Artist", {}).get("value")), about=strip(m.get("ImageDescription", {}).get("value"))))
    return out


def desk(project, home: Path):
    """Access to the files of the project for what is shown to the user."""
    def inside(path: str) -> Path:
        p = (home / path).resolve()
        if not p.is_relative_to(home.resolve()) or not p.is_file():
            raise ValueError(f"no such file in the project: {path}")
        return p

    def upload(path: Path, folder: str) -> str:
        name = re.sub(r"[^\w.\-]+", "_", path.name)
        key = f"media/director/{project.id}/{folder}/{int(time.time() * 1000)}-{name}"
        _s3.upload_file(str(path), BUCKET, key, ExtraArgs={"ContentType": mimetypes.guess_type(path.name)[0] or "application/octet-stream"})
        return "/" + key
    return inside, upload


SOURCE_KINDS = {"history": "史料", "knowledge": "知识", "picture": "图片", "film": "视频"}


def source_cards(project, home: Path, args: dict) -> dict:
    """The found sources as cards for the page: checked, with their pictures uploaded."""
    inside, upload = desk(project, home)
    cards, seen = [], set()
    for c in args.get("sources", [])[:40]:
        card = {k: str(c.get(k) or "").strip()[:n] for k, n in (("id", 8), ("kind", 12), ("title", 120), ("origin", 160), ("finding", 500), ("link", 500), ("license", 120))}
        if not card["id"] or card["id"] in seen or card["kind"] not in SOURCE_KINDS or not card["title"] or not card["finding"]:
            raise ValueError(f"card {card['id'] or '?'}: needs its own id, a kind of {list(SOURCE_KINDS)}, title and finding")
        if card["link"] and not re.match(r"https?://", card["link"]):
            card["link"] = ""
        seen.add(card["id"])
        card |= {"use": "film" if c.get("use") == "film" else "look", "recommended": bool(c.get("recommended", True))}
        if c.get("file"):
            card["picture"] = upload(inside(c["file"]), "sources")
        cards.append(card)
    if not cards:
        raise ValueError("no sources")
    return {"sources": cards, "missing": [str(m)[:200] for m in args.get("missing", [])[:12]], "summary": str(args.get("summary") or "")[:800]}


def server(project, home: Path):
    inside, upload = desk(project, home)

    @tool("web_search", "Search the web (Amazon Bedrock AgentCore Web Search). Best for English sources: facts, dimensions, history, surveys, articles. Returns titles, links and text extracts. "
          "Query up to 200 characters, in English.", {"type": "object", "properties": {"query": {"type": "string"}, "count": {"type": "integer", "minimum": 1, "maximum": 20},
          "domains": {"type": "array", "items": {"type": "string"}, "description": "only these domains"}}, "required": ["query"]})
    async def web_search(a):
        args = dict(webSearchId="web-search.v1", searchQuery=a["query"][:200], maxResults=a.get("count", 8))
        if a.get("domains"):
            args["filters"] = {"domainFilter": {"include": a["domains"]}}
        try:
            r = await asyncio.to_thread(lambda: _agentcore.invoke_web_search(**args))
        except Exception as e:
            return _fail(f"web search failed: {e}")
        return _text([dict(title=x.get("title"), url=x.get("url"), date=str(x.get("publishedDate") or "")[:10], text=(x.get("text") or "")[:1800]) for x in r["results"]])

    @tool("duckduckgo", "Search with DuckDuckGo: text (any language, good for Chinese) or images. Image results have no licence information: use them to look and compare; for pictures that go into "
          "the film or are turned into models prefer commons_images.", {"type": "object", "properties": {"query": {"type": "string"}, "kind": {"type": "string", "enum": ["text", "images"]},
          "count": {"type": "integer", "minimum": 1, "maximum": 40}, "region": {"type": "string", "description": "e.g. cn-zh, us-en"}}, "required": ["query"]})
    async def duckduckgo(a):
        from ddgs import DDGS

        def go(engine):
            with DDGS(timeout=15) as d:
                return (d.images if a.get("kind") == "images" else d.text)(a["query"], region=a.get("region", "us-en"), max_results=a.get("count", 12), backend=engine)
        for engine in ("duckduckgo", "auto"):      # DuckDuckGo turns cloud addresses away at times; the same library then asks other engines
            try:
                return _text({"engine": engine if engine != "auto" else "others (DuckDuckGo refused)", "results": await asyncio.to_thread(go, engine)})
            except Exception as e:
                error = e
        return _fail(f"no result: {error}")

    @tool("commons_images", "Pictures on Wikimedia Commons with author and licence: photographs, old engravings, drawings, maps. Try English and Chinese names, 'Category' names and names of details.",
          {"type": "object", "properties": {"query": {"type": "string"}, "count": {"type": "integer", "minimum": 1, "maximum": 50}}, "required": ["query"]})
    async def commons_images(a):
        try:
            return _text(await asyncio.to_thread(_commons, a["query"], a.get("count", 20)))
        except Exception as e:
            return _fail(f"commons failed: {e}")

    @tool("archives", "Search open collections, all free: papers (scholarly works with abstracts and free full texts), old_texts (Chinese historical texts on Wikisource; query in traditional Chinese finds more), "
          "books (scanned books before 1950, Internet Archive; one to three English words), museums (Metropolitan, Cleveland, Chicago: objects with free pictures, dates, materials and sizes; good for props, clothes, vessels), "
          "old_photographs (Library of Congress), films (moving pictures: Wikimedia Commons, Internet Archive). Every result says where it is from and, where known, what the licence allows.",
          {"type": "object", "properties": {"where": {"type": "string", "enum": list(archives.COLLECTIONS)}, "query": {"type": "string"}, "count": {"type": "integer", "minimum": 1, "maximum": 25}}, "required": ["where", "query"]})
    async def search_archives(a):
        try:
            return _text(await asyncio.to_thread(archives.COLLECTIONS[a["where"]], a["query"][:200], a.get("count", 8)))
        except Exception as e:
            return _fail(f"{a['where']} failed: {e}")

    @tool("propose_sources", "Lay the sources you have found before the user as cards they can tick, and wait for their choice. Use it once at the end of the research when the user wants to see the sources first. "
          "Returns which ones they accept, reject, and what they still miss.", {"type": "object", "properties": {
              "summary": {"type": "string", "description": "2-3 sentences in the user's language: what the research has shown, what surprised you, where sources contradict each other"},
              "sources": {"type": "array", "maxItems": 40, "items": {"type": "object", "properties": {"id": {"type": "string", "description": "S1, S2 ..."}, "kind": {"type": "string", "enum": list(SOURCE_KINDS)},
                  "title": {"type": "string"}, "origin": {"type": "string", "description": "author or institution, year"}, "finding": {"type": "string", "description": "in the user's language, one or two sentences: what exactly it tells or shows, and what in the film it is good for"},
                  "link": {"type": "string"}, "license": {"type": "string"}, "use": {"type": "string", "enum": ["film", "look"], "description": "film: the licence allows it in the film or as basis of a model; look: only for looking"},
                  "file": {"type": "string", "description": "picture of it in the project, JPEG up to 1200 px"}, "recommended": {"type": "boolean"}}, "required": ["id", "kind", "title", "origin", "finding", "use", "recommended"]}},
              "missing": {"type": "array", "items": {"type": "string"}, "description": "what you looked for and did not find, in the user's language"}}, "required": ["summary", "sources"]})
    async def propose_sources(a):
        return _text(getattr(project, "choice", None) or "The page did not show the cards. Show the sources in a message and ask with AskUserQuestion.")          # the choice is made in server.py, permission()

    @tool("save_reference", "Download a picture or document into the project's ref/ folder and record where it comes from. Always use this for reference pictures: the list of sources is part of the "
          "film. note: what it shows and what it proves.", {"type": "object", "properties": {"url": {"type": "string"}, "name": {"type": "string", "description": "file name without folder"},
          "page": {"type": "string"}, "author": {"type": "string"}, "license": {"type": "string"}, "note": {"type": "string"}}, "required": ["url", "name", "note"]})
    async def save_reference(a):
        name = re.sub(r"[^\w.\-\u4e00-\u9fff]+", "_", Path(a["name"]).name)[:90]
        target = home / "ref" / name
        for attempt in range(4):
            try:
                body, kind = await asyncio.to_thread(_get, a["url"])
                break
            except urllib.error.HTTPError as e:
                wait = int(e.headers.get("Retry-After") or 15)
                if e.code not in (429, 503) or wait > 90 or attempt == 3:
                    return _fail(f"HTTP {e.code}" + (f"; the site asks to wait {wait} s, so do something else first and come back" if e.code == 429 else ""))
                await asyncio.sleep(wait + 1)
            except Exception as e:
                if attempt == 3:
                    return _fail(str(e))
                await asyncio.sleep(4)
        if "text/html" in kind and not name.endswith((".html", ".txt")):
            return _fail("this link is a web page, not a file")
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(body)
        book = home / "ref" / "sources.json"
        entries = json.loads(book.read_text()) if book.exists() else {}
        entries[name] = {k: a.get(k, "") for k in ("url", "page", "author", "license", "note")}
        book.write_text(json.dumps(entries, ensure_ascii=False, indent=1))
        return _text(f"saved ref/{name}, {len(body) // 1024} KB")

    @tool("show_user", "Show pictures, sound or video files of the project to the user, with a short caption in the user's language. Do this at every milestone and before every question about "
          "something visible. Up to 12 files; pictures best as JPEG up to 1600 px.", {"type": "object", "properties": {"files": {"type": "array", "items": {"type": "string"}},
          "caption": {"type": "string"}}, "required": ["files", "caption"]})
    async def show_user(a):
        try:
            links = [await asyncio.to_thread(upload, inside(f), "show") for f in a["files"][:12]]
        except Exception as e:
            return _fail(str(e))
        project.event("show", caption=a["caption"], files=links)
        return _text("shown")

    @tool("save_model", "Show the user a version of a 3D model and offer it for the model library, where all their projects can use it. The page shows it as a model they can turn round. First make "
          "models/NAME with bench.py pack. In a workbench project call it after every change; in a film project once for each finished building, scene, prop or creature that is worth using again.",
          {"type": "object", "properties": {"name": {"type": "string", "description": "folder in models/; the same name again makes the next version"}, "title": {"type": "string", "description": "name for the user, in their language, up to 20 characters"},
           "type": {"type": "string", "enum": ["building", "scene", "prop", "nature", "sculpture"]}, "about": {"type": "string", "description": "for the library, in the user's language, 1-2 sentences: what it is, style and period, what it is based on or that it is invented"},
           "note": {"type": "string", "description": "from the second version on, in the user's language: what has changed"},
           "sources": {"type": "array", "items": {"type": "string"}, "description": "one line per picture or text it is based on: title, author, licence, link; and what is inferred"}}, "required": ["name", "title", "type", "about"]})
    async def save_model(a):
        name = a["name"]
        if not re.fullmatch(r"[A-Za-z0-9_\-]{1,40}", name):
            return _fail("name: latin letters, digits, - and _ only")
        folder = f"models/{name}"
        try:
            info = json.loads(inside(f"{folder}/info.json").read_text())
            pictures = [f"{folder}/p{n}.jpg" for n in range(1, 5) if (home / folder / f"p{n}.jpg").is_file()]
            if not pictures:
                return _fail("no pictures: run bench.py pack without --no-pictures")
            version = int((project.meta.get("versions") or {}).get(name, 0)) + 1
            web, blend, *shown = await asyncio.gather(*(asyncio.to_thread(upload, inside(f), f"models/{name}") for f in (f"{folder}/web.glb", f"{folder}/model.blend", *pictures)))
        except Exception as e:
            return _fail(str(e))
        project.set(versions={**(project.meta.get("versions") or {}), name: version}, **({"thumbnail": shown[0]} if project.meta.get("mode") == "model" else {}))
        project.event("model", name=name, title=a["title"][:40], type=a["type"], about=a["about"][:600], note=a.get("note", "")[:1200], sources=a.get("sources", [])[:40], version=version, web=web, blend=blend, pictures=shown, info=info)
        return _text(f"version {version} is on the page")

    @tool("show_board", "Put the film on the page shot by shot (out/board.json, written by film/edit.py), where the user plays each shot and changes camera, light, length, words. Call it after every cut: the draft of the whole film, "
          "after each round of changes, and the finished film.", {"type": "object", "properties": {"note": {"type": "string", "description": "in the user's language: what is new in this version"}}, "required": ["note"]})
    async def show_board(a):
        try:
            board = json.loads(inside("out/board.json").read_text())
            known, now = dict(project.meta.get("board_files") or {}), {}

            async def link(path: str, folder: str) -> str:          # what has not changed stays where it is
                f = inside(path)
                digest = (await asyncio.to_thread(lambda: hashlib.sha256(f.read_bytes()).hexdigest()))[:24]
                now[digest] = known.get(digest) or await asyncio.to_thread(upload, f, folder)
                return now[digest]
            shots = []
            for s in board["shots"][:80]:
                shot = {k: s[k] for k in ("id", "kind", "about", "at", "seconds", "dissolve", "label", "state", "lines", "look", "camera") if k in s}
                shot["video"], shot["poster"] = await asyncio.gather(link(s["video"], "board"), link(s["poster"], "board"))
                if s.get("stage"):
                    shot["stage"] = await link(s["stage"], "stages")
                shots.append(shot)
            if not shots:
                raise ValueError("the board has no shots")
            film = await link(board["film"], "board")
        except Exception as e:
            return _fail(f"{type(e).__name__}: {e}. Run film/edit.py (draft) first; it ends with f.go(...).")
        version = int(project.meta.get("board") or 0) + 1
        project.set(board=version, board_files=now, thumbnail=project.meta.get("thumbnail") or shots[len(shots) // 2]["poster"])
        project.event("board", version=version, stage=board["stage"], seconds=board["seconds"], size=board.get("size") or [1920, 1080], film=film, shots=shots, note=a["note"][:800])
        return _text(f"board {version} is on the page" + ("" if all(s.get("about") for s in shots) else ". Some shots have no 'about': the user sees only their number."))

    @tool("publish", "Hand over the finished film. Only after the final checks. sources: a Markdown file that says what each scene is based on, what is inferred, and who made the pictures.",
          {"type": "object", "properties": {"video": {"type": "string"}, "thumbnail": {"type": "string"}, "sources": {"type": "string"}, "title": {"type": "string"},
           "summary": {"type": "string", "description": "2-4 sentences for the user, in the user's language, including what is inferred"}}, "required": ["video", "thumbnail", "title", "summary"]})
    async def publish(a):
        try:
            video, thumb = [await asyncio.to_thread(upload, inside(a[k]), "film") for k in ("video", "thumbnail")]
            sources = await asyncio.to_thread(upload, inside(a["sources"]), "film") if a.get("sources") else ""
        except Exception as e:
            return _fail(str(e))
        project.event("video", title=a["title"], summary=a["summary"], video=video, thumbnail=thumb, sources=sources)
        project.set(title=a["title"], video=video, thumbnail=thumb, published=time.time())
        return _text("published")

    @tool("save_reusable", "Offer the user a way of working from this project for their toolbox, where every later project can use it. First write .claude/skills/NAME/SKILL.md (skill make-reusable) with all scripts and files it needs beside it. "
          "flow: the whole way from idea to film; skill: how to do one thing; template: a flow together with the scenes, styles, sounds of this film, to be filled with new content.",
          {"type": "object", "properties": {"name": {"type": "string", "description": "folder in .claude/skills"}, "type": {"type": "string", "enum": ["flow", "skill", "template"]}, "title": {"type": "string", "description": "in the user's language, up to 20 characters"},
           "summary": {"type": "string", "description": "in the user's language, one or two sentences: what it is good for and what one has to give it"}}, "required": ["name", "type", "title", "summary"]})
    async def save_reusable(a):
        name = a["name"]
        folder = home / ".claude/skills" / name
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_\-]{0,47}", name) or not (folder / "SKILL.md").is_file():
            return _fail("no .claude/skills/NAME/SKILL.md (latin letters, digits, - and _)")
        files = [f for f in sorted(folder.rglob("*")) if f.is_file() and not f.is_symlink() and "__pycache__" not in f.parts]
        size = sum(f.stat().st_size for f in files)
        if size > 200_000_000 or len(files) > 600:
            return _fail(f"{size // 2**20} MB in {len(files)} files: at most 200 MB and 600 files. Leave out what can be made again")
        body = (folder / "SKILL.md").read_text()
        if len(body) > 60_000 or not re.match(r"---\nname: " + re.escape(name) + r"\ndescription: .+", body):
            return _fail("SKILL.md must begin with ---, name: NAME, description: ... and have at most 60000 characters")
        with tempfile.NamedTemporaryFile(suffix=".tgz") as t:
            def pack():
                with tarfile.open(t.name, "w:gz") as archive:
                    for f in files:
                        archive.add(f, str(f.relative_to(folder)))
                key = f"work/director/{project.id}/kit-{int(time.time() * 1000)}.tgz"
                _s3.upload_file(t.name, BUCKET, key)
                return key
            key = await asyncio.to_thread(pack)
        project.event("kit", name=name, type=a["type"], title=a["title"][:40], summary=a["summary"][:400], body=body, pack=key, size=size, files=[{"path": str(f.relative_to(folder)), "size": f.stat().st_size} for f in files][:200])
        return _text("offered; the user puts it into the toolbox with one click")

    return create_sdk_mcp_server("studio", tools=[web_search, duckduckgo, commons_images, search_archives, propose_sources, save_reference, show_user, save_model, show_board, publish, *([save_reusable] if project.meta.get("mode") == "free" else [])])
