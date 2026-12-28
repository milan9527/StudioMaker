"""Open collections for research: papers, old texts, museum objects, historic photographs, films. All free and without a key; every result says what may be done with it."""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

AGENT = {"User-Agent": "StudioDirector/1.0 (reference research for films)", "Accept": "application/json"}
FREE = re.compile(r"public ?domain|publicdomain|cc0|cc[- ]by(?!-n)|creativecommons\.org/(licenses/by(-sa)?/|publicdomain)|no known (copyright|restrictions)", re.I)
strip = lambda s, n=300: re.sub(r"<[^>]+>|\s+", " ", str(s or "")).strip()[:n]


def usable(licence: str) -> str:
    return "may appear in the film or become a model, with credit" if FREE.search(licence or "") else "only for looking"


def _json(url: str, **query):
    url += ("?" + urllib.parse.urlencode(query, doseq=True)) if query else ""
    for wait in (3, 9, 0):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=30) as r:
                data = json.loads(r.read())
            if isinstance(data, dict) and "error" in data and "busy" in json.dumps(data["error"]):
                raise urllib.error.HTTPError(url, 503, "busy", None, None)
            return data
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503) or not wait:
                raise
            time.sleep(wait)


def papers(query: str, count: int) -> list[dict]:
    """Scholarly works with abstract and, where there is one, a free full text."""
    try:
        works = _json("https://api.openalex.org/works", search=query, **{"per-page": count})["results"]
    except Exception:
        found = _json("https://api.crossref.org/works", query=query, rows=count)["message"]["items"]
        return [dict(title=strip((w.get("title") or [""])[0]), author=", ".join(f"{a.get('given', '')} {a.get('family', '')}".strip() for a in w.get("author", [])[:4]), year=(w.get("issued", {}).get("date-parts") or [[None]])[0][0],
                     published_in=strip((w.get("container-title") or [""])[0]), link=w.get("URL"), about=strip(w.get("abstract"), 900)) for w in found]
    out = []
    for w in works:
        words = sorted((at, word) for word, places in (w.get("abstract_inverted_index") or {}).items() for at in places)
        out.append(dict(title=strip(w.get("title")), author=", ".join(a["author"]["display_name"] for a in w.get("authorships", [])[:4]), year=w.get("publication_year"), cited=w.get("cited_by_count"),
                        published_in=(((w.get("primary_location") or {}).get("source")) or {}).get("display_name"), link=w.get("doi") or w.get("id"), free_text=(w.get("open_access") or {}).get("oa_url"), about=" ".join(x for _, x in words)[:900]))
    return out


def old_texts(query: str, count: int) -> list[dict]:
    """Chinese historical texts on Wikisource."""
    r = _json("https://zh.wikisource.org/w/api.php", action="query", format="json", list="search", srsearch=query, srlimit=count)
    return [dict(title=x["title"], link="https://zh.wikisource.org/wiki/" + urllib.parse.quote(x["title"]), passage=strip(x.get("snippet"), 400), length=x.get("wordcount"),
                 full_text="https://zh.wikisource.org/w/index.php?action=raw&title=" + urllib.parse.quote(x["title"])) for x in r["query"]["search"]]


def museums(query: str, count: int) -> list[dict]:
    """Objects with free pictures in the Metropolitan Museum, the Cleveland Museum of Art and the Art Institute of Chicago."""
    each, out, problems = max(2, count // 3), [], []

    def met():
        base = "https://collectionapi.metmuseum.org/public/collection/"
        ids = (_json(base + "v1.1/search", q=query, hasImages="true", isPublicDomain="true").get("objectIDs") or [])[:each * 2]
        for o in (_json(f"{base}v1/objects/{i}") for i in ids):
            if o.get("isPublicDomain") and o.get("primaryImage"):
                yield dict(title=o["title"], museum="The Metropolitan Museum of Art", date=o.get("objectDate"), culture=o.get("culture"), material=o.get("medium"), size=o.get("dimensions"), image=o["primaryImage"], more_images=o.get("additionalImages", [])[:4], link=o.get("objectURL"), license="CC0")

    def cleveland():
        for o in _json("https://openaccess-api.clevelandart.org/api/artworks/", q=query, cc0=1, has_image=1, limit=each)["data"]:
            images = o.get("images") or {}
            yield dict(title=o.get("title"), museum="The Cleveland Museum of Art", date=o.get("creation_date"), culture=(o.get("culture") or [""])[0], material=o.get("technique"), size=o.get("measurements"), image=(images.get("print") or images.get("web") or {}).get("url"), link=o.get("url"), license="CC0", about=strip(o.get("description"), 400))

    def chicago():
        fields = "id,title,image_id,is_public_domain,date_display,place_of_origin,medium_display,dimensions"
        for o in _json("https://api.artic.edu/api/v1/artworks/search", q=query, limit=each * 2, fields=fields)["data"]:
            if o.get("is_public_domain") and o.get("image_id"):
                yield dict(title=o["title"], museum="The Art Institute of Chicago", date=o.get("date_display"), culture=o.get("place_of_origin"), material=o.get("medium_display"), size=o.get("dimensions"), image=f"https://www.artic.edu/iiif/2/{o['image_id']}/full/1686,/0/default.jpg", link=f"https://www.artic.edu/artworks/{o['id']}", license="CC0")
    for source in (met, cleveland, chicago):
        try:
            for n, o in enumerate(source()):
                if n < each:
                    out.append(o)
        except Exception as e:
            problems.append({"not_available": source.__name__, "why": str(e)[:120]})
    return out + problems


def old_photographs(query: str, count: int) -> list[dict]:
    """Photographs, prints and drawings of the Library of Congress."""
    r = _json("https://www.loc.gov/photos/", q=query, fo="json", c=count)
    return [dict(title=strip(x.get("title")), date=x.get("date"), author=", ".join(x.get("contributor") or [])[:120], about=strip(" ".join(x.get("description") or []), 300), image=(x.get("image_url") or [None])[-1], link=x.get("id"),
                 license=(rights := strip((x.get("item") or {}).get("rights_advisory") or (x.get("rights") or [""])[0] if x.get("rights") or x.get("item") else "", 160)) or "see the page: many are in the public domain", use=usable(rights)) for x in r.get("results", []) if x.get("image_url")]


def films(query: str, count: int) -> list[dict]:
    """Moving pictures: Wikimedia Commons and the Internet Archive."""
    out = []
    try:
        r = _json("https://commons.wikimedia.org/w/api.php", action="query", format="json", generator="search", gsrsearch=f"filetype:video {query}", gsrnamespace=6, gsrlimit=count, prop="videoinfo", viprop="url|size|extmetadata|derivatives")
        for p in sorted(r.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0)):
            i = (p.get("videoinfo") or [None])[0]
            if i:
                m = i.get("extmetadata", {})
                licence = m.get("LicenseShortName", {}).get("value", "")
                out.append(dict(title=p["title"], file=i["url"], seconds=round(i.get("duration") or 0), size=f"{i.get('width')}x{i.get('height')}", author=strip(m.get("Artist", {}).get("value"), 120), about=strip(m.get("ImageDescription", {}).get("value")), link=i.get("descriptionurl"), license=licence, use=usable(licence)))
    except Exception as e:
        out.append({"not_available": "Wikimedia Commons", "why": str(e)[:120]})
    r = _json("https://archive.org/advancedsearch.php", q=f"({query}) AND mediatype:movies AND licenseurl:*", **{"fl[]": ["identifier", "title", "licenseurl", "year", "description", "creator"]}, rows=count, output="json")
    return out + [dict(title=d.get("title"), year=d.get("year"), author=strip(d.get("creator"), 120), about=strip(d.get("description")), link=f"https://archive.org/details/{d['identifier']}", files=f"https://archive.org/metadata/{d['identifier']}/files", license=d.get("licenseurl"), use=usable(d.get("licenseurl") or "")) for d in r["response"]["docs"]]


def books(query: str, count: int) -> list[dict]:
    """Scanned old books, albums and reports in the Internet Archive. Every word must occur: one to three words find most."""
    r = _json("https://archive.org/advancedsearch.php", q=f"({' AND '.join(query.split())}) AND mediatype:texts AND year:[1500 TO 1950]", **{"fl[]": ["identifier", "title", "year", "creator", "description"]}, rows=count, output="json")
    return [dict(title=d.get("title"), year=d.get("year"), author=strip(d.get("creator"), 120), about=strip(d.get("description")), link=f"https://archive.org/details/{d['identifier']}", page_pictures=f"https://archive.org/download/{d['identifier']}/page/n10_w1600.jpg (n = number of the page)",
                 full_text=f"https://archive.org/download/{d['identifier']}/{d['identifier']}_djvu.txt", license="public domain if the author died long enough ago: check") for d in r["response"]["docs"]]


COLLECTIONS = {"papers": papers, "old_texts": old_texts, "books": books, "museums": museums, "old_photographs": old_photographs, "films": films}
