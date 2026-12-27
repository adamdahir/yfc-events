#!/usr/bin/env python3
"""Build the YFC events site (Gallery design) from data/events.json into dist/.

  SITE_URL   absolute base URL, e.g. https://events.yakimafoursquare.org (used for share tags)
  PREVIEW=1  link pages as .../index.html so the site also works where folders don't auto-serve index.html
"""
import json, os, re, shutil, html, datetime as dt, urllib.parse
E = html.escape
from pathlib import Path

ROOT = Path(__file__).parent
DIST = ROOT / "dist"
SITE_URL = os.environ.get("SITE_URL", "").rstrip("/")
PREVIEW = os.environ.get("PREVIEW") == "1"
TZ = "America/Los_Angeles"
SITE_NAME = "Yakima Foursquare Church"
PUBLIC_URL = "https://events.yakimafoursquare.org"

def qr(text):
    import qrcode
    q = qrcode.QRCode(border=0, error_correction=qrcode.constants.ERROR_CORRECT_M); q.add_data(text); q.make()
    m = q.get_matrix(); n = len(m)
    d = "".join(f"M{x} {y}h1v1h-1z" for y, r in enumerate(m) for x, v in enumerate(r) if v)
    return f'<svg viewBox="0 0 {n} {n}" shape-rendering="crispEdges" role="img" aria-label="QR code for this event"><path d="{d}" fill="#111"/></svg>'
ADDRESS = "700 N 40th Ave, Yakima"

data = json.loads((ROOT / "data/events.json").read_text())

SHAPE_SVG = {
    "sparkle":  '<path d="M12 1C12.9 8.2 15.8 11.1 23 12C15.8 12.9 12.9 15.8 12 23C11.1 15.8 8.2 12.9 1 12C8.2 11.1 11.1 8.2 12 1Z"/>',
    "triangle": '<path d="M12 3L21.5 20H2.5Z"/>',
    "pair":     '<circle class="s-a" cx="8.5" cy="12" r="6.5"/><circle class="s-b" cx="15.5" cy="12" r="6.5" fill-opacity=".55"/>',
    "sun":      '<circle cx="12" cy="12" r="9.5"/>',
    "square":   '<rect x="4" y="4" width="16" height="16" rx="2.5"/>',
    "half":     '<path d="M2.5 16.75A9.5 9.5 0 0 1 21.5 16.75Z"/>',
    "diamond":  '<path d="M12 2L22 12L12 22L2 12Z"/>',
    "ring":     '<path fill-rule="evenodd" d="M12 2.5a9.5 9.5 0 1 1 0 19a9.5 9.5 0 0 1 0-19Zm0 5a4.5 4.5 0 1 0 0 9a4.5 4.5 0 0 0 0-9Z"/>',
    "drop":     '<path d="M12 2.5C12 2.5 19.5 10.5 19.5 15a7.5 7.5 0 0 1-15 0C4.5 10.5 12 2.5 12 2.5Z"/>',
    "bar":      '<rect x="3" y="8" width="18" height="8" rx="4"/>',
    "arch":     '<path d="M4 21V11a8 8 0 0 1 16 0v10Z"/>',
}
# Colors a new ministry can be given automatically (tint, label, ink, deep), all checked for readable text.
AUTO_PALETTE = [
    ("#F3E1D3", "#8A4A1C", "#4A250B", "#9A4E17"),
    ("#DDE3F3", "#3A4E8C", "#1C2A55", "#3A4E8C"),
    ("#E9DDEA", "#6E3F73", "#3B1E3F", "#6E3F73"),
    ("#DDEBDD", "#3E6B3E", "#1F3A1F", "#3E6B3E"),
    ("#F1E6CF", "#7A5E14", "#3F300A", "#7A5E14"),
    ("#DCE7EE", "#2F5F7A", "#163142", "#2F5F7A"),
]

class Ministries(dict):
    """Ministry settings from data/site.json. A Ministry tag nobody has set up yet still works:
    it gets a stable color and an unused shape picked from its name, so no one has to edit anything."""
    def __missing__(self, key):
        import hashlib
        h = int(hashlib.sha1(key.encode()).hexdigest(), 16)
        tint, lab, ink, deep = AUTO_PALETTE[h % len(AUTO_PALETTE)]
        used = {v.get("shape") for v in self.values()}
        free = [n for n in SHAPE_SVG if n not in used] or list(SHAPE_SVG)
        label = data.get("labels", {}).get(key) or key.replace("-", " ").title()
        self[key] = {"label": label, "tint": tint, "label_color": lab, "ink": ink, "deep": deep,
                     "shape": free[h % len(free)], "meaning": ""}
        return self[key]

MIN = Ministries(data["ministries"])

# ---- 2027 vision brand: switches on by itself the morning of Sunday Jan 3, 2027 ----
B27 = data.get("brand_2027") or {}
def _brand27():
    flag = os.environ.get("BRAND")
    if flag in ("2026", "2027"): return flag == "2027" and bool(B27)
    if not B27: return False
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=-8))).date() if not os.environ.get("TODAY") else dt.date.fromisoformat(os.environ["TODAY"])
    return now >= dt.date.fromisoformat(B27["starts"])
BRAND27 = _brand27()
if BRAND27:
    for k, v in B27.get("ministries", {}).items():
        if k in MIN: MIN[k].update(v)
PAPER_HEX = B27["palette"]["paper"] if BRAND27 else "#F2F1EC"

def brand(text):
    """Re-skin CSS or a share-card document in the 2027 palette and type, when it is live."""
    if not BRAND27: return text
    P = B27["palette"]
    for a, b in (("#F2F1EC", P["paper"]), ("#f2f1ec", P["paper"]), ("rgba(242,241,236", "rgba(237,226,213"),
                 ("--ink:#111", "--ink:" + P["ink"]), ("color:#111", "color:" + P["ink"]),
                 ("--muted:#64645F", "--muted:" + P["muted"]), ("--rule:#DEDCD5", "--rule:" + P["rule"]),
                 ("--red:#C8341A", "--red:" + P["accent"]), ("#C8341A", P["accent"]),
                 ):
        text = text.replace(a, b)
    # swap the type family where it is used, not where the Inter Tight files are declared
    text = text.replace("font-family:'Inter Tight';font-weight", "\x00FACE\x00")
    text = text.replace("'Inter Tight'", "'Poppins'").replace("\x00FACE\x00", "font-family:'Inter Tight';font-weight")
    return text

def shape_svg(key, color, size, cls=""):
    name = MIN[key].get("shape", "sun")
    return (f'<svg class="q-shape s-{name} {cls}" width="{size}" height="{size}" viewBox="0 0 24 24" fill="{color}" '
            f'role="img" aria-label="{E(MIN[key]["label"])}"><title>{E(MIN[key]["label"])}</title>{SHAPE_SVG[name]}</svg>')
E = html.escape
MON = ["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"]
DOW = ["MON","TUE","WED","THU","FRI","SAT","SUN"]

def parse(s):
    return dt.datetime.fromisoformat(s) if "T" in s else dt.datetime.fromisoformat(s + "T00:00")

# ---------- card color from the event's own artwork ----------
PAPER = (242, 241, 236)

def _lum(c):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = c
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)

def _contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)

def color_from_image(src):
    """The artwork's main color, not its average: an average of a photo turns to brown-grey.
    Shrinks the image, groups it into 8 colors, weights each by area and colorfulness (near-white,
    near-black and grey count little), then darkens the winner until the paper-colored text on it
    passes 4.5:1 contrast."""
    import colorsys, hashlib, io, urllib.request
    from PIL import Image
    if str(src).startswith("http"):
        cache = ROOT / ".cache" / (hashlib.sha1(src.encode()).hexdigest() + ".img")
        if not cache.exists():
            cache.parent.mkdir(exist_ok=True)
            req = urllib.request.Request(src, headers={"User-Agent": "yfc-events-build"})
            cache.write_bytes(urllib.request.urlopen(req, timeout=30).read())
        im = Image.open(cache)
    else:
        im = Image.open(src)
    im = im.convert("RGB"); im.thumbnail((160, 160))
    q = im.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()
    best, best_score = None, -1
    for count, idx in q.getcolors():
        rgb = tuple(pal[idx * 3: idx * 3 + 3])
        h, l, sat = colorsys.rgb_to_hls(*(v / 255 for v in rgb))
        weight = 0.12 if (l > 0.9 or l < 0.16) else 1.0
        score = count * weight * (0.1 + sat * min(l, 1 - l) * 2)
        if score > best_score:
            best, best_score = (h, l, sat), score
    h, l, sat = best
    sat = min(sat, 0.85)
    for _ in range(60):
        rgb = tuple(round(v * 255) for v in colorsys.hls_to_rgb(h, l, sat))
        if _contrast(rgb, PAPER) >= 4.5 and l <= 0.5:
            break
        l -= 0.01
    l = max(l, 0.16)
    rgb = tuple(round(v * 255) for v in colorsys.hls_to_rgb(h, l, sat))
    return "#%02X%02X%02X" % rgb

def text_safe(hexc, min_ratio=4.5):
    """Darkens a color only as far as needed so paper-colored text on it, and the color used as text
    on paper, both reach 4.5:1 contrast (WCAG 2.1 AA). Colors that already pass come back unchanged.
    Guards the 2027 palette and artwork colors, which are picked or snapped after the artwork check."""
    import colorsys
    if not (isinstance(hexc, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", hexc)): return hexc
    paper = tuple(int(PAPER_HEX[i:i+2], 16) for i in (1, 3, 5))
    rgb = tuple(int(hexc[i:i+2], 16) for i in (1, 3, 5))
    if _contrast(rgb, paper) >= min_ratio: return hexc
    h, l, sat = colorsys.rgb_to_hls(*(v / 255 for v in rgb))
    while l > 0 and _contrast(rgb, paper) < min_ratio:
        l = max(0.0, l - 0.01)
        rgb = tuple(round(v * 255) for v in colorsys.hls_to_rgb(h, l, sat))
    return "#%02X%02X%02X" % rgb

_colors = {}
def card_color(ev):
    return text_safe(_card_color(ev))

def _card_color(ev):
    th = theme_of(ev)
    if th: return th["color"]
    """Artwork color when the event has an image in Planning Center, otherwise its ministry color."""
    src = ev.get("image_url") or ev.get("image_path")
    if src and os.environ.get("ARTWORK_COLORS", "1") == "1":
        if src not in _colors:
            try:
                _colors[src] = color_from_image(src)
            except Exception as e:
                print("color: could not read", src, e); _colors[src] = None
        if _colors[src]:
            return snap(_colors[src]) if BRAND27 else _colors[src]
    return MIN[ev["ministry"]]["deep"]

def snap(hexc):
    """2027: an artwork color becomes the nearest color of the brand palette."""
    h = lambda c: tuple(int(c[i:i+2], 16) for i in (1, 3, 5))
    r = h(hexc)
    return min(B27["card_colors"], key=lambda c: sum((a - b) ** 2 for a, b in zip(h(c), r)))

def first_start(ev):
    return parse(ev["instances"][0]["start"])

def page_link(prefix, slug=None):
    path = f"{slug}/" if slug else ""
    return prefix + path + ("index.html" if PREVIEW else "")

def tile(ev, size=56):
    m = MIN[ev["ministry"]]
    if ev.get("recurrence"):
        top, big, bs = "EVERY", ev["recurrence"]["label"], 16
    else:
        d = first_start(ev); top, big, bs = MON[d.month-1], str(d.day), 20
    return (f'<span class="tile" style="background:{m["tint"]}" aria-hidden="true">'
            f'<span class="tile-top" style="color:{m["label_color"]}">{top}</span>'
            f'<span class="tile-big" style="color:{m["ink"]};font-size:{bs}px">{big}</span></span>')

def hero_text(ev):
    if ev.get("recurrence"):
        return ev["recurrence"]["label"], True
    return str(first_start(ev).day), False

def head(title, desc, prefix, slug=None, canonical=True):
    # Pages live at /slug/index.html, so /slug/ is the address that loads without a redirect.
    url = f"{SITE_URL}/{slug}/" if slug else (f"{SITE_URL}/" if SITE_URL else "")
    img = f"{SITE_URL}/og/{(slug or 'site').replace('/', '-')}.png"   # m/youth -> og/m-youth.png
    tags = [
        f'<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">',
        f"<title>{E(title)}</title>",
        '<meta name="claude:search" content="A mobile-first church events site in a Swiss editorial style: off-white paper, black type, a bold red feature block and rounded color-coded date tiles. Visitors browse upcoming events, open an event page, add it to their calendar, and share it by text or to an Instagram Story. Also called an event lineup, church calendar, or link-in-bio events page.">',
        f'<meta name="description" content="{E(desc)}">',
        f'<meta property="og:type" content="website"><meta property="og:site_name" content="{SITE_NAME}">',
        f'<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}">',
        f'<meta property="og:image" content="{img}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">',
        f'<meta property="og:url" content="{url}"><meta name="twitter:card" content="summary_large_image">',
        *([f'<link rel="canonical" href="{url}">'] if canonical and url else []),
        f'<meta name="theme-color" content="{PAPER_HEX}">',
        f'<link rel="icon" href="{prefix}static/img/icon.png"><link rel="apple-touch-icon" href="{prefix}static/img/icon.png">',
        f'<link rel="preload" href="{prefix}static/fonts/inter-tight-latin-600-normal.woff2" as="font" type="font/woff2" crossorigin>',
        f'<link rel="stylesheet" href="{prefix}static/site.css">',
    ]
    return "\n".join(tags)

def feature_card(ev, prefix):
    big, _ = hero_text(ev); d = first_start(ev)
    return f'''<a class="feature" href="{page_link(prefix, ev["slug"])}" style="background:{card_color(ev)}">
  <span class="feature-big">{big}</span>
  <span class="feature-text">
    <span class="mono">{DOW[d.weekday()]} {MON[d.month-1]} {d.day}</span>
    <span class="feature-title">{E(ev["name"])}</span>
    <span class="feature-meta">{E(ev["summary"])}</span>
  </span>
  <span class="feature-go" aria-hidden="true">→</span>
</a>'''

def feature_rail(feats, prefix):
    if not feats: return ""
    cards = "".join(feature_card(e, prefix) for e in feats)
    if len(feats) == 1:
        return f'<div class="rail single">{cards}</div>'
    dots = "".join(f'<button class="dot{" on" if i==0 else ""}" type="button" aria-label="Featured {i+1} of {len(feats)}" data-i="{i}"></button>' for i in range(len(feats)))
    return f'''<div class="rail-head"><span class="mono muted">FEATURED</span><span class="dots">{dots}</span></div>
<div class="rail" id="rail">{cards}</div>'''

DAYNAME = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
MONNAME = ["January","February","March","April","May","June","July","August","September","October","November","December"]
RECUR_DAYS = 14     # recurring events: show the next two weeks
ONEOFF_DAYS = 90    # one-time and monthly events: show the next three months

def today():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=-8))).date() if not os.environ.get("TODAY") else dt.date.fromisoformat(os.environ["TODAY"])

def now_local():
    """Church time now, as a plain datetime like the event times. None when TODAY is set (tests, previews)."""
    if os.environ.get("TODAY"): return None
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo("America/Los_Angeles")).replace(tzinfo=None)
    except Exception:
        return dt.datetime.now(dt.timezone(dt.timedelta(hours=-8))).replace(tzinfo=None)

def fmt_time(t):
    h = t.hour % 12 or 12
    return f"{h}:{t.minute:02d} {'AM' if t.hour < 12 else 'PM'}"

def times_line(ts, joiner=" & "):
    if not ts: return ""
    if len(ts) > 1 and all((t.hour < 12) == (ts[0].hour < 12) for t in ts):
        return joiner.join(fmt_time(t).rsplit(" ", 1)[0] for t in ts[:-1]) + joiner + fmt_time(ts[-1])
    return joiner.join(fmt_time(t) for t in ts)

def ongoing_end(ev, d):
    """A one-time event that started before day d and is still running on it (an offering open through
    Dec 31, a camp's later days): the last day it runs. None otherwise."""
    if ev.get("recurrence") or ev.get("pattern"): return None
    for i in ev["instances"]:
        s, e = parse(i["start"]), parse(i["end"])
        if e - s <= dt.timedelta(days=1): continue          # a late night or a single all-day date isn't a run of days
        if s.date() <= d and e > dt.datetime.combine(d, dt.time()):
            return e.date() - dt.timedelta(days=1) if e.time() == dt.time() else e.date()
    return None

def occurrences(ev, start):
    """[(date, [start datetimes])] within the display window."""
    out = {}
    dates = {parse(i["start"]).date() for i in ev["instances"]}
    if ev.get("recurrence") and len(dates) <= 1:   # sample data: one week given, expand it
        wd = ["MO","TU","WE","TH","FR","SA","SU"].index(ev["recurrence"]["byday"])
        tod = [parse(i["start"]).time() for i in ev["instances"]]
        for k in range(RECUR_DAYS):
            d = start + dt.timedelta(days=k)
            if d.weekday() == wd and d >= parse(ev["instances"][0]["start"]).date():
                out[d] = [dt.datetime.combine(d, t) for t in tod]
    else:                                           # real dates from Planning Center (skipped weeks are simply absent)
        days = RECUR_DAYS if ev.get("recurrence") else ONEOFF_DAYS
        cutoff = now_local()
        for i in ev["instances"]:
            s = parse(i["start"])
            if cutoff and s.date() == start and i.get("end") and parse(i["end"]) <= cutoff:
                continue                            # today's time that has already ended (Christmas Eve after 5:15) drops off
            if start <= s.date() < start + dt.timedelta(days=days):
                out.setdefault(s.date(), []).append(s)
        if not ev.get("recurrence") and start not in out and ongoing_end(ev, start):   # started earlier, still running: list it today
            s0 = min(parse(i["start"]) for i in ev["instances"] if parse(i["start"]).date() < start)
            out[start] = [dt.datetime.combine(start, s0.time())]
        if ev.get("recurrence") and not out:        # a weekly series that starts later: show its first date
            later = sorted(parse(i["start"]) for i in ev["instances"]
                           if start <= parse(i["start"]).date() < start + dt.timedelta(days=ONEOFF_DAYS))
            if later:
                out[later[0].date()] = [s for s in later if s.date() == later[0].date()]
    if ev.get("recurrence") and not ev.get("featured"):   # a featured event in the same slot takes its place that day
        for d in list(out):
            if out[d] and all((d, t.time()) in _featured_slots() for t in out[d]): del out[d]
    return sorted(out.items())

_slots = None
def _featured_slots():
    """(date, start time) of every featured one-time event — Vision Sunday at 9:00 and 10:30, say.
    A weekly event at the same date and times (the regular Sunday service) is left out of the list that day."""
    global _slots
    if _slots is None:
        _slots = {(parse(i["start"]).date(), parse(i["start"]).time())
                  for e in data["events"] if e.get("featured") and not e.get("recurrence") and not e.get("all_day")
                  for i in e["instances"]}
    return _slots

def services(ev):
    """Instances grouped by service time when an event has more than one start time on the same day
    (a 9:00 and a 10:30, or Christmas Eve at 2 and 4). One group otherwise."""
    insts = ev["instances"]
    if ev.get("all_day") or len(insts) < 2: return [insts]
    first = parse(insts[0]["start"]).date()
    times = sorted({parse(i["start"]).time() for i in insts if parse(i["start"]).date() == first})
    if len(times) < 2: return [insts]
    return [[i for i in insts if parse(i["start"]).time() == t] for t in times]

def date_tile(ev, d, size=""):
    m = MIN[ev["ministry"]]
    return (f'<span class="tile{size}" style="background:{m["tint"]}" aria-hidden="true">'
            f'<span class="tile-top" style="color:{m["label_color"]}">{DOW[d.weekday()]}</span>'
            f'<span class="tile-big" style="color:{m["ink"]}">{d.day}</span></span>')

def week_label(d, t0):
    monday = t0 - dt.timedelta(days=t0.weekday())
    w = (d - monday).days // 7
    return "This week" if w == 0 else "Next week" if w == 1 else f"{MONNAME[d.month-1]}"

def render_index(events):
    prefix = ""
    t0 = today()
    feats = sorted([e for e in events if e.get("featured") and occurrences(e, t0)], key=lambda e: (bool(ongoing_end(e, occurrences(e, t0)[0][0])), occurrences(e, t0)[0][0]))   # running offerings after dated events
    items = []
    for ev in events:
        for d, ts in occurrences(ev, t0):
            items.append((d, ts, ev))
    items.sort(key=lambda x: (x[0], x[1][0]))
    groups, rows = [], []
    for d, ts, ev in items:
        g = week_label(d, t0)
        if not groups or groups[-1][0] != g:
            groups.append((g, []))
        when = "All day" if ev.get("all_day") else times_line([t.time() for t in ts])
        rel = "Today" if d == t0 else "Tomorrow" if d == t0 + dt.timedelta(days=1) else f"{DAYNAME[d.weekday()][:3]}, {MONNAME[d.month-1][:3]} {d.day}"
        where = ev["location"] or "At home"
        groups[-1][1].append(f'''<a class="row" href="{page_link(prefix, ev["slug"])}" data-m="{MIN[ev["ministry"]]["label"]}">
  {date_tile(ev, d)}
  <span class="row-text"><span class="row-when">{rel} · {when}</span><span class="row-title">{E(ev["name"])}</span><span class="row-meta">{E(where)}</span></span>
</a>''')
    timeline = "".join(f'<section class="group" data-g="{E(g)}"><h2 class="group-h">{E(g)}</h2>{"".join(r)}</section>' for g, r in groups)
    labels = []
    for e in events:
        l = MIN[e["ministry"]]["label"]
        if l not in labels and e["ministry"] != "special": labels.append(l)
    chips = '<button class="chip on" type="button" data-f="All">All</button>' + "".join(f'<button class="chip" type="button" data-f="{E(l)}">{E(l)}</button>' for l in labels)
    return f'''<!doctype html><html lang="en"><head>
{head("What’s on · " + SITE_NAME, "Upcoming events at Yakima Foursquare Church.", prefix)}
</head><body>
<div class="page">
<header class="bar"><a href="{page_link(prefix)}" aria-label="{SITE_NAME} events"><img class="logo" src="static/img/logo-ink.png" alt="{SITE_NAME}" width="99" height="36"></a><a class="pill" id="subscribe" href="calendar.ics">Subscribe</a></header>
<div class="lay">
<section class="intro"><h1 class="display">What’s on</h1><p class="intro-sub">Everything happening at YFC. Tap an event to add it to your calendar or send it to a friend.</p></section>
<div class="rail-wrap">{feature_rail(feats, prefix)}</div>
<nav class="chips" aria-label="Filter events">{chips}</nav>
<p class="mlink" id="mlink" hidden><a href="#" id="mlink-a">Open the full calendar →</a><span class="muted mlink-sub">Subscribe or share</span></p>
<div class="timeline">{timeline}<p class="empty" hidden>Nothing in this category in the next few weeks.</p></div>
</div>
<footer class="foot"><span class="mono muted center">{ADDRESS.upper()}</span></footer>
</div>
<script>
{{
var chips=document.querySelectorAll('.chip'),rows=document.querySelectorAll('.row'),groups=document.querySelectorAll('.group'),empty=document.querySelector('.empty');
chips.forEach(function(c){{c.addEventListener('click',function(){{
  chips.forEach(function(x){{x.classList.toggle('on',x===c)}});
  var f=c.dataset.f,any=false;
  rows.forEach(function(r){{r.hidden=!(f==='All'||r.dataset.m===f)}});
  groups.forEach(function(g){{var v=g.querySelector('.row:not([hidden])');g.hidden=!v;if(v)any=true}});
  empty.hidden=any;
  var ml=document.getElementById('mlink'),MP={json.dumps({MIN[k]["label"]: page_link("", "m/" + ministry_slug(k)) for k in ministries_in(events)})};
  if(MP[f]){{ml.hidden=false;document.getElementById('mlink-a').href=MP[f];document.getElementById('mlink-a').textContent='Open the '+f+' calendar →'}}else{{ml.hidden=true}}
}})}});
var rail=document.getElementById('rail');if(rail){{var dots=[].slice.call(document.querySelectorAll('.dot'));
rail.addEventListener('scroll',function(){{var i=Math.round(rail.scrollLeft/rail.children[0].offsetWidth);dots.forEach(function(d,k){{d.classList.toggle('on',k===i)}})}},{{passive:true}});
var dw=document.querySelector('.dots');function dchk(){{dw.classList.toggle('off',rail.scrollWidth<=rail.clientWidth+2)}}dchk();addEventListener('resize',dchk);
dots.forEach(function(d,k){{d.addEventListener('click',function(){{rail.children[k].scrollIntoView({{behavior:'smooth',block:'nearest',inline:'start'}})}})}})}}
var s=document.getElementById('subscribe');if(location.protocol==='https:'&&!/claude/.test(location.host)){{s.href='webcal://'+location.host+location.pathname.replace(/[^/]*$/,'')+'calendar.ics'}}
}}
</script>
</body></html>'''

ICON = {
 "pin": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/></svg>',
 "home": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 11l8-7 8 7v9a1 1 0 0 1-1 1h-4v-6h-6v6H5a1 1 0 0 1-1-1z"/></svg>',
 "mail": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/></svg>',
 "chat": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20l1.4-4A8 8 0 1 1 9 19.3z"/></svg>',
 "story": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="5"/><circle cx="12" cy="12" r="3.5"/><path d="M16.5 7.5v.01"/></svg>',
 "info": '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/></svg>',
}

def info_row(icon_html, line1, line2, href=None):
    inner = f'<span class="info-ico">{icon_html}</span><span class="info-text"><span class="info-1">{line1}</span><span class="info-2">{line2}</span></span>'
    if href:
        return f'<a class="info" href="{href}">{inner}<span class="info-go" aria-hidden="true">↗</span></a>'
    return f'<div class="info">{inner}</div>'

def render_event(ev):
    prefix = "../"
    t0 = today()
    occ = occurrences(ev, t0)
    nd = occ[0][0] if occ else first_start(ev).date()
    first = parse(ev["instances"][0]["start"]).date()
    tod = [parse(i["start"]) for i in ev["instances"] if parse(i["start"]).date() == first]
    if ev.get("recurrence"):
        l1 = f'Every {DAYNAME[nd.weekday()]}'
        l2 = f'{times_line([t.time() for t in tod[:len(tod)]])} · Next: {DAYNAME[nd.weekday()][:3]}, {MONNAME[nd.month-1][:3]} {nd.day}'
    elif ev.get("all_day"):
        l1 = f'{DAYNAME[nd.weekday()]}, {MONNAME[nd.month-1]} {nd.day}'; l2 = ev["when_detail"]
    else:
        l1 = f'{DAYNAME[nd.weekday()]}, {MONNAME[nd.month-1]} {nd.day}'
        l2 = times_line([t.time() for t in tod], " or ") + (" · Two services" if len(tod) == 2 else "")
    maps = ev["address"] if ev["address"].startswith(("http://", "https://")) else "https://maps.apple.com/?q=" + ev["address"].replace(" ", "+").replace(",", "")  # online events link to their page
    rows = [f'<div class="info">{date_tile(ev, nd, " tile-sm")}<span class="info-text"><span class="info-1">{E(l1)}</span><span class="info-2">{E(l2)}</span></span></div>']
    if ev["address"]:
        rows.append(info_row(ICON["pin"], E(ev["location"]), E(ev["address"].rsplit(",", 1)[0]), maps))
    else:
        if ev["location"] and ev["location"] != "At home":
            rows.append(info_row(ICON["pin"], E(ev["location"]), ""))
        else:
            rows.append(info_row(ICON["home"], "At home", "Wherever you are, any time that day"))
    if ev["also"]:
        rows.append(info_row(ICON["info"], E(ev["also"][0]), E(" · ".join(ev["also"][1:])) or "&nbsp;"))
    # calendar action: each button opens a "which calendar?" menu (one button per service when there are several)
    link = f"{SITE_URL or PUBLIC_URL}/{ev['slug']}/"
    loc = ev["location"] + (", " + ev["address"] if ev["address"] else "")
    def cal_links(insts, ics_name):
        a, b = parse(insts[0]["start"]), parse(insts[0]["end"])
        q = urllib.parse.quote
        if ev.get("all_day"):
            gd = f"{a:%Y%m%d}/{b:%Y%m%d}"; os_, oe = f"{a:%Y-%m-%d}", f"{b:%Y-%m-%d}"; allday = "true"
        else:
            gd = f"{a:%Y%m%dT%H%M%S}/{b:%Y%m%dT%H%M%S}"; os_, oe = f"{a:%Y-%m-%dT%H:%M:%S}", f"{b:%Y-%m-%dT%H:%M:%S}"; allday = "false"
        g = (f"https://calendar.google.com/calendar/render?action=TEMPLATE&text={q(ev['name'])}&dates={gd}&ctz={q(TZ)}"
             f"&details={q(ev['description'] + ' ' + link)}&location={q(loc)}")
        if ev.get("recurrence"):
            g += "&recur=" + q(f"RRULE:FREQ={ev['recurrence']['freq']};BYDAY={ev['recurrence']['byday']}")
        o = (f"https://outlook.live.com/calendar/0/action/compose?subject={q(ev['name'])}&startdt={q(os_)}&enddt={q(oe)}"
             f"&allday={allday}&location={q(loc)}&body={q(ev['description'] + ' ' + link)}")
        return {"ics": f"{prefix}ics/{ics_name}.ics", "google": g, "outlook": o}
    menus = []
    sv = services(ev)
    if len(sv) > 1:
        btns = ""
        for i, grp in enumerate(sv):
            x = grp[0]
            menus.append({"label": f"Add the {fmt_time(parse(x['start']))} service to…", **cal_links(grp, f"{ev['slug']}-{i}")})
            btns += f'<button class="btn btn-solid" type="button" data-cal="{i}">{fmt_time(parse(x["start"]))}</button>'
        cal = f'<p class="card-h">Add to calendar · pick a service</p><div class="btn-row n{len(sv)}">{btns}</div>'
    else:
        menus.append({"label": "Add to…", **cal_links(ev["instances"], ev["slug"])})
        cal = '<button class="btn btn-solid" type="button" data-cal="0">Add to calendar</button>'
    qr_svg = qr(link)
    q = urllib.parse.quote
    share_text = ev["name"] + " · " + l1 + " · " + l2
    shares = {
        "email": f"mailto:?subject={q(ev['name'] + ' at ' + SITE_NAME)}&body={q(share_text + chr(10) + chr(10) + link)}",
        "whatsapp": f"https://wa.me/?text={q(share_text + ' ' + link)}",
        "facebook": f"https://www.facebook.com/sharer/sharer.php?u={q(link)}",
        "x": f"https://x.com/intent/tweet?text={q(share_text)}&url={q(link)}",
    }
    if ev.get("registration_url"):
        cal = f'<a class="btn btn-solid btn-red" href="{E(ev["registration_url"])}">Register</a>' + cal.replace("btn btn-solid", "btn btn-line")
    kicker = "Special service" if ev["ministry"] == "special" else MIN[ev["ministry"]]["label"]
    url = f"{SITE_URL}/{ev['slug']}/" if SITE_URL else ""
    loc_section = (f'''<section class="sec"><h2 class="sec-h">Location</h2><p class="sec-p"><strong>{E(ev["location"])}</strong><br>{E(ev["address"])}</p><a class="link" href="{maps}">Get directions ↗</a></section>''' if ev["address"] else "")
    return f'''<!doctype html><html lang="en"><head>
{head(ev["name"] + " · " + SITE_NAME, l1 + " · " + l2 + ". " + ev["description"], prefix, ev["slug"])}
</head><body>
<script>if(matchMedia('(hover: hover) and (pointer: fine)').matches&&innerWidth>=700)document.documentElement.classList.add('is-desktop')</script>
<div class="page">
<header class="bar"><a href="{page_link(prefix)}" class="back">← All events</a><a href="{page_link(prefix)}"><img class="logo logo-sm" src="{prefix}static/img/logo-ink.png" alt="{SITE_NAME}" width="82" height="30"></a></header>
<div class="ev-grid">
<div class="cover"><img src="{prefix}og/{ev["slug"]}.png" alt="" width="1200" height="630"></div>
<div class="ev-main">
<section class="ev-head">
  <span class="mono muted">{E(kicker.upper())}</span>
  <h1 class="ev-title">{E(ev["name"])}</h1>
  <p class="host">Hosted by {SITE_NAME}</p>
</section>
<div class="infos">{"".join(rows)}</div>
<div class="card">
  {cal}
  <div class="btn-row n2 share-row">
    <button class="btn btn-line" type="button" id="share">Share</button>
    <button class="btn btn-line" type="button" id="story">Share to Story</button>
  </div>
</div>
<section class="sec"><h2 class="sec-h">About</h2><p class="sec-p">{E(ev["description"])}</p></section>
{loc_section}
</div>
</div>
<p class="mono muted center url-line" id="url-line"></p>
</div>
{share_ui(prefix, link, url, menus, "Share this event", "og/" + ev["slug"] + ".png", "story/" + ev["slug"] + ".png", ev["slug"], ev["name"], l1 + " · " + l2, ev["name"] + " · " + l1 + " · " + l2)}
</body></html>'''

def share_ui(prefix, link, url, menus, share_heading, og_rel, story_rel, file_slug, p_title, p_sub, share_text, opt_labels=None):
    """Calendar menu + share panel + their script, shared by event and ministry pages."""
    q = urllib.parse.quote
    qr_svg = qr(link)
    shares = {
        "email": f"mailto:?subject={q(p_title + ' at ' + SITE_NAME)}&body={q(share_text + chr(10) + chr(10) + link)}",
        "whatsapp": f"https://wa.me/?text={q(share_text + ' ' + link)}",
        "facebook": f"https://www.facebook.com/sharer/sharer.php?u={q(link)}",
        "x": f"https://x.com/intent/tweet?text={q(share_text)}&url={q(link)}",
    }
    ol = opt_labels or ["iPhone, iPad, Mac", "Opens Google", "Opens Outlook", "Any other app"]
    return f'''<dialog class="sheet" id="calmenu" aria-labelledby="calmenu-h">
  <div class="sheet-top"><p class="sheet-h" id="calmenu-h">Add to…</p><button class="x" type="button" data-close aria-label="Close">×</button></div>
  <div class="opts">
    <a class="opt" id="o-apple" href="#"><span>Apple Calendar</span><span class="muted">{ol[0]}</span></a>
    <a class="opt" id="o-google" href="#" target="_blank" rel="noopener"><span>Google Calendar</span><span class="muted">{ol[1]}</span></a>
    <a class="opt" id="o-outlook" href="#" target="_blank" rel="noopener"><span>Outlook</span><span class="muted">{ol[2]}</span></a>
    <a class="opt" id="o-ics" href="#" download><span>Download .ics file</span><span class="muted">{ol[3]}</span></a>
  </div>
</dialog>
<dialog class="sheet wide" id="sharepanel" aria-labelledby="share-h">
  <div class="sheet-top"><p class="sheet-h" id="share-h">{share_heading}</p><button class="x" type="button" data-close aria-label="Close">×</button></div>
  <div class="sp-view" id="sp-main">
    <div class="sp-event"><img src="{prefix}{og_rel}" alt="" width="1200" height="630"><span><strong>{E(p_title)}</strong><br><span class="muted">{E(p_sub)}</span></span></div>
    <div class="sp-icons">
      <a class="sp-ico" href="{shares["email"]}"><span class="sp-dot">{ICON["mail"]}</span>Email</a>
      <a class="sp-ico" href="{shares["whatsapp"]}" target="_blank" rel="noopener"><span class="sp-dot">{ICON["chat"]}</span>WhatsApp</a>
      <a class="sp-ico" href="{shares["facebook"]}" target="_blank" rel="noopener"><span class="sp-dot sp-txt">f</span>Facebook</a>
      <a class="sp-ico" href="{shares["x"]}" target="_blank" rel="noopener"><span class="sp-dot sp-txt">X</span>X</a>
      <button class="sp-ico" type="button" id="sp-story"><span class="sp-dot sp-red">{ICON["story"]}</span>Instagram Story</button>
    </div>
    <div class="sp-link"><input type="text" readonly value="{E(link)}" aria-label="Link" id="sp-url"><button class="btn btn-solid" type="button" id="sp-copy">Copy</button></div>
  </div>
  <div class="sp-view" id="sp-qr" hidden>
    <div class="story-grid">
      <img src="{prefix}{story_rel}" alt="Story image for {E(p_title)}" width="1080" height="1920">
      <div class="story-text">
        <p class="sheet-h">Post it from your phone</p>
        <p class="muted">Instagram Stories are posted from the app. Scan this code to open this page on your phone, then tap Share to Story.</p>
        <div class="qr">{qr_svg}</div>
        <span class="sp-links"><button class="link" type="button" id="sp-back">← Back</button><a class="link" href="{prefix}{story_rel}" download="{file_slug}-story.png">Download the image</a></span>
      </div>
    </div>
  </div>
</dialog>
<div class="toast" id="toast" role="status" aria-live="polite"></div>
<script>
{{
  var MENUS={json.dumps(menus)};
  var desktop=matchMedia('(hover: hover) and (pointer: fine)').matches&&innerWidth>=700;
  var cm=document.getElementById('calmenu'),sp=document.getElementById('sharepanel');
  [cm,sp].forEach(function(d){{d.addEventListener('click',function(e){{if(e.target===d||e.target.closest('[data-close]'))d.close()}})}});
  document.querySelectorAll('[data-cal]').forEach(function(b){{b.addEventListener('click',function(){{
    var m=MENUS[+b.dataset.cal];document.getElementById('calmenu-h').textContent=m.label;
    document.getElementById('o-apple').href=m.ics;document.getElementById('o-ics').href=m.ics;
    document.getElementById('o-google').href=m.google;document.getElementById('o-outlook').href=m.outlook;
    if(desktop){{
      var r=b.getBoundingClientRect(),w=Math.max(r.width,300);
      cm.classList.add('pop');cm.style.width=w+'px';cm.style.left=Math.min(r.left,innerWidth-w-16)+'px';cm.style.top=(r.bottom+8)+'px';
      cm.show();setTimeout(function(){{document.addEventListener('click',outside)}},0);
    }}else{{cm.showModal()}}
  }})}});
  function outside(e){{if(!cm.contains(e.target)){{cm.close()}}}}
  cm.addEventListener('close',function(){{document.removeEventListener('click',outside)}});
  addEventListener('scroll',function(){{if(cm.open&&cm.classList.contains('pop'))cm.close()}},{{passive:true}});
  document.addEventListener('keydown',function(e){{if(e.key==='Escape'&&cm.open)cm.close()}});
  cm.querySelectorAll('.opt').forEach(function(o){{o.addEventListener('click',function(){{setTimeout(function(){{cm.close()}},150)}})}});
  var title={json.dumps(p_title)}, text={json.dumps(share_text)};
  var url={json.dumps(url)}||location.href.replace(/index\\.html$/,'');
  document.getElementById('url-line').textContent=url.replace(/^https?:\\/\\//,'').replace(/\\/$/,'');
  var toast=document.getElementById('toast'),t;
  function say(m){{var d=document.querySelector('dialog[open]');(d||document.body).appendChild(toast);toast.textContent=m;toast.classList.add('on');clearTimeout(t);t=setTimeout(function(){{toast.classList.remove('on')}},3800)}}
  function copy(){{try{{return navigator.clipboard.writeText(url)}}catch(e){{return Promise.reject(e)}}}}
  function showView(q){{document.getElementById('sp-main').hidden=q;document.getElementById('sp-qr').hidden=!q}}
  document.getElementById('sp-story').addEventListener('click',function(){{showView(true)}});
  document.getElementById('sp-back').addEventListener('click',function(){{showView(false)}});
  document.getElementById('sp-copy').addEventListener('click',function(){{var b=this;copy().then(function(){{b.textContent='Copied'}},function(){{document.getElementById('sp-url').select()}});setTimeout(function(){{b.textContent='Copy'}},2200)}});
  sp.addEventListener('close',function(){{showView(false)}});
  document.getElementById('share').addEventListener('click',function(){{
    if(desktop){{sp.showModal();return}}
    if(navigator.share){{navigator.share({{title:title,text:text,url:url}}).catch(function(){{}})}}
    else{{copy().then(function(){{say('Link copied')}},function(){{say(url)}})}}
  }});
  var storyFile=null;
  fetch('{prefix}{story_rel}').then(function(r){{return r.blob()}}).then(function(b){{storyFile=new File([b],'{file_slug}-story.png',{{type:'image/png'}})}}).catch(function(){{}});
  document.getElementById('story').addEventListener('click',function(){{
    copy().catch(function(){{}});
    if(storyFile&&navigator.canShare&&navigator.canShare({{files:[storyFile]}})){{
      navigator.share({{files:[storyFile]}}).catch(function(){{}});
      say('Pick Instagram, then Story. The link is copied for the Link sticker.');
    }}else{{
      var a=document.createElement('a');a.href='{prefix}{story_rel}';a.download='{file_slug}-story.png';document.body.appendChild(a);a.click();a.remove();
      say('Story image saved and link copied. Post it, then add the Link sticker.');
    }}
  }});
}}
</script>'''

# ---------- calendar files ----------
VTZ = """BEGIN:VTIMEZONE
TZID:America/Los_Angeles
BEGIN:DAYLIGHT
TZOFFSETFROM:-0800
TZOFFSETTO:-0700
TZNAME:PDT
DTSTART:19700308T020000
RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=2SU
END:DAYLIGHT
BEGIN:STANDARD
TZOFFSETFROM:-0700
TZOFFSETTO:-0800
TZNAME:PST
DTSTART:19701101T020000
RRULE:FREQ=YEARLY;BYMONTH=11;BYDAY=1SU
END:STANDARD
END:VTIMEZONE"""

def ics_escape(s):
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

def vevents(ev):
    out = []
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    loc = ev["location"] + (", " + ev["address"] if ev["address"] else "")
    link = f"{SITE_URL}/{ev['slug']}/" if SITE_URL else ""
    for i, inst in enumerate(ev["instances"]):
        s, e = parse(inst["start"]), parse(inst["end"])
        # The UID is tied to the date and time, so it stays the same on every rebuild (subscribed calendars
        # update in place instead of duplicating) and a moved time replaces the old entry.
        uid = f"{ev['slug']}-{s:%Y%m%dT%H%M}@yakimafoursquare.org"
        name = (("Postponed: " if ev.get("postponed") else "Canceled: ") if ev.get("canceled") else "") + ev["name"]
        lines = ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{stamp}", f"SUMMARY:{ics_escape(name)}"]
        if ev.get("all_day"):
            lines += [f"DTSTART;VALUE=DATE:{s:%Y%m%d}", f"DTEND;VALUE=DATE:{e:%Y%m%d}"]
        else:
            lines += [f"DTSTART;TZID={TZ}:{s:%Y%m%dT%H%M%S}", f"DTEND;TZID={TZ}:{e:%Y%m%dT%H%M%S}"]
        if ev.get("recurrence") and len({parse(x["start"]).date() for x in ev["instances"]}) <= 1:
            lines.append(f"RRULE:FREQ={ev['recurrence']['freq']};BYDAY={ev['recurrence']['byday']}")
        lines += [f"LOCATION:{ics_escape(loc)}", f"DESCRIPTION:{ics_escape(ev['description'] + (' ' + link if link else ''))}"]
        if link: lines.append(f"URL:{link}")
        if ev.get("canceled"):
            lines.append("STATUS:CANCELLED")
        else:
            lines.append("STATUS:CONFIRMED")
            # Built-in reminders: the evening before (all-day) or a day before, and two hours before.
            alarms = ["-PT15H"] if ev.get("all_day") else ["-P1D", "-PT2H"]
            for trig in alarms:
                lines += ["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{ics_escape(ev['name'])}", f"TRIGGER:{trig}", "END:VALARM"]
        lines.append("END:VEVENT")
        out.append("\r\n".join(lines))
    return out

def fold(text):
    """Calendar files want lines of at most 75 bytes; longer ones continue on the next line after a space."""
    out = []
    for line in text.split("\r\n"):
        b = line.encode()
        while len(b) > 75:
            cut = 75 if not out or not out[-1].startswith("") else 74
            while cut > 0 and (b[cut] & 0xC0) == 0x80: cut -= 1
            out.append(b[:cut].decode()); b = b" " + b[cut:]
        out.append(b.decode())
    return "\r\n".join(out)

def calendar(evs, name):
    body = "\r\n".join(sum((vevents(e) for e in evs), []))
    return "\r\n".join(["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Yakima Foursquare Church//Events//EN",
                        "CALSCALE:GREGORIAN", "METHOD:PUBLISH", f"X-WR-CALNAME:{name}", f"X-WR-TIMEZONE:{TZ}",
                        "REFRESH-INTERVAL;VALUE=DURATION:PT6H", "X-PUBLISHED-TTL:PT6H",
                        VTZ.replace("\n", "\r\n"), fold(body), "END:VCALENDAR"]) + "\r\n"

# ---------- share images ----------
FONT_CSS = """@font-face{font-family:'Poppins';font-weight:300;src:url(FONTS/poppins-latin-300-normal.woff2)}
@font-face{font-family:'Poppins';font-weight:800;src:url(FONTS/poppins-latin-800-normal.woff2)}
@font-face{font-family:'Poppins';font-weight:500;src:url(FONTS/poppins-latin-500-normal.woff2)}
@font-face{font-family:'Poppins';font-weight:600;src:url(FONTS/poppins-latin-600-normal.woff2)}
@font-face{font-family:'Poppins';font-weight:700;src:url(FONTS/poppins-latin-700-normal.woff2)}
@font-face{font-family:'Inter Tight';font-weight:500;src:url(FONTS/inter-tight-latin-500-normal.woff2)}
@font-face{font-family:'Inter Tight';font-weight:600;src:url(FONTS/inter-tight-latin-600-normal.woff2)}
@font-face{font-family:'Inter Tight';font-weight:700;src:url(FONTS/inter-tight-latin-700-normal.woff2)}
@font-face{font-family:'Plex';font-weight:500;src:url(FONTS/ibm-plex-mono-latin-500-normal.woff2)}
*{margin:0;box-sizing:border-box}body{font-family:'Inter Tight';-webkit-font-smoothing:antialiased}.mono{font-family:'Plex';letter-spacing:.08em}"""

def share_line(ev):
    if ev.get("recurrence"):
        return (ev["when_line"] + " · " + ev["when_detail"]).upper()
    d = first_start(ev)
    return f"{DOW[d.weekday()]} {MON[d.month-1]} {d.day} · {ev['when_detail'].upper()}"


# The seasonal tile system from yakimafoursquare.org (Custom CSS "yfcXmas"), scoped to .xt so it can't leak.
TILE_CSS = """
.xt{--x-terra:#c4503a;--x-forest:#15301f;--x-moss:#2f5b3e;--x-clay:#d9a08f;--x-cream:#ede4d6;--x-gold:#b08d3f}
.xt .xf-terra{background:var(--x-terra)}.xt .xf-forest{background:var(--x-forest)}.xt .xf-clay{background:var(--x-clay)}.xt .xf-cream{background:var(--x-cream)}
.xt .xm-terra{--x-m:var(--x-terra)}.xt .xm-forest{--x-m:var(--x-forest)}.xt .xm-clay{--x-m:var(--x-clay)}.xt .xm-cream{--x-m:var(--x-cream)}.xt .xm-gold{--x-m:var(--x-gold)}.xt .xm-moss{--x-m:var(--x-moss)}
.xt .xb{position:relative;overflow:hidden;aspect-ratio:1/1}
.xt .xb::before{content:"";position:absolute;inset:0}
.xt .xb-solid::before{display:none}
.xt .xb-qc::before{background:var(--x-m);border-radius:0 100% 0 0}.xt .xb-qc.xr1::before{border-radius:0 0 100% 0}.xt .xb-qc.xr2::before{border-radius:100% 0 0 0}.xt .xb-qc.xr3::before{border-radius:0 0 0 100%}
.xt .xb-hc::before{background:var(--x-m);border-radius:100% 100% 0 0}.xt .xb-hc.xr1::before{border-radius:0 100% 100% 0}.xt .xb-hc.xr2::before{border-radius:0 0 100% 100%}.xt .xb-hc.xr3::before{border-radius:100% 0 0 100%}
.xt .xb-leaf::before{background:radial-gradient(circle at 0% 0%,var(--x-m) 0,var(--x-m) 50%,transparent 50.5%),radial-gradient(circle at 100% 100%,var(--x-m) 0,var(--x-m) 50%,transparent 50.5%)}
.xt .xb-arc::before{background:radial-gradient(circle at 0% 100%,transparent 0,transparent 14%,var(--x-m) 14.5%,var(--x-m) 26%,transparent 26.5%,transparent 38%,var(--x-m) 38.5%,var(--x-m) 50%,transparent 50.5%,transparent 62%,var(--x-m) 62.5%,var(--x-m) 74%,transparent 74.5%,transparent 86%,var(--x-m) 86.5%,var(--x-m) 98%,transparent 98.5%)}
.xt .xb-vs::before{background:repeating-linear-gradient(90deg,var(--x-m) 0,var(--x-m) 4px,transparent 4px,transparent 11px)}
.xt .xb-hs::before{background:repeating-linear-gradient(0deg,var(--x-m) 0,var(--x-m) 4px,transparent 4px,transparent 11px)}
.xt .xb-dash::before{background:repeating-linear-gradient(90deg,var(--x-m) 0,var(--x-m) 14px,transparent 14px,transparent 26px);top:50%;height:3px;bottom:auto}
.xt .xb-star::before{background:var(--x-m);inset:16%;clip-path:polygon(50% 0%,58% 36%,79% 21%,64% 42%,100% 50%,64% 58%,79% 79%,58% 64%,50% 100%,42% 64%,21% 79%,36% 58%,0% 50%,36% 42%,21% 21%,42% 36%)}
.xt .xb-ring::before{border:7px solid var(--x-m);border-radius:50%;background:transparent;inset:16%}
.xt .xb-candle::before{background:var(--x-m);left:44%;right:44%;top:34%;bottom:10%}
.xt .xb-candle::after{content:"";position:absolute;left:47.5%;right:47.5%;top:18%;height:13%;background:var(--x-gold);border-radius:50% 50% 50% 50%/60% 60% 40% 40%}
"""
TILE_MOTION = """
@keyframes xFlame{0%,100%{transform:scale(1,1)}12%{transform:scale(.95,1.14)}26%{transform:scale(1.04,.94)}40%{transform:scale(.97,1.1)}54%{transform:scale(1.03,.97)}68%{transform:scale(.96,1.12)}84%{transform:scale(1.02,.98)}}
@keyframes xTwinkle{0%,100%{transform:scale(1) rotate(0)}50%{transform:scale(.84) rotate(7deg);opacity:.7}}
@keyframes xRadiate{0%,100%{transform:scale(1)}50%{transform:scale(1.14);opacity:.6}}
@keyframes xDeal{from{opacity:0;transform:scale(.6)}to{opacity:1;transform:none}}
.xt .xb-candle::after{transform-origin:50% 100%;animation:xFlame 2.6s ease-in-out infinite}
.xt .xb-star::before{animation:xTwinkle 5.4s ease-in-out infinite}
.xt .xb-arc::before{transform-origin:0% 100%;animation:xRadiate 7.5s ease-out infinite}
.xt .xb{animation:xDeal .6s cubic-bezier(.22,.9,.3,1) both}
.xt .xb:nth-child(3n){animation-delay:.12s}.xt .xb:nth-child(3n+1){animation-delay:.24s}.xt .xb:nth-child(4n){animation-delay:.36s}
@media (prefers-reduced-motion:reduce){.xt .xb,.xt .xb::before,.xt .xb::after{animation:none!important}}
"""

def theme_of(ev):
    th = data.get("themes", {}).get(ev.get("theme") or "") if ev.get("theme") else None
    if th and th.get("brand_2027_only") and not BRAND27: return None   # no early reveal of the 2027 look
    return th

def tiles_html(cells):
    out = []
    for c in cells:
        f, sh, mk, *r = c.split()
        if f.startswith("#"):   # a plain color block, as in the 2027 brand grid
            out.append(f'<div class="xb xb-{sh}" style="background:{f}"></div>'); continue
        out.append(f'<div class="xb xf-{f} xb-{sh} xm-{mk}{" x" + r[0] if r else ""}"></div>')
    return "".join(out)

def theme_title(ev, th, acc_style):
    """The title as the built page sets it: 'Gift to the {World.}' puts World. in the accent color."""
    t = th.get("title")
    if not t: return E(ev["name"])
    return re.sub(r"\{(.+?)\}", lambda m: f'<span {acc_style}>{E(m.group(1))}</span>', E(t))

def theme_times(ev):
    """'2:00 and 4:00' + ' PM' the way the built pages set it."""
    insts = ev["instances"]
    if ev.get("all_day"): return ["All day"], ""
    first = parse(insts[0]["start"]).date()
    ts = sorted({parse(i["start"]) for i in insts if parse(i["start"]).date() == first})
    nums = [fmt_time(t).rsplit(" ", 1)[0] for t in ts]
    ampm = {fmt_time(t).rsplit(" ", 1)[1] for t in ts}
    return nums, (fmt_time(ts[0]).rsplit(" ", 1)[1] if len(ampm) == 1 else "")


# ---- 2027 vision styles, taken from the comps: "wall" (the foyer vision wall) and "gradient" (the blurred field) ----
def _hex_light(c): return sum(int(c[i:i+2], 16) for i in (1, 3, 5)) > 450

def vision_block(ev, th, scale, kind):
    """The vision look at a given size. kind: head | og | story. Returns inner HTML for a positioned box."""
    nums, ampm = theme_times(ev)
    d0 = parse(ev["instances"][0]["start"])
    when = f'{DAYNAME[d0.weekday()].upper()} · {MONNAME[d0.month-1].upper()} {d0.day}'
    times = " & ".join(nums) + (f" {ampm}" if ampm else "")
    st = th.get("style")
    k = scale
    if st == "wall":
        return f"""<div style="position:relative;width:100%;height:100%;background:{th['bg']};color:{th['ink']};overflow:hidden">
 <div style="position:absolute;left:{th['_sql']};top:{th['_sqt']};width:{th['_sqw']};aspect-ratio:1;background:{th['accent']}"></div>
 <div style="position:absolute;left:{9 if kind!='head' else 8}%;right:6%;top:{24 if kind!='story' else 34}%;">
  <div style="font-weight:800;letter-spacing:-.04em;line-height:.8;font-size:{th['_h']}px">vision</div>
  <div style="margin-top:{th['_g']}px;font-weight:700;text-transform:uppercase;letter-spacing:.01em;line-height:1.02;font-size:{th['_s']}px;max-width:{th['_w']}">{E(th.get('statement',''))}</div>
 </div>
 <div style="position:absolute;left:{9 if kind!='head' else 8}%;bottom:{th['_b']}px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;font-size:{th['_m']}px;line-height:1.35">{E(ev['name'])}<br><span style="color:{th['accent']}">{when} · {E(times)}</span></div>
</div>"""
    # gradient
    return f"""<div style="position:relative;width:100%;height:100%;overflow:hidden;background:#B7AB92;color:#F4EEE4">
 <div style="position:absolute;inset:-20%;background:
   radial-gradient(38% 42% at 22% 78%, #0F2A1C 0%, rgba(15,42,28,0) 70%),
   radial-gradient(40% 44% at 34% 62%, #3E6B2E 0%, rgba(62,107,46,0) 72%),
   radial-gradient(30% 30% at 52% 70%, #B7A33E 0%, rgba(183,163,62,0) 70%),
   radial-gradient(40% 36% at 86% 92%, #C4923A 0%, rgba(196,146,58,0) 70%),
   radial-gradient(36% 36% at 80% 64%, #3B4A3F 0%, rgba(59,74,63,0) 70%);filter:blur({th['_blur']}px)"></div>
 <div style="position:absolute;inset:0;background:url('data:image/svg+xml;utf8,<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%22160%22 height=%22160%22><filter id=%22n%22><feTurbulence baseFrequency=%22.9%22 numOctaves=%222%22/></filter><rect width=%22160%22 height=%22160%22 filter=%22url(%23n)%22 opacity=%22.16%22/></svg>')"></div>
 <div style="display:{th.get('_side','block')};position:absolute;left:{th['_side_l']};bottom:{th['_b']}px;transform:rotate(-90deg);transform-origin:left bottom;width:max-content;font-weight:300;font-size:{th.get('_sm', th['_m']*1.05):.0f}px;line-height:1.05;translate:{th['_m']*2.4:.0f}px 0">{E(th.get('side',''))}</div>
 <div style="position:absolute;left:{th['_hl']};right:{th['_r']};bottom:{th['_b']}px;text-align:left">
  <div style="font-weight:700;text-transform:uppercase;letter-spacing:-.01em;line-height:1.02;font-size:{th['_h']}px">{E(ev['name']).replace(' ', '<br>', 1)}</div>
  <div style="margin-top:{th['_g']}px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;font-size:{th['_m']}px">{when} · {E(times)}</div>
 </div>
</div>"""

def _vision_sizes(th, kind):
    t = dict(th)
    wall = th.get("style") == "wall"
    if kind == "og":
        t.update(_h=190 if wall else 120, _s=36, _w="15ch", _g=22, _b=54, _m=22, _sm=16, _r="64px", _hl="150px", _side_l="64px", _blur=40,
                 _sql="27%", _sqt="10%", _sqw="24%")
    elif kind == "story":
        t.update(_h=250 if wall else 168, _s=54, _w="14ch", _g=34, _b=120, _m=30, _r="60px", _hl="150px", _side_l="72px", _blur=60,
                 _sql="40%", _sqt="27%", _sqw="46%")
    return t

def vision_og_html(ev, fonts, th):
    t = _vision_sizes(th, "og")
    return f"""<html><head><style>{FONT_CSS.replace('FONTS', fonts)}</style></head><body style="font-family:'Poppins'">
<div style="width:1200px;height:630px">{vision_block(ev, t, 1, "og")}</div></body></html>"""

def vision_story_html(ev, fonts, th):
    t = _vision_sizes(th, "story")
    return f"""<html><head><style>{FONT_CSS.replace('FONTS', fonts)}</style></head><body style="font-family:'Poppins'">
<div style="width:1080px;height:1920px">{vision_block(ev, t, 1, "story")}</div></body></html>"""

def themed_og_html(ev, fonts, th):
    if th.get("style") in ("wall", "gradient"): return vision_og_html(ev, fonts, th)
    d0 = parse(ev["instances"][0]["start"])
    nums, ampm = theme_times(ev)
    times = ' <span style="font-size:34px;color:VAR">and</span> '.replace("VAR", th["accent"]).join(nums)
    dark = sum(int(th["ink"][i:i+2], 16) for i in (1, 3, 5)) > 450   # light text means a dark panel
    logo = (ROOT / ("static/img/logo-inverted.png" if dark else "static/img/logo-ink.png")).resolve().as_uri()
    name = theme_title(ev, th, f'style="color:{th["accent"]}"')
    grid = (f'<div class="xt" style="width:630px;height:630px;display:grid;grid-template-columns:repeat(4,1fr)">{tiles_html(th["tiles"][:16])}</div>'
            if th.get("tiles") else f'<div style="width:430px;height:630px;background:{th["panel"]};display:flex;align-items:center;justify-content:center"><div style="width:300px;height:300px;border-radius:50%;background:{th["accent"]}"></div></div>')
    return f"""<html><head><style>{FONT_CSS.replace('FONTS', fonts)}{TILE_CSS}</style></head><body>
<div style="width:1200px;height:630px;display:flex;background:{th['bg']}">
 <div style="flex:1;background:{th['panel']};color:{th['ink']};padding:56px 56px 60px;display:flex;flex-direction:column;justify-content:space-between">
  <img src="{logo}" style="height:120px;align-self:flex-start">
  <div style="display:flex;flex-direction:column;gap:18px">
   <span style="font-size:20px;font-weight:700;letter-spacing:.2em;text-transform:uppercase;color:{th['label']}"><span style="display:inline-block;width:14px;height:14px;background:{th['sq']};margin-right:16px"></span>{E(DAYNAME[d0.weekday()])}, {E(MONNAME[d0.month-1])} {d0.day}</span>
   <span style="font-size:{84 if len(ev['name'])<16 else 68}px;line-height:.92;font-weight:700;letter-spacing:-.045em">{name}</span>
   <span style="font-size:72px;line-height:.9;font-weight:700;letter-spacing:-.045em">{times}{(' <span style="font-size:30px;opacity:.7">' + ampm + '</span>') if ampm else ''}</span>
  </div>
 </div>{grid}
</div></body></html>"""

def og_html(ev, fonts, logo):
    th = theme_of(ev)
    if th: return themed_og_html(ev, fonts, th)
    m = MIN[ev["ministry"]]; big, is_label = hero_text(ev)
    meta = share_line(ev)
    return f"""<html><head><style>{FONT_CSS.replace('FONTS', fonts)}</style></head><body>
<div style="width:1200px;height:630px;background:{card_color(ev)};color:#F2F1EC;padding:60px 64px 64px;display:flex;flex-direction:column;justify-content:space-between">
 <div style="display:flex;justify-content:space-between;align-items:flex-start"><img src="{logo}" style="height:150px">{shape_svg(ev["ministry"], "#F2F1EC", 92)}</div>
 <div style="display:flex;justify-content:space-between;align-items:flex-end;gap:40px">
  <span style="font-size:{230 if is_label else 300}px;line-height:.78;font-weight:700;letter-spacing:-.06em">{big}</span>
  <span style="display:flex;flex-direction:column;align-items:flex-end;gap:14px;text-align:right;max-width:560px">
   <span style="font-size:{64 if len(ev['name'])<18 else 54}px;line-height:1;font-weight:600;letter-spacing:-.03em">{E(ev['name'])}</span>
   <span class="mono" style="font-size:22px">{E(meta)}</span></span>
 </div></div></body></html>"""

def time_range(ev):
    a, b = parse(ev["instances"][0]["start"]), parse(ev["instances"][0]["end"])
    if (a.hour < 12) == (b.hour < 12):
        return fmt_time(a).rsplit(" ", 1)[0] + "–" + fmt_time(b)
    return fmt_time(a) + "–" + fmt_time(b)

def upcoming_dates(ev, n=5):
    t0 = today()
    days = sorted({parse(i["start"]).date() for i in ev["instances"]})
    future = [d for d in days if d >= t0]
    if len(days) > 1 or not ev.get("recurrence"):
        return future[:n]
    wd = ["MO","TU","WE","TH","FR","SA","SU"].index(ev["recurrence"]["byday"])
    d = max(t0, days[0]); d += dt.timedelta(days=(wd - d.weekday()) % 7)
    return [d + dt.timedelta(weeks=k) for k in range(n)]

def dates_story_html(ev, fonts, logo):
    """Weekly events: name, day · place · time, then the next dates. Skipped weeks never appear."""
    color = card_color(ev); t0 = today()
    day = DAYNAME[first_start(ev).weekday()] + "s"
    place = ev["location"] if ev["location"] not in ("", "At home", SITE_NAME) else ""
    meta = E(" · ".join(x for x in [day, place] if x).upper()) + "<br>" + E(time_range(ev).upper())
    dates = upcoming_dates(ev, 5)
    def tag(d):
        return "TONIGHT" if d == t0 else "TOMORROW" if d == t0 + dt.timedelta(days=1) else ""
    rows = "".join(f'<div style="display:grid;grid-template-columns:120px 1fr auto;align-items:baseline;gap:24px;padding:26px 0 22px;border-top:3px solid #111"><span class="mono" style="font-size:30px;color:#2B2B29">{DOW[d.weekday()]}</span><span style="font-size:104px;line-height:.9;font-weight:600;letter-spacing:-.04em">{MONNAME[d.month-1][:3]} {d.day}</span><span class="mono" style="font-size:28px;color:{color}">{tag(d)}</span></div>' for d in dates)
    nm = ev["name"]
    size = 190 if len(nm) <= 6 else 150 if len(nm) <= 14 else 118
    return f"""<html><head><style>{FONT_CSS.replace('FONTS', fonts)}</style></head><body>
<div style="width:1080px;height:1920px;background:#F2F1EC;color:#111;padding:76px 76px 270px;display:flex;flex-direction:column;gap:56px">
 <div style="flex-grow:1;background:{color};color:#F2F1EC;padding:60px;display:flex;flex-direction:column;justify-content:space-between;gap:60px">
  <div style="display:flex;justify-content:space-between;align-items:flex-start"><img src="{logo}" style="height:170px">{shape_svg(ev["ministry"], "#F2F1EC", 120)}</div>
  <div style="display:flex;flex-direction:column;gap:26px">
   <span style="font-size:{size}px;line-height:.86;font-weight:700;letter-spacing:-.05em;text-wrap:balance">{E(nm)}</span>
   <span class="mono" style="font-size:30px;line-height:1.35">{meta}</span>
  </div>
 </div>
 <div style="display:flex;flex-direction:column"><span class="mono" style="font-size:28px;padding-bottom:18px;color:#2B2B29">NEXT DATES</span>{rows}</div>
</div></body></html>"""

def themed_story_html(ev, fonts, th):
    if th.get("style") in ("wall", "gradient"): return vision_story_html(ev, fonts, th)
    d0 = parse(ev["instances"][0]["start"])
    nums, ampm = theme_times(ev)
    times = f' <span style="font-size:60px;color:{th["accent"]}">and</span> '.join(nums)
    dark = sum(int(th["ink"][i:i+2], 16) for i in (1, 3, 5)) > 450   # light text means a dark panel
    logo = (ROOT / ("static/img/logo-inverted.png" if dark else "static/img/logo-ink.png")).resolve().as_uri()
    t = th.get("tiles", [])
    row = lambda cells: f'<div class="xt" style="display:grid;grid-template-columns:repeat(4,1fr);width:1080px">{tiles_html(cells)}</div>'
    top = row(t[:4]) if t else ""
    dot = "" if t else f'<div style="position:absolute;right:84px;top:84px;width:300px;height:300px;border-radius:50%;background:{th["accent"]}"></div>'
    bot = row(t[8:12]) if t else ""
    return f"""<html><head><style>{FONT_CSS.replace('FONTS', fonts)}{TILE_CSS}</style></head><body>
<div style="width:1080px;height:1920px;display:flex;flex-direction:column;background:{th['bg']}">
 {top}
 <div style="flex:1;position:relative;background:{th['panel']};color:{th['ink']};padding:84px 84px 110px;display:flex;flex-direction:column;justify-content:space-between">{dot}
  <img src="{logo}" style="height:150px;align-self:flex-start">
  <div style="display:flex;flex-direction:column;gap:30px">
   <span style="font-size:30px;font-weight:700;letter-spacing:.2em;text-transform:uppercase;color:{th['label']}"><span style="display:inline-block;width:20px;height:20px;background:{th['sq']};margin-right:22px"></span>{E(DAYNAME[d0.weekday()])}, {E(MONNAME[d0.month-1])} {d0.day}</span>
   <span style="font-size:{150 if len(th.get('title') or ev['name'])<16 else 118}px;line-height:.9;font-weight:700;letter-spacing:-.05em">{theme_title(ev, th, f'style="color:{th["accent"]}"')}</span>
   <span style="font-size:130px;line-height:.9;font-weight:700;letter-spacing:-.05em">{times}{(' <span style="font-size:54px;opacity:.7">' + ampm + '</span>') if ampm else ''}</span>
   <span class="mono" style="font-size:28px;opacity:.75">{E(ADDRESS.upper() if ev.get("address") else (ev.get("location") or "").upper())}</span>
  </div>
 </div>
 {bot}
</div></body></html>"""

def story_html(ev, fonts, logo):
    th = theme_of(ev)
    if th: return themed_story_html(ev, fonts, th)
    if ev.get("recurrence"):
        return dates_story_html(ev, fonts, logo)
    m = MIN[ev["ministry"]]; big, is_label = hero_text(ev)
    meta = share_line(ev)
    loc = ADDRESS.upper() if ev["address"] else ""
    return f"""<html><head><style>{FONT_CSS.replace('FONTS', fonts)}</style></head><body>
<div style="width:1080px;height:1920px;background:#F2F1EC;color:#111;padding:76px 76px 300px;display:flex;flex-direction:column;gap:60px">
 <div style="flex-grow:1;background:{card_color(ev)};color:#F2F1EC;padding:64px 60px 60px;display:flex;flex-direction:column;justify-content:space-between">
  <div style="display:flex;justify-content:space-between;align-items:flex-start"><img src="{logo}" style="height:230px">{shape_svg(ev["ministry"], "#F2F1EC", 130)}</div>
  <span style="font-size:{360 if is_label else 500}px;line-height:.78;font-weight:700;letter-spacing:-.06em">{big}</span>
 </div>
 <div style="display:flex;flex-direction:column;gap:22px">
  <span style="font-size:{124 if len(ev['name'])<16 else 96}px;line-height:.95;font-weight:600;letter-spacing:-.04em">{E(ev['name'])}</span>
  <span class="mono" style="font-size:32px;color:#2B2B29;line-height:1.4">{E(meta)}{"<br>" + E(loc) if loc else ""}</span>
 </div></div></body></html>"""

def site_og_html(fonts, logo):
    return f"""<html><head><style>{FONT_CSS.replace('FONTS', fonts)}</style></head><body>
<div style="width:1200px;height:630px;background:#F2F1EC;color:#111;padding:60px 64px 64px;display:flex;flex-direction:column;justify-content:space-between">
 <div style="display:flex;justify-content:space-between"><img src="{logo}" style="height:150px"><span class="mono" style="font-size:22px">EVENTS</span></div>
 <span style="font-size:150px;line-height:.9;font-weight:600;letter-spacing:-.04em">What’s on</span></div></body></html>"""

# ---------- ministry calendars ----------
MIN_DAYS = 120   # one-time events listed on a ministry page

def ministry_slug(key):
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"['’]", "", MIN[key]["label"].lower())).strip("-")

def ministries_in(events):
    keys = [k for k in data.get("show", []) if k in MIN]
    for e in events:
        if e["ministry"] not in ("special", "general") and e["ministry"] not in keys:
            keys.append(e["ministry"])
    return keys

def ministry_items(key, events, t0):
    evs = [e for e in events if e["ministry"] == key]
    weekly = [e for e in evs if e.get("recurrence")]
    once = []
    for e in evs:
        if e.get("recurrence"): continue
        for d, ts in occurrences(e, t0):
            if (d - t0).days < MIN_DAYS:
                once.append((d, ts, e))
    once.sort(key=lambda x: (x[0], x[1][0]))
    return evs, weekly, once

def ministry_lines(key, events, t0, n=6):
    """Short lines for the share images: weekly first, then dated."""
    _, weekly, once = ministry_items(key, events, t0)
    out = []
    for e in weekly:
        out.append((f"EVERY {DAYNAME[first_start(e).weekday()].upper()}", e["name"], e["when_detail"].upper()))
    for d, ts, e in once:
        when = "ALL DAY" if e.get("all_day") else times_line([t.time() for t in ts]).upper()
        out.append((f"{DOW[d.weekday()]} {MON[d.month-1]} {d.day}", e["name"], when))
    return out[:n]

def render_ministry(key, events):
    prefix = "../../"
    t0 = today()
    m = MIN[key]; label = m["label"]; slug = ministry_slug(key)
    evs, weekly, once = ministry_items(key, events, t0)
    rows_w = "".join(f'''<a class="row" href="{page_link(prefix, e["slug"])}">
  <span class="tile" style="background:{m["tint"]}" aria-hidden="true"><span class="tile-top" style="color:{m["label_color"]}">EVERY</span><span class="tile-big" style="color:{m["ink"]};font-size:16px">{DOW[first_start(e).weekday()]}</span></span>
  <span class="row-text"><span class="row-when">Every {DAYNAME[first_start(e).weekday()]} · {E(e["when_detail"])}</span><span class="row-title">{E(e["name"])}</span><span class="row-meta">{E(e["location"])}</span></span>
</a>''' for e in weekly)
    rows_o = "".join(f'''<a class="row" href="{page_link(prefix, e["slug"])}">
  {date_tile(e, d)}
  <span class="row-text"><span class="row-when">{DAYNAME[d.weekday()][:3]}, {MONNAME[d.month-1][:3]} {d.day} · {"All day" if e.get("all_day") else times_line([t.time() for t in ts])}</span><span class="row-title">{E(e["name"])}</span><span class="row-meta">{E(e["location"] or "At home")}</span></span>
</a>''' for d, ts, e in once)
    sections = ""
    if rows_w: sections += f'<section class="group"><h2 class="group-h">Every week</h2>{rows_w}</section>'
    if rows_o: sections += f'<section class="group"><h2 class="group-h">Coming up</h2>{rows_o}</section>'
    if not sections: sections = '<p class="empty">Nothing on the calendar yet. Subscribe and new dates will show up on your calendar on their own.</p>'
    parts = []
    if weekly: parts.append("Every " + " & ".join(sorted({DAYNAME[first_start(e).weekday()] for e in weekly})))
    if once: parts.append(f"{len(once)} {'date' if len(once) == 1 else 'dates'} coming up")
    stat = " · ".join(parts + [SITE_NAME])
    link = f"{SITE_URL or PUBLIC_URL}/m/{slug}/"
    url = f"{SITE_URL}/m/{slug}/" if SITE_URL else ""
    feed_https = f"{SITE_URL or PUBLIC_URL}/m/{slug}.ics"
    feed_webcal = "webcal://" + feed_https.split("://", 1)[1]
    q = urllib.parse.quote
    menus = [{"label": f"Subscribe to {label} in…", "ics": feed_webcal,
              "google": "https://calendar.google.com/calendar/r?cid=" + q(feed_webcal),
              "outlook": f"https://outlook.live.com/calendar/0/addfromweb?url={q(feed_https)}&name={q(label + ' · ' + SITE_NAME)}"}]
    summary = f"Everything {label} at {SITE_NAME}"
    share_text = f"{label} at {SITE_NAME}: every upcoming date in one place."
    ui = share_ui(prefix, link, url, menus, f"Share the {label} calendar", f"og/m-{slug}.png", f"story/m-{slug}.png",
                  f"{slug}-calendar", f"{label} calendar", summary, share_text,
                  ["Stays up to date", "Stays up to date", "Stays up to date", "One-time copy"])
    ui = ui.replace('id="o-ics" href="#" download', f'id="o-ics" href="{prefix}m/{slug}.ics" download')
    ui = ui.replace("document.getElementById('o-ics').href=m.ics;", "")
    return f'''<!doctype html><html lang="en"><head>
{head(label + " calendar · " + SITE_NAME, share_text, prefix, "m/" + slug)}
</head><body>
<script>if(matchMedia('(hover: hover) and (pointer: fine)').matches&&innerWidth>=700)document.documentElement.classList.add('is-desktop')</script>
<div class="page">
<header class="bar"><a href="{page_link(prefix)}" class="back">← All events</a><a href="{page_link(prefix)}"><img class="logo logo-sm" src="{prefix}static/img/logo-ink.png" alt="{SITE_NAME}" width="82" height="30"></a></header>
<div class="ev-grid">
<div class="cover"><img src="{prefix}og/m-{slug}.png" alt="" width="1200" height="630"></div>
<div class="ev-main">
<section class="ev-head">
  <span class="mono muted">MINISTRY CALENDAR</span>
  <h1 class="ev-title">{E(label)}</h1>
  <p class="host">{E(stat)}</p>
</section>
<div class="card">
  <button class="btn btn-solid" type="button" data-cal="0">Subscribe to the {E(label)} calendar</button>
  <p class="card-note">New and changed dates show up on your calendar automatically.</p>
  <div class="btn-row n2 share-row">
    <button class="btn btn-line" type="button" id="share">Share</button>
    <button class="btn btn-line" type="button" id="story">Share to Story</button>
  </div>
</div>
<div class="timeline m-list">{sections}</div>
</div>
</div>
<p class="mono muted center url-line" id="url-line"></p>
</div>
{ui}
</body></html>'''

def ministry_og_html(key, events, fonts, logo):
    m = MIN[key]; lines = ministry_lines(key, events, today(), 3)
    items = "".join(f'<span style="display:flex;flex-direction:column;gap:4px;padding:14px 0;border-top:2px solid rgba(242,241,236,.35)"><span class="mono" style="font-size:18px;opacity:.85">{E(a)} · {E(c)}</span><span style="font-size:32px;font-weight:600;letter-spacing:-.02em;line-height:1.05">{E(b)}</span></span>' for a, b, c in lines)
    if not lines: items = '<span style="padding:14px 0;border-top:2px solid rgba(242,241,236,.35);font-size:32px;font-weight:600;letter-spacing:-.02em;line-height:1.1">Subscribe and new dates show up on your calendar.</span>'
    return f"""<html><head><style>{FONT_CSS.replace('FONTS', fonts)}</style></head><body>
<div style="width:1200px;height:630px;background:{m['deep']};color:#F2F1EC;padding:60px 64px 60px;display:grid;grid-template-columns:1fr 470px;gap:56px">
 <div style="display:flex;flex-direction:column;justify-content:space-between">
  <div style="display:flex;justify-content:space-between;align-items:flex-start"><img src="{logo}" style="height:150px">{shape_svg(key, "#F2F1EC", 84)}</div>
  <div style="display:flex;flex-direction:column;gap:14px"><span class="mono" style="font-size:22px">CALENDAR</span><span style="font-size:{150 if len(m['label'])<8 else 112}px;line-height:.85;font-weight:700;letter-spacing:-.05em">{E(m['label'])}</span></div>
 </div>
 <div style="display:flex;flex-direction:column;justify-content:flex-end">{items}</div>
</div></body></html>"""

def ministry_story_html(key, events, fonts, logo):
    m = MIN[key]; lines = ministry_lines(key, events, today(), 5)
    items = "".join(f'<div style="display:grid;grid-template-columns:300px 1fr;gap:28px;padding:30px 0;border-top:2px solid #111"><span class="mono" style="font-size:28px;line-height:1.35;color:#2B2B29">{E(a)}<br>{E(c)}</span><span style="font-size:56px;line-height:1;font-weight:600;letter-spacing:-.03em">{E(b)}</span></div>' for a, b, c in lines)
    if not lines: items = '<div style="padding:30px 0;border-top:2px solid #111;font-size:56px;line-height:1.05;font-weight:600;letter-spacing:-.03em">Subscribe and new dates show up on your calendar.</div>'
    return f"""<html><head><style>{FONT_CSS.replace('FONTS', fonts)}</style></head><body>
<div style="width:1080px;height:1920px;background:#F2F1EC;color:#111;padding:76px 76px 300px;display:flex;flex-direction:column;gap:56px">
 <div style="flex-grow:1;background:{m['deep']};color:#F2F1EC;padding:60px;display:flex;flex-direction:column;justify-content:space-between;gap:80px">
  <div style="display:flex;justify-content:space-between;align-items:flex-start"><img src="{logo}" style="height:200px">{shape_svg(key, "#F2F1EC", 120)}</div>
  <div style="display:flex;flex-direction:column;gap:18px"><span class="mono" style="font-size:30px">WHAT’S COMING UP</span><span style="font-size:{220 if len(m['label'])<8 else 160}px;line-height:.82;font-weight:700;letter-spacing:-.05em">{E(m['label'])}</span></div>
 </div>
 <div style="display:flex;flex-direction:column">{items}</div>
</div></body></html>"""

def render_images(evs):
    from playwright.sync_api import sync_playwright
    tmp = ROOT / ".render"; tmp.mkdir(exist_ok=True)
    fonts = (ROOT / "static/fonts").resolve().as_uri()
    inv = (ROOT / "static/img/logo-inverted.png").resolve().as_uri()
    ink = (ROOT / "static/img/logo-ink.png").resolve().as_uri()
    (DIST / "og").mkdir(parents=True, exist_ok=True); (DIST / "story").mkdir(parents=True, exist_ok=True)
    jobs = [(site_og_html(fonts, ink), DIST / "og/site.png", 1200, 630)]
    for ev in evs:
        jobs.append((og_html(ev, fonts, inv), DIST / f"og/{ev['slug']}.png", 1200, 630))
        jobs.append((story_html(ev, fonts, inv), DIST / f"story/{ev['slug']}.png", 1080, 1920))
    for key in ministries_in(evs):
        sl = ministry_slug(key)
        jobs.append((ministry_og_html(key, evs, fonts, inv), DIST / f"og/m-{sl}.png", 1200, 630))
        jobs.append((ministry_story_html(key, evs, fonts, inv), DIST / f"story/m-{sl}.png", 1080, 1920))
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH", "/usr/bin/google-chrome"))
        pg = b.new_page()
        for i, (doc, out, w, h) in enumerate(jobs):
            f = tmp / f"{i}.html"; f.write_text(brand(doc))
            pg.set_viewport_size({"width": w, "height": h})
            pg.goto(f.as_uri()); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(150)
            pg.screenshot(path=str(out), clip={"x": 0, "y": 0, "width": w, "height": h})
        b.close()
    shutil.rmtree(tmp)

def main():
    if DIST.exists(): shutil.rmtree(DIST)
    DIST.mkdir()
    shutil.copytree(ROOT / "static", DIST / "static")
    for f in (ROOT / "static").glob("google*.html"):   # Google Search Console ownership file, served at the root
        shutil.copy(f, DIST / f.name)
    for css in ("site-b.css", "site.css"):
        f = DIST / "static" / css
        if f.exists(): f.write_text(brand(f.read_text()))
    from PIL import Image
    for name in ("logo-ink.png",):
        im = Image.open(DIST / "static/img" / name); im.thumbnail((400, 400)); im.save(DIST / "static/img" / name, optimize=True)
    ink = Image.open(ROOT / "static/img/logo-ink.png")
    icon = Image.new("RGBA", (180, 180), (242, 241, 236, 255)); lg = ink.copy(); lg.thumbnail((150, 150))
    icon.alpha_composite(lg, ((180 - lg.width) // 2, (180 - lg.height) // 2)); icon.save(DIST / "static/img/icon.png")
    evs = data["events"]
    (DIST / "index.html").write_text(render_index(evs))
    (DIST / "ics").mkdir()
    for ev in evs:
        (DIST / ev["slug"]).mkdir()
        (DIST / ev["slug"] / "index.html").write_text(render_event(ev))
        (DIST / "ics" / f"{ev['slug']}.ics").write_text(calendar([ev], ev["name"]), newline="")
        sv = services(ev)
        if len(sv) > 1:
            for i, grp in enumerate(sv):
                one = dict(ev, instances=grp, _uid=i)
                (DIST / "ics" / f"{ev['slug']}-{i}.ics").write_text(calendar([one], ev["name"]), newline="")
    (DIST / "calendar.ics").write_text(calendar(evs, "Yakima Foursquare Church"), newline="")
    (DIST / "source.json").write_text(json.dumps(data, ensure_ascii=False))  # last good input, reused if a sync fails
    (DIST / "data.json").write_text(json.dumps({"built": dt.datetime.now(dt.timezone.utc).isoformat(), "events": evs}, ensure_ascii=False))
    (DIST / "m").mkdir()
    for key in ministries_in(evs):
        sl = ministry_slug(key)
        (DIST / "m" / sl).mkdir()
        (DIST / "m" / sl / "index.html").write_text(render_ministry(key, evs))
        (DIST / "m" / f"{sl}.ics").write_text(calendar([e for e in evs if e["ministry"] == key], MIN[key]["label"] + " · " + SITE_NAME), newline="")
    render_images(evs)
    (DIST / "404.html").write_text(f'''<!doctype html><html lang="en"><head>
{head("Event not found · " + SITE_NAME, "This event may have already happened.", "/", canonical=False)}
</head><body><div class="page"><header class="bar"><a href="/"><img class="logo" src="/static/img/logo-ink.png" alt="{SITE_NAME}" width="99" height="36"></a></header>
<main><section class="intro"><h1 class="display">This event has passed</h1><p class="intro-sub">Or the link has changed. Everything coming up is on the events page.</p></section>
<div class="actions" style="position:static;border:0;background:none"><a class="btn btn-solid" href="/">See what’s on</a></div></main></div>
<script>(function(){{var p=location.pathname;if(/^[/]b([/]|$)/.test(p)){{location.replace(p.replace(/^[/]b/,"")||"/");}}}})()</script></body></html>''')
    if os.environ.get("CUSTOM_DOMAIN"):
        (DIST / "CNAME").write_text(os.environ["CUSTOM_DOMAIN"] + "\n")
    import qrcode
    qd = DIST / "qr"; qd.mkdir(exist_ok=True)
    def qr_png(url, path):
        q = qrcode.QRCode(border=2, box_size=24, error_correction=qrcode.constants.ERROR_CORRECT_M); q.add_data(url); q.make()
        q.make_image(fill_color="#111111", back_color="#FFFFFF").save(path)
    base = SITE_URL or PUBLIC_URL
    for ev in evs:
        qr_png(f"{base}/{ev['slug']}/", qd / f"{ev['slug']}.png")
    for key in ministries_in(evs):
        qr_png(f"{base}/m/{ministry_slug(key)}/", qd / f"m-{ministry_slug(key)}.png")
    sh = DIST / "static" / "shapes"; sh.mkdir(parents=True, exist_ok=True)
    for key in {e["ministry"] for e in evs}:
        for nm, col in (("color", MIN[key]["deep"]), ("black", "#111111"), ("white", "#FFFFFF")):
            (sh / f"{ministry_slug(key)}-{nm}.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="512" height="512" fill="{col}">{SHAPE_SVG[MIN[key]["shape"]]}</svg>')
    import variant_b
    variant_b.write_all(evs)
    import redirects   # forward pages for events that have ended (after every real page is written)
    shown = set(ministries_in(evs))
    n = redirects.write(DIST, evs, lambda ev: f"/m/{ministry_slug(ev['ministry'])}/" if ev["ministry"] in shown else None, SITE_URL)
    print("forward pages for ended events:", n)
    print("built", len(evs), "events ->", DIST, "(Option B at /)" if variant_b.B_ROOT else "(Option A at /, Option B at /b/)")

if __name__ == "__main__":
    main()
