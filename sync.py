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
    """Weekday index if the dates are a weekly series (most gaps exactly one week; an occasional skipped
    week is fine), else None. Monthly series (gaps of 4-5 weeks) are not weekly."""
    days = sorted({s.date() for s in starts})
    if len(days) < 3: return None
    if len({d.weekday() for d in days}) != 1: return None
    gaps = [(b - a).days for a, b in zip(days, days[1:])]
    if any(g % 7 for g in gaps) or max(gaps) > 21: return None
    if sum(g == 7 for g in gaps) < 0.6 * len(gaps): return None
    return days[0].weekday()

ORD = ["1st", "2nd", "3rd", "4th", "5th"]

def monthly_pattern(starts):
    """A plain-words label for a monthly series on one weekday, e.g. "1st & 3rd Wednesdays" or
    "Last Saturday of the month". None if the dates don't follow one."""
    days = sorted({s.date() for s in starts})
    if len(days) < 3 or len({d.weekday() for d in days}) != 1: return None
    wd = DOW[days[0].weekday()]
    is_last = lambda d: (d + dt.timedelta(days=7)).month != d.month
    nths = sorted({(d.day - 1) // 7 for d in days})
    if all(is_last(d) for d in days) and len(nths) > 1:
        return f"Last {wd} of the month"
    months = {(d.year, d.month) for d in days}
    if len(nths) <= 2 and len(days) >= len(months) * len(nths) - 2:
        if len(nths) == 1: return f"{ORD[nths[0]]} {wd} of the month"
        return f"{ORD[nths[0]]} & {ORD[nths[1]]} {wd}s"
    return None

def merge_same_name(items):
    """Planning Center sometimes holds one event as several (a 9:00 and a 10:30 Sunday service, or a club
    that meets 1st and 3rd Wednesdays). Show them as one event with all its times."""
    out, by = [], {}
    for it in items:
        k = re.sub(r"[^a-z0-9]", "", it["name"].lower())
        if k in by:
            base = by[k]
            seen = {i["start"] for i in base["instances"]}
            base["instances"] = sorted(base["instances"] + [i for i in it["instances"] if i["start"] not in seen], key=lambda i: i["start"])
            base["_starts"] = sorted(base["_starts"] + it["_starts"])
            base["featured"] = base["featured"] or it["featured"]
            base["also"].append(it["pco_id"])
            if len(it["description"]) > len(base["description"]): base["description"], base["summary"] = it["description"], it["summary"]
            if base["ministry"] == "general": base["ministry"] = it["ministry"]
        else:
            by[k] = it; out.append(it)
    return out

TIME_RE = re.compile(r"\b(\d{1,2})(?::(\d{2}))?\s*([ap])\.?m\.?", re.I)

def split_services(item, override=None):
    """One time slot in Planning Center, but the description lists the service times
    ("Service start times are 2pm & 4pm")? Show each service. Only for a single-day event
    whose slot covers every listed time and starts at the first one."""
    starts = item["_starts"]
    if item.get("all_day") or len(item["instances"]) != 1: return
    times = []
    if override:
        times = [dt.time.fromisoformat(t.zfill(5)) for t in override]
    else:
        m = re.search(r"(?i)(?:service\s+)?(?:start\s+)?times?\s+(?:are|is|:)\s*([^\n.]*)", item["description"])
        if not m: return
        for h, mi, ap in TIME_RE.findall(m.group(1)):
            h = int(h) % 12 + (12 if ap.lower() == "p" else 0)
            times.append(dt.time(h, int(mi or 0)))
    times = sorted(set(times))
    s0 = starts[0]
    end = dt.datetime.fromisoformat(item["instances"][0]["end"])
    if len(times) < 2 or times[0] != s0.time().replace(second=0, microsecond=0): return
    news = [s0.replace(hour=t.hour, minute=t.minute) for t in times]
    if news[-1] >= end.replace(tzinfo=s0.tzinfo): return
    ends = news[1:] + [end.replace(tzinfo=s0.tzinfo)]
    item["instances"] = [{"start": a.strftime("%Y-%m-%dT%H:%M"), "end": b.strftime("%Y-%m-%dT%H:%M")} for a, b in zip(news, ends)]
    item["_starts"] = news

def finish(item, overrides=None):
    """Recurrence and the 'when' lines, worked out from all of an event's dates."""
    split_services(item, (overrides or {}).get(item["name"].strip().lower()))
    starts = item.pop("_starts")
    for k in ("recurrence", "pattern"): item.pop(k, None)
    first_day = [s for s in starts if s.date() == starts[0].date()]
    times = sorted({s.time() for s in first_day})
    wd = None if item.get("all_day") else weekly_pattern(starts)
    pat = None if item.get("all_day") or wd is not None else monthly_pattern(starts)
    if wd is not None:
        item["recurrence"] = {"freq": "WEEKLY", "byday": RRDAY[wd], "label": DOW[wd][:3].upper()}
        item["when_line"] = f"Every {DOW[wd]}"
    elif pat:
        item["pattern"] = pat
        item["when_line"] = pat
    else:
        d = starts[0]
        item["when_line"] = f"{DOW[d.weekday()][:3]}, {MON[d.month-1]} {d.day}" + (" · Two services" if len(times) == 2 else "")
    item["when_detail"] = "All day" if item.get("all_day") else times_line(times)
    return item

STATUS_RE = re.compile(r"^\s*(cancell?ed|postponed)\b\s*[:\-\u2013\u2014|]?\s*", re.I)

def status_prefix(name):
    """Planning Center can only delete an event, not cancel or postpone it. To show that instead, staff put
    "Canceled" or "Postponed" as the first word of the event's name ("Canceled: Men's Breakfast",
    "POSTPONED - Men's Breakfast"). Returns (the name without it, "canceled" / "postponed" / None)."""
    name = (name or "").strip()
    m = STATUS_RE.match(name)
    if not m or not name[m.end():].strip(): return name, None
    return name[m.end():].strip(), ("postponed" if m.group(1).lower() == "postponed" else "canceled")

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
            aliases = {k.lower(): v for k, v in site.get("tags", {}).items() if not k.startswith("_")}
            found = [aliases.get(t.strip().lower()) or keys.get(t.strip().lower()) or labels.get(t.strip().lower()) for t in tags]
            found = [f for f in found if f]
            ministry = next((f for f in found if f not in ("general", "sundays")), None) or ("sundays" if "sundays" in found else "general")
        all_day = all(i["attributes"].get("all_day_event") for i in insts)
        rows = []
        for i in insts:
            ia = i["attributes"]
            s, e = local(ia.get("published_starts_at") or ia["starts_at"]), local(ia.get("published_ends_at") or ia["ends_at"])  # Church Center times, not room setup
            rows.append({"start": s.strftime("%Y-%m-%d") if all_day else s.strftime("%Y-%m-%dT%H:%M"),
                         "end": (e + dt.timedelta(days=1)).strftime("%Y-%m-%d") if all_day else e.strftime("%Y-%m-%dT%H:%M"),
                         "_s": s, "_loc": ia.get("location") or ""})
        starts = [r["_s"] for r in rows]
        # The place most of its dates use. One date held somewhere else (Dec 27 online, for Church @ Home)
        # shouldn't relabel every week of a weekly event.
        locs = [r["_loc"] for r in rows if r["_loc"]]
        loc_raw = max(locs, key=locs.count) if locs else ""
        name, _, addr = loc_raw.partition(" - ")
        title, status = status_prefix(a["name"])
        slug = slugify(title)
        if slug in seen: slug = f"{slug}-{ev['id']}"
        seen.add(slug)
        item = OrderedDict(slug=slug, name=title, ministry=ministry, featured=bool(a.get("featured")),
                           summary=(a.get("summary") or "").strip(), description=text_from_html(a.get("description")) or (a.get("summary") or "").strip(),
                           instances=[{"start": r["start"], "end": r["end"]} for r in rows],
                           location=name.strip() or loc_raw, address=addr.strip(),
                           also=[], pco_id=ev["id"], image_url=a.get("image_url"), registration_url=a.get("registration_url"), created=a.get("created_at"))
        if all_day: item["all_day"] = True
        if status or any(t.strip().lower() in ("canceled", "cancelled") for t in tags):
            item["canceled"] = True      # either way it isn't happening on that date
        if status == "postponed":
            item["postponed"] = True
        item["_starts"] = starts
        item["_had_summary"] = bool(item["summary"])
        out.append(item)
    norm = lambda t: re.sub(r"[^a-z0-9]", "", t.lower().replace("@", "at"))
    pages = {norm(k): v for k, v in site.get("pages", {}).items() if not k.startswith("_")}
    feat = [norm(n) for n in site.get("featured", {}).get("names", [])]
    for it in out:
        n = norm(it["name"])
        link = re.search(r"https?://(?:www\.)?(?:yakimafoursquare\.org|yakima\.church)/[^\s)\]>\"']+", it["description"])
        it["page_url"] = next((v for k, v in pages.items() if k and k in n), None) or (link.group(0).rstrip(".,") if link else None)
        if any(f and f in n for f in feat): it["featured"] = True
        th = next((k for k, t in site.get("themes", {}).items() if not k.startswith("_") and any(norm(m) in n for m in t.get("match", []))), None)
        if th: it["theme"] = th
    ov = {k.strip().lower(): v for k, v in site.get("service_times", {}).items() if not k.startswith("_")}
    out = cancel_dates([finish(i, ov) for i in merge_same_name(out)], site)
    for i in out:
        if not i.pop("_had_summary"): i["summary"] = i["when_detail"]
    return out, new_labels

def cancel_dates(events, site):
    """One week off for a weekly event ("Youth is canceled this week"). Planning Center can only delete that
    week, which would make it quietly vanish, so it's listed in site.json → canceled_dates instead:
    {"Youth Group": ["2026-12-23"]}. That date leaves the series (its page moves on to the next week) and comes
    back as its own one-day event marked Canceled, so people who look for it see why it isn't happening."""
    want = {re.sub(r"[^a-z0-9]", "", k.lower()): set(v) for k, v in site.get("canceled_dates", {}).items() if not k.startswith("_")}
    extra = []
    for ev in events:
        days = want.get(re.sub(r"[^a-z0-9]", "", ev["name"].lower()))
        if not days: continue
        off = [i for i in ev["instances"] if i["start"][:10] in days]
        if not off: continue
        ev["instances"] = [i for i in ev["instances"] if i["start"][:10] not in days]
        ev["canceled_on"] = sorted({i["start"][:10] for i in off})
        for day in ev["canceled_on"]:
            d = dt.date.fromisoformat(day)
            nxt = sorted(i["start"][:10] for i in ev["instances"] if i["start"][:10] > day)
            back = dt.date.fromisoformat(nxt[0]) if nxt else None
            back_txt = f"{DOW[back.weekday()][:3]}, {MON[back.month-1]} {back.day}" if back else ""
            c = OrderedDict(ev)
            for k in ("recurrence", "pattern", "canceled_on", "changed_on", "theme"): c.pop(k, None)
            c.update(slug=f"{ev['slug']}-{MON[d.month-1].lower()}-{d.day}", featured=False, canceled=True,
                     instances=[i for i in off if i["start"][:10] == day],
                     when_line=f"{DOW[d.weekday()][:3]}, {MON[d.month-1]} {d.day}",
                     summary=f"Canceled this week." + (f" Back {back_txt}." if back else ""),
                     description=f"{ev['name']} isn't meeting on {DOW[d.weekday()]}, {MON[d.month-1]} {d.day}."
                                 + (f" See you {DOW[back.weekday()]}, {MON[back.month-1]} {back.day}, same time." if back else ""))
            if back: c["back_on"] = back.isoformat()
            extra.append(c)
        if not ev["instances"]: ev["canceled"] = True; ev["instances"] = off
    hide = {re.sub(r"[^a-z0-9]", "", k.lower()): set(v) for k, v in site.get("hidden_dates", {}).items() if not k.startswith("_")}
    for ev in events:   # a date simply left off (another event stands in for it, like Church @ Home for the Sunday service)
        days = hide.get(re.sub(r"[^a-z0-9]", "", ev["name"].lower()))
        if not days or ev.get("canceled"): continue
        keep = [i for i in ev["instances"] if i["start"][:10] not in days]
        if keep and len(keep) < len(ev["instances"]):
            ev["canceled_on"] = sorted(set(ev.get("canceled_on", [])) | {i["start"][:10] for i in ev["instances"] if i["start"][:10] in days})
            ev["instances"] = keep
    return events + extra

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
        now = today.isoformat()
        # A real change: a date people may have saved moved, lost a time, or disappeared.
        # Added dates or added service times are not flagged.
        last = max(cd) if cd else ""
        moved = any(d >= now and d <= last and not pd[d] <= cd.get(d, set()) for d in pd if d not in ev.get("canceled_on", []))
        new_place = ev["location"] and (p["location"], p["address"]) != (ev["location"], ev["address"])
        if (moved or new_place) and not p.get("canceled"):
            ev["changed_on"] = today.isoformat()
        elif p.get("changed_on") and p["changed_on"] >= CHANGES_SINCE and (today - dt.date.fromisoformat(p["changed_on"])).days < 7:
            ev["changed_on"] = p["changed_on"]
    for ev in events:
        if ev.get("changed_on", CHANGES_SINCE) < CHANGES_SINCE: ev.pop("changed_on")

# Changes made before the site launched aren't news to anyone.
CHANGES_SINCE = "2026-12-10"

def main():
    site = json.loads((ROOT / "data/site.json").read_text())
    if "--fixture" in sys.argv:
        events, included, instances, groups = fetch_fixture(sys.argv[sys.argv.index("--fixture") + 1])
    else:
        events, included, instances, groups = fetch_live()
    print("sync: tag groups:", "; ".join(f"{g['attributes'].get('name')}" for g in groups.get("data", [])) or "none")
    tn = {t["id"]: t["attributes"].get("name", "") for t in included if t["type"] == "Tag"}
    for ev in events:
        ids = [t["id"] for t in ev.get("relationships", {}).get("tags", {}).get("data", [])]
        print(f"sync: tags on {ev['attributes']['name']!r}:", ", ".join(tn.get(i, i) for i in ids) or "none")
    shaped, new_labels = shape(events, included, instances, site, groups)
    if not shaped:
        sys.exit("sync: Planning Center returned no public events; keeping the last data/events.json")
    prev = os.environ.get("PREVIOUS_DATA_URL")
    if prev: mark_changes(shaped, prev)
    data = {"season": site["season"], "ministries": site["ministries"], "labels": new_labels, "show": site.get("show", []), "themes": {k: v for k, v in site.get("themes", {}).items() if not k.startswith("_")}, "brand_2027": site.get("brand_2027"), "events": shaped}
    if new_labels: print("sync: new ministries set up automatically:", ", ".join(new_labels.values()))
    (ROOT / "data/events.json").write_text(json.dumps(data, indent=2, ensure_ascii=False))
    print(f"sync: {len(shaped)} public events written")

if __name__ == "__main__":
    main()
