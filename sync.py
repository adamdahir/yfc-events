#!/usr/bin/env python3
"""Pull public events from Planning Center Calendar and write data/events.json for build.py.

Auth: a Planning Center personal access token, passed as environment variables
  PCO_APP_ID  the token's Application ID
  PCO_SECRET  the token's Secret

What counts as public: visible in Church Center (Published or Featured) and approved.
Featured = Planning Center's own "Featured" Church Center setting.
Ministry = the event's tag from the Planning Center tag group named "Ministry" (MINISTRY_TAG_GROUP to change it).
  A ministry already in data/site.json uses its color and shape; a brand-new one is given a color and an unused
  shape automatically by build.py, so adding a ministry in Planning Center needs no other change.

  python3 sync.py                      # live
  python3 sync.py --fixture tests/pco  # offline, from saved API responses (events.json + instances/<id>.json)
"""
import base64, datetime as dt, html, json, os, re, sys, urllib.request, urllib.parse
from collections import OrderedDict
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).parent
API = "https://api.planningcenteronline.com/calendar/v2"
TZ = ZoneInfo("America/Los_Angeles")
INSTANCES_PER_EVENT = 12
DOW = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
RRDAY = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]


# ---------- fetching ----------
def get(url):
    tok = base64.b64encode(f"{os.environ['PCO_APP_ID']}:{os.environ['PCO_SECRET']}".encode()).decode()
    req = urllib.request.Request(url, headers={"Authorization": f"Basic {tok}", "X-PCO-API-Version": "2022-07-07",
                                               "User-Agent": "yfc-events-sync"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def fetch_live():
    q = urllib.parse.urlencode({"where[visible_in_church_center]": "true", "filter": "future",
                                "include": "tags", "per_page": 100})
    url, events, included = f"{API}/events?{q}", [], []
    while url:
        page = get(url)
        events += page["data"]; included += page.get("included", [])
        url = page.get("links", {}).get("next")
    groups = get(f"{API}/tag_groups?include=tags&per_page=100")
    instances = {}
    for ev in events:
        q = urllib.parse.urlencode({"filter": "future", "order": "starts_at", "per_page": INSTANCES_PER_EVENT})
        instances[ev["id"]] = get(f"{API}/events/{ev['id']}/event_instances?{q}")["data"]
    return events, included, instances, groups

def fetch_fixture(folder):
    f = Path(folder)
    page = json.loads((f / "events.json").read_text())
    instances = {ev["id"]: json.loads((f / "instances" / f"{ev['id']}.json").read_text())["data"] for ev in page["data"]}
    groups = json.loads((f / "tag_groups.json").read_text()) if (f / "tag_groups.json").exists() else {"data": [], "included": []}
    return page["data"], page.get("included", []), instances, groups

def ministry_tags(groups):
    """{tag id: tag name} for tags in the Ministry tag group, or None if there is no such group."""
    want = os.environ.get("MINISTRY_TAG_GROUP", "Ministry").lower()
    g = next((g for g in groups.get("data", []) if g["attributes"].get("name", "").strip().lower() in (want, want + "s")), None)
    if not g: return None
    ids = {t["id"] for t in g.get("relationships", {}).get("tags", {}).get("data", [])}
    return {t["id"]: t["attributes"]["name"] for t in groups.get("included", []) if t["type"] == "Tag" and t["id"] in ids}


# ---------- shaping ----------
def text_from_html(s):
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>", "\n", s or "")
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    return re.sub(r"\n{2,}", "\n", re.sub(r"[ \t]+", " ", s)).strip()

def slugify(s):
    s = s.lower().replace("@", "at").replace("'", "").replace("\u2019", "")
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", s)).strip("-")

def fmt_time(t):
    h = t.hour % 12 or 12
    return f"{h}:{t.minute:02d} {'AM' if t.hour < 12 else 'PM'}"

def times_line(ts):
    if len(ts) > 1 and all((t.hour < 12) == (ts[0].hour < 12) for t in ts):
        return " & ".join(fmt_time(t).rsplit(" ", 1)[0] for t in ts[:-1]) + " & " + fmt_time(ts[-1])
    return " & ".join(fmt_time(t) for t in ts)

def local(iso):
    return dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(TZ).replace(tzinfo=None)

def weekly_pattern(starts):
    """Return the weekday index if the dates look like a weekly series, else None."""
    days = sorted({s.date() for s in starts})
    if len(days) < 3: return None
    if len({d.weekday() for d in days}) != 1: return None
    if any((b - a).days % 7 for a, b in zip(days, days[1:])): return None
    return days[0].weekday()

def shape(events, included, instances, site, groups=None):
    tag_names = {t["id"]: t["attributes"].get("name", "") for t in included if t["type"] == "Tag"}
    keys = {k.lower(): k for k in site["ministries"]}
    labels = {v["label"].lower(): k for k, v in site["ministries"].items()}
    mtags = ministry_tags(groups or {})
    new_labels = {}
    out, seen = [], set()
    for ev in events:
        a = ev["attributes"]
        if a.get("approval_status", "A") != "A" or not a.get("visible_in_church_center", True):
            continue
        insts = instances.get(ev["id"], [])
        if not insts: continue
        tag_ids = [t["id"] for t in ev.get("relationships", {}).get("tags", {}).get("data", [])]
        tags = [tag_names.get(i, "") for i in tag_ids]
        ministry = None
        if mtags is not None:
            names = [mtags[i] for i in tag_ids if i in mtags]
            if names:
                n = names[0].strip()
                ministry = keys.get(n.lower()) or labels.get(n.lower()) or slugify(n)
                if ministry not in site["ministries"]: new_labels[ministry] = n
        if not ministry:
            ministry = next((keys.get(t.lower()) or labels.get(t.lower()) for t in tags if (t.lower() in keys or t.lower() in labels)), "general")
        all_day = all(i["attributes"].get("all_day_event") for i in insts)
        rows = []
        for i in insts:
            ia = i["attributes"]
            s, e = local(ia["starts_at"]), local(ia["ends_at"])
            rows.append({"start": s.strftime("%Y-%m-%d") if all_day else s.strftime("%Y-%m-%dT%H:%M"),
                         "end": (e + dt.timedelta(days=1)).strftime("%Y-%m-%d") if all_day else e.strftime("%Y-%m-%dT%H:%M"),
                         "_s": s, "_loc": ia.get("location") or ""})
        starts = [r["_s"] for r in rows]
        wd = weekly_pattern(starts)
        first_day = [r for r in rows if r["_s"].date() == starts[0].date()]
        times = [r["_s"].time() for r in first_day]
        loc_raw = rows[0]["_loc"]
        name, _, addr = loc_raw.partition(" - ")
        slug = slugify(a["name"])
        if slug in seen: slug = f"{slug}-{ev['id']}"
        seen.add(slug)
        item = OrderedDict(slug=slug, name=a["name"].strip(), ministry=ministry, featured=bool(a.get("featured")),
                           summary=(a.get("summary") or "").strip(), description=text_from_html(a.get("description")) or (a.get("summary") or "").strip(),
                           instances=[{"start": r["start"], "end": r["end"]} for r in rows],
                           location=name.strip() or ("At home" if not loc_raw else loc_raw), address=addr.strip(),
                           also=[], pco_id=ev["id"], image_url=a.get("image_url"), registration_url=a.get("registration_url"))
        if all_day: item["all_day"] = True
        if any(t.strip().lower() in ("canceled", "cancelled") for t in tags):
            item["canceled"] = True
        if wd is not None:
            item["recurrence"] = {"freq": "WEEKLY", "byday": RRDAY[wd], "label": DOW[wd][:3].upper()}
            item["when_line"] = f"Every {DOW[wd]}"
        else:
            d = starts[0]
            item["when_line"] = f"{DOW[d.weekday()][:3]}, {MON[d.month-1]} {d.day}" + (" · Two services" if len(first_day) == 2 else "")
        item["when_detail"] = "All day" if all_day else times_line(times)
        if not item["summary"]:
            item["summary"] = item["when_detail"]
        out.append(item)
    return out, new_labels

def mark_changes(events, prev_url):
    """Compare with what the live site published last time. If an event's times or place changed,
    stamp it 'changed_on' so the site can show "Updated" for a week. Nothing is stored anywhere else:
    the live site's own data.json is the memory."""
    today = dt.datetime.now(TZ).date()
    try:
        with urllib.request.urlopen(urllib.request.Request(prev_url, headers={"User-Agent": "yfc-events-sync"}), timeout=20) as r:
            prev = {e["slug"]: e for e in json.load(r)["events"]}
    except Exception as e:
        print("sync: no previous data to compare with (", e, ")"); return
    for ev in events:
        p = prev.get(ev["slug"])
        if not p: continue
        def by_date(x):
            out = {}
            for i in x["instances"]:
                out.setdefault(i["start"][:10], set()).add(i["start"])
            return out
        pd, cd = by_date(p), by_date(ev)
        if ev.get("recurrence"):
            last = max(pd) if pd else ""
            moved = any(d <= last and (d not in pd or cd[d] != pd[d]) for d in cd)
        else:
            moved = cd != pd
        if (moved or (p["location"], p["address"]) != (ev["location"], ev["address"])) and not p.get("canceled"):
            ev["changed_on"] = today.isoformat()
        elif p.get("changed_on") and (today - dt.date.fromisoformat(p["changed_on"])).days < 7:
            ev["changed_on"] = p["changed_on"]

def main():
    site = json.loads((ROOT / "data/site.json").read_text())
    if "--fixture" in sys.argv:
        events, included, instances, groups = fetch_fixture(sys.argv[sys.argv.index("--fixture") + 1])
    else:
        events, included, instances, groups = fetch_live()
    shaped, new_labels = shape(events, included, instances, site, groups)
    if not shaped:
        sys.exit("sync: Planning Center returned no public events; keeping the last data/events.json")
    prev = os.environ.get("PREVIOUS_DATA_URL")
    if prev: mark_changes(shaped, prev)
    data = {"season": site["season"], "ministries": site["ministries"], "labels": new_labels, "events": shaped}
    if new_labels: print("sync: new ministries set up automatically:", ", ".join(new_labels.values()))
    (ROOT / "data/events.json").write_text(json.dumps(data, indent=2, ensure_ascii=False))
    print(f"sync: {len(shaped)} public events written")

if __name__ == "__main__":
    main()
