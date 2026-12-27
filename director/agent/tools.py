"""What the director can do beyond the built-in tools: search, keep sources, show things to the user, publish. Runs in the supervisor, so every path is checked."""
import asyncio
import json
import mimetypes
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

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


def server(project, home: Path):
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
        owner = home.stat().st_uid
        for p in (target.parent, target, book):
            os.chown(p, owner, owner)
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

    return create_sdk_mcp_server("studio", tools=[web_search, duckduckgo, commons_images, save_reference, show_user, publish])
