"""Forward pages for events that have ended, so an old link or a search result never lands on "not found".

GitHub Pages can't send a server redirect, so each ended event gets a tiny page at its old address that
forwards at once (an instant meta refresh, which Google treats as a permanent redirect) to the most useful
live page: its ministry page if that still exists, otherwise the events list. The pages say noindex and
point their canonical at the destination, so none of them can be listed in search on its own.

Memory: every build publishes redirects.json with every event address it has ever seen and where it should
go once it ends. The next build reads the live copy back, so the list keeps itself. data/past-pages.json
seeds the addresses from before this existed. Entries not seen for a year are dropped.
"""
import datetime as dt, html, json, os, re, urllib.request
from pathlib import Path

KEEP_DAYS = 365
DATED = re.compile(r"^(?P<base>.+)-(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)-\d{1,2}$")


def _previous(site_url):
    if not site_url or os.environ.get("NO_PREVIOUS_REDIRECTS"):
        return {}
    try:
        with urllib.request.urlopen(site_url + "/redirects.json", timeout=15) as r:
            return json.load(r).get("pages", {})
    except Exception as e:  # first run, or the live site unreachable: start from the seed
        print("redirects: no earlier redirects.json (", e, ")")
        return {}


def _stub(to, site_url):
    abs_to = (site_url or "") + to
    t = html.escape(to, quote=True)
    a = html.escape(abs_to, quote=True)
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>This event has ended</title>
<meta name="robots" content="noindex">
<link rel="canonical" href="{a}">
<meta http-equiv="refresh" content="0; url={t}">
<script>location.replace({json.dumps(to)} + location.hash)</script>
</head><body><p>This event has ended. <a href="{t}">See what's coming up</a>.</p></body></html>
'''


def write(dist, events, ministry_path, site_url, root=None):
    """dist: output folder. events: the live events. ministry_path(ev) -> "/m/x/" or None.
    Returns how many forward pages were written."""
    dist = Path(dist)
    root = Path(root) if root else Path(__file__).resolve().parent
    today = dt.date.today().isoformat()
    seed = json.loads((root / "data" / "past-pages.json").read_text()).get("pages", {})
    pages = {k: {"to": v, "seen": today} for k, v in seed.items()}
    for k, v in _previous(site_url).items():
        if isinstance(v, dict) and v.get("to", "").startswith("/"):
            pages[k] = v
    for ev in events:  # remember every live event and where it should go once it ends
        pages[ev["slug"]] = {"to": ministry_path(ev) or "/", "seen": today}
    for p in dist.glob("m/*/index.html"):
        pages[f"m/{p.parent.name}"] = {"to": "/", "seen": today}

    cutoff = (dt.date.today() - dt.timedelta(days=KEEP_DAYS)).isoformat()
    pages = {k: v for k, v in pages.items() if v.get("seen", today) >= cutoff and re.fullmatch(r"(m/)?[a-z0-9-]+", k)}
    live = lambda path: path == "/" or (dist / path.strip("/") / "index.html").exists()

    written = 0
    for slug, v in sorted(pages.items()):
        out = dist / slug / "index.html"
        if out.exists():
            continue  # still live
        to = v["to"]
        m = DATED.match(slug)  # a one-off date of a weekly event goes to that event's page
        if m and live(f"/{m['base']}/"):
            to = f"/{m['base']}/"
        if not live(to):
            to = "/"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(_stub(to, site_url))
        written += 1

    (dist / "redirects.json").write_text(json.dumps({"built": today, "pages": pages}, indent=1, sort_keys=True))
    return written
