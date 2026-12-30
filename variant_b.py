"""Option B — "Quiet". The same data, share images and calendar files as Option A, with the interface cut down:

  * one list, each event once (a weekly event shows its next date and the word "Weekly")
  * no featured rail, no filters, no cover images on pages
  * one tap to add to a calendar (Apple devices get the Apple file, Android gets Google, others pick)
  * two buttons on an event: Add to calendar, Share. Post to Story is a quiet link under them.
  * one centered column on every screen size

Pages are written under dist/b/. Assets (share images, .ics files, fonts) are Option A's, one level up.
"""
import json, urllib.parse
import build as A
# B_ROOT=1 (launch): Option B pages replace Option A's at the site root; A's code stays as the backup.
B_ROOT = A.os.environ.get("B_ROOT") == "1"
UP = "" if B_ROOT else "../"
from build import E, MIN, SITE_NAME, PUBLIC_URL, DIST, DAYNAME, MONNAME, DOW, MON

def shape(ev_or_key, color, size, moving=False):
    key = ev_or_key if isinstance(ev_or_key, str) else ev_or_key["ministry"]
    return A.shape_svg(key, color, size, "is-moving" if moving else "")

def link_b(prefix, path=""):
    return prefix + (path + "/" if path else "") + ("index.html" if A.PREVIEW else "")

def next_info(ev, t0):
    occ = A.occurrences(ev, t0)
    if not occ:
        return None, []
    return occ[0]

def through(ev, d, long=False):
    """'Through Thu, Dec 31' for an event that started earlier and is still running on day d."""
    end = A.ongoing_end(ev, d)
    if not end: return ""
    return (f"Through {DAYNAME[end.weekday()]}, {MONNAME[end.month-1]} {end.day}" if long
            else f"Through {DAYNAME[end.weekday()][:3]}, {MONNAME[end.month-1][:3]} {end.day}")

def when_text(ev, d, ts):
    if through(ev, d):
        return through(ev, d)
    if ev.get("all_day"):
        return "All day"
    if ev.get("recurrence") or ev.get("pattern"):
        return A.time_range(ev) if len(ts) == 1 else A.times_line([t.time() for t in ts])
    return A.times_line([t.time() for t in ts])

def rel_day(d, t0):
    if d == t0: return "Today"
    if d == t0 + A.dt.timedelta(days=1): return "Tomorrow"
    return f"{DAYNAME[d.weekday()][:3]}, {MONNAME[d.month-1][:3]} {d.day}"

def place(ev):
    return ev["location"] or SITE_NAME

def meta(ev, d, ts):
    """Time, then the place only when it isn't the church itself."""
    parts = [when_text(ev, d, ts)]
    if place(ev) != SITE_NAME: parts.append(place(ev))
    return " · ".join(parts)

import hashlib
# The stylesheet's address changes whenever its contents do, so browsers never mix new pages with an old cached style.
CSS_V = hashlib.sha1(A.brand((A.ROOT / "static/site-b.css").read_text()).encode()).hexdigest()[:8]

def flat(text):
    """Planning Center line breaks as sentences, for previews and captions: 'times are 2pm & 4pm\nInvite' -> '... 4pm. Invite'."""
    lines = [l.strip(" -•") for l in text.splitlines() if l.strip(" -•")]
    return " ".join(l if l[-1] in ".!?:" else l + "." for l in lines)

def head_b(title, desc, assets, slug):
    return A.head(title, desc, assets, slug).replace(f'href="{assets}static/site.css"', f'href="{assets}static/site-b.css?v={CSS_V}"')

def menus_for(ev, assets):
    """Same calendar targets as Option A, one per service."""
    link = f"{A.SITE_URL or PUBLIC_URL}/{ev['slug']}/"
    loc = ev["location"] + (", " + ev["address"] if ev["address"] else "")
    q = urllib.parse.quote
    def one(insts, ics):
        a, b = A.parse(insts[0]["start"]), A.parse(insts[0]["end"])
        if ev.get("all_day"):
            gd = f"{a:%Y%m%d}/{b:%Y%m%d}"; os_, oe, ad = f"{a:%Y-%m-%d}", f"{b:%Y-%m-%d}", "true"
        else:
            gd = f"{a:%Y%m%dT%H%M%S}/{b:%Y%m%dT%H%M%S}"; os_, oe, ad = f"{a:%Y-%m-%dT%H:%M:%S}", f"{b:%Y-%m-%dT%H:%M:%S}", "false"
        g = (f"https://calendar.google.com/calendar/render?action=TEMPLATE&text={q(ev['name'])}&dates={gd}&ctz={q(A.TZ)}"
             f"&details={q(ev['description'] + ' ' + link)}&location={q(loc)}")
        if ev.get("recurrence"):
            g += "&recur=" + q(f"RRULE:FREQ={ev['recurrence']['freq']};BYDAY={ev['recurrence']['byday']}")
        o = (f"https://outlook.live.com/calendar/0/action/compose?subject={q(ev['name'])}&startdt={q(os_)}&enddt={q(oe)}"
             f"&allday={ad}&location={q(loc)}&body={q(ev['description'] + ' ' + link)}")
        return {"ics": f"{assets}ics/{ics}.ics", "google": g, "outlook": o}
    sv = A.services(ev)
    if len(sv) > 1:
        return [dict(label=f"Add the {A.fmt_time(A.parse(g[0]['start']))} service to…", **one(g, f"{ev['slug']}-{i}")) for i, g in enumerate(sv)], True
    return [dict(label="Add to…", **one(ev["instances"], ev["slug"]))], False

QUICK_JS = """
<script>
{
  /* Share always opens the share pop-up. On phones it adds "More" (the phone's own sheet),
     and Instagram Story posts straight from the phone instead of showing the QR code. */
  var touch=!document.documentElement.classList.contains('is-desktop');
  var sp=document.getElementById('sharepanel');
  var more=document.getElementById('sp-more');
  /* Invite: straight into Messages (phones and Macs) or email, with the message already written. */
  var t=document.getElementById('toast');
  function say(m){var d=document.querySelector('dialog[open]');(d||document.body).appendChild(t);t.textContent=m;t.classList.add('on');setTimeout(function(){t.classList.remove('on')},3200)}
  var uaI=navigator.userAgent, isApple=/iPhone|iPad|Macintosh/.test(uaI), isAndroid=/Android/.test(uaI);
  var txt=document.getElementById('sp-invite-text');
  if(txt){
    var body=encodeURIComponent(document.getElementById('sp-invite-msg').textContent);
    if(isApple){txt.href='sms:&body='+body}else if(isAndroid){txt.href='sms:?body='+body}
    else{txt.hidden=true;var em=document.getElementById('sp-invite-mail');em.classList.remove('q-line');em.classList.add('q-solid')}
    document.getElementById('sp-invite-copy').addEventListener('click',function(){
      var b=this,msg=document.getElementById('sp-invite-msg').textContent;
      try{navigator.clipboard.writeText(msg).then(function(){b.textContent='Copied';setTimeout(function(){b.textContent='Copy'},2200)},function(){say(msg)})}catch(e){say(msg)}
    });
  }
  if(more&&navigator.share){more.hidden=false;more.addEventListener('click',function(){
    var u=document.getElementById('sp-url').value;navigator.share({title:document.title,url:u}).catch(function(){});})}
  document.addEventListener('click',function(e){
    if(e.target.closest('#share')){e.stopPropagation();e.preventDefault();sp.showModal();return}
    if(touch&&e.target.closest('#sp-story')){e.stopPropagation();sp.close();document.getElementById('story').click()}
  },true);
  var ua=navigator.userAgent, apple=/iPhone|iPad|Macintosh/.test(ua), android=/Android/.test(ua);
  /* First time on a computer, people pick their calendar once; after that one tap uses it.
     Phones default to their own calendar, and "Other calendar" changes the remembered choice. */
  var pref=null;try{pref=localStorage.getItem('yfc-calendar')}catch(e){}
  var mobileApple=/iPhone|iPad/.test(ua)||(/Macintosh/.test(ua)&&navigator.maxTouchPoints>1);
  [['o-apple','apple'],['o-google','google'],['o-outlook','outlook'],['o-ics','ics']].forEach(function(p){
    var el=document.getElementById(p[0]);if(el)el.addEventListener('click',function(){try{localStorage.setItem('yfc-calendar',p[1])}catch(e){}});
  });
  function go(m,how){
    if(how==='google'||how==='outlook'){window.open(m[how],'_blank')}else{location.href=m.ics}
  }
  document.querySelectorAll('[data-quick]').forEach(function(b){b.addEventListener('click',function(){
    var m=window.MENUS_B[+b.dataset.quick];
    if(pref){go(m,pref==='apple'?'ics':pref)}
    else if(mobileApple){go(m,'ics')}
    else if(android){go(m,'google')}
    else{
      var h=document.querySelector('.q-hid[data-cal="'+b.dataset.quick+'"]')||document.querySelector('[data-cal="'+b.dataset.quick+'"]'),r=b.getBoundingClientRect();
      h.hidden=false;h.style.cssText='position:fixed;visibility:hidden;left:'+r.left+'px;top:'+r.top+'px;width:'+r.width+'px;height:'+r.height+'px';
      h.click();h.hidden=true;
    }
  })});
}
</script>"""

MORE_ICON = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12M7 8l5-5 5 5"/><path d="M5 13v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6"/></svg>'
INVITE_ICON = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0"/><path d="M19 8v6M16 11h6"/></svg>'
def MORE(ui, invite_text=""):
    """Share pop-up additions: 'Invite someone' (a personal message, ready to send) first, then 'More'
    (the phone's own share sheet)."""
    q = urllib.parse.quote
    inv = (f'<div class="sp-invite"><p class="sp-invite-h">Invite someone</p><p class="sp-invite-msg" id="sp-invite-msg">{E(invite_text)}</p>'
           f'<div class="sp-inv-btns">'
           f'<a class="q-btn q-solid" id="sp-invite-text" href="sms:?&amp;body={q(invite_text)}"><span class="sp-inv-ico">{INVITE_ICON}</span>Text it</a>'
           f'<a class="q-btn q-line" id="sp-invite-mail" href="mailto:?subject={q("Come with me?")}&amp;body={q(invite_text)}">Email</a>'
           f'<button class="q-btn q-line" type="button" id="sp-invite-copy">Copy</button>'
           f'</div></div>') if invite_text else ""
    ui = ui.replace('<div class="sp-icons">', inv + f'<div class="sp-icons"><button class="sp-ico" type="button" id="sp-more" hidden><span class="sp-dot">{MORE_ICON}</span>Messages &amp; more</button>', 1)
    return ui

def flag(ev):
    if ev.get("canceled"): return f'<span class="q-flag q-flag-x">{"Postponed" if ev.get("postponed") else "Canceled"}</span>'
    if ev.get("changed_on"): return '<span class="q-flag">Updated</span>'
    return ""

def row(ev, d, ts, t0, pages):
    m = MIN[ev["ministry"]]
    rep = "Weekly" if ev.get("recurrence") else ("Monthly" if ev.get("pattern") else "")
    weekly = f' · <span class="q-weekly">{rep}</span>' if rep and not ev.get("canceled") else ""
    feat = ev.get("featured") and not ev.get("canceled")
    return f'''<a class="q-row{" is-canceled" if ev.get("canceled") else ""}{" is-postponed" if ev.get("postponed") else ""}{" is-featured" if feat else ""}" href="{link_b(pages, ev["slug"])}" style="--c:{A.card_color(ev)}">
  <span class="q-date"><span class="q-dow">{DOW[d.weekday()]}</span><span class="q-day">{d.day}</span><span class="q-mon">{MON[d.month-1]}</span></span>
  <span class="q-text"><span class="q-title">{shape(ev, A.card_color(ev), 14)}{E(ev["name"])}</span><span class="q-meta">{'<span class="q-feat-pill">Featured</span>' if feat else ""}{flag(ev)}{E(meta(ev, d, ts))}{weekly}</span></span>
</a>'''

def ministry_chips(events, pages):
    """Every ministry calendar, one tap away: its shape and its name."""
    keys = A.ministries_in(events)
    if not keys: return ""
    chips = "".join(
        f'<a class="q-chip" href="{link_b(pages, "m/" + A.ministry_slug(k))}">{shape(k, MIN[k]["deep"], 16)}'
        f'<span>{E(MIN[k]["label"])}</span></a>'
        for k in keys)
    return f'<nav class="q-mins" aria-label="Ministries"><p class="q-label q-label-mins">Find your people</p><div class="q-chips">{chips}</div></nav>'

def index_desc(events):
    """Search-result text for the homepage: where, and which ministries have dates coming up."""
    keys = A.ministries_in(events)
    labels = (["Sunday services"] if "sundays" in keys else []) + [MIN[k]["label"] for k in keys if k not in ("special", "general", "home", "sundays")]
    mins = (", ".join(labels[:-1]) + " and " + labels[-1]) if len(labels) > 1 else "".join(labels)
    return ("Upcoming events at Yakima Foursquare Church, 700 N 40th Ave in Yakima, WA"
            + (f": {mins}." if mins else ".") + " Add any date to your calendar or share it.")

def render_index_b(events):
    pages, assets = "", UP
    t0 = A.today()
    items = []
    for ev in events:
        d, ts = next_info(ev, t0)
        if d: items.append((d, ts, ev))
    items.sort(key=lambda x: (x[0], x[1][0]))
    live = [x for x in items if not x[2].get("canceled")] or items
    feat = [x for x in live if x[2].get("featured") and (x[0] - t0).days <= 21]
    feat.sort(key=lambda x: bool(through(x[2], x[0])))   # an offering already running steps aside for a dated featured event (Christmas Eve before Gift to the World)
    first = feat[0] if feat else live[0]
    rest = items                                    # the featured event keeps its own date in the list too (Adam, Dec 13)
    d, ts, ev = first
    label = ("Featured · " if feat else "Up next · ") + rel_day(d, t0)
    return f'''<!doctype html><html lang="en"><head>
{head_b("What’s on · " + SITE_NAME, index_desc(events), assets, None)}
</head><body>
<div class="q-page">
<header class="q-bar"><a href="{link_b(pages)}"><img class="q-logo" src="{assets}static/img/logo-ink.png" alt="{SITE_NAME}" width="88" height="32"></a><a class="q-link" href="{assets}calendar.ics" id="subscribe">Subscribe</a></header>
<main class="q-home">
<section class="q-lead">
<p class="q-label">{E(label)}</p>
<a class="q-hero" href="{link_b(pages, ev["slug"])}">
  <span class="q-hero-title">{shape(ev, A.card_color(ev), 44, True)}<span>{A.theme_title(ev, A.theme_of(ev), f'style="color:{A.theme_of(ev)["accent"]}"') if A.theme_of(ev) else E(ev["name"])}</span></span>
  <span class="q-hero-meta">{flag(ev)}{E(meta(ev, d, ts))}</span>
  <img class="q-hero-card" src="{assets}og/{ev["slug"]}.png" alt="" width="1200" height="630" loading="lazy">
</a>
{ministry_chips(events, pages)}
</section>
<section class="q-upcoming">
<p class="q-label q-label-list">Coming up</p>
<div class="q-list">{"".join(row(e, dd, tt, t0, pages) for dd, tt, e in rest)}</div>
</section>{'<p class="q-vision"><span>Our vision</span>That all of Yakima would know Christ and make him known.</p>' if A.BRAND27 else ""}
</main>
<footer class="q-foot">{E(A.ADDRESS)}</footer>
</div>
<script>{{var s=document.getElementById('subscribe');if(location.protocol==='https:'&&!/claude/.test(location.host)){{s.href='webcal://'+location.host+'/calendar.ics'}}}}</script>
</body></html>'''

def themed_head(ev, d):
    """The event's own page design, carried over: its palette, its tiles, its type."""
    th = A.theme_of(ev)
    if th.get("style") in ("wall", "gradient"):
        wall = th["style"] == "wall"
        t = dict(th, _h=96 if wall else 50, _s=21, _w="15ch", _g=14, _b=24, _m=12, _r="22px", _hl="22px", _side="none", _side_l="22px", _blur=22,
                 _sql="36%", _sqt="20%", _sqw="32%")
        return f'<div class="xt-vision xt-vision-{th["style"]}">{A.vision_block(ev, t, 1, "head")}</div>'
    nums, ampm = A.theme_times(ev)
    times = f' <span class="xt-and">and</span> '.join(E(n) for n in nums) + (f' <span class="xt-ampm">{ampm}</span>' if ampm else "")
    name = A.theme_title(ev, th, 'class="xt-acc"')
    t = th.get("tiles", [])
    top, bottom = (A.tiles_html(t[:8]), A.tiles_html(t[8:16])) if t else ("", "")
    vars_ = f'--p:{th["panel"]};--i:{th["ink"]};--a:{th["accent"]};--l:{th["label"]};--s:{th["sq"]};--bg:{th["bg"]}'
    return (f'<div class="xt xt-head{"" if t else " xt-plain"}" style="{vars_}">'
            + (f'<div class="xt-row">{top}</div>' if t else "")
            + f'<div class="xt-panel"><p class="xt-lab"><span class="xt-sq"></span>{E(DAYNAME[d.weekday()])}, {E(MONNAME[d.month-1])} {d.day}</p>'
              f'<h1 class="xt-title">{name}</h1><p class="xt-times">{times}</p></div>'
            + (f'<div class="xt-row">{bottom}</div>' if t else "")
            + '</div>')

def render_event_b(ev, all_events):
    pages, assets = "../", "../" + UP
    t0 = A.today()
    d, ts = next_info(ev, t0)
    d = d or A.first_start(ev).date()
    menus, per_service = menus_for(ev, assets)
    if ev.get("recurrence"):
        when1 = f"Every {DAYNAME[d.weekday()]} · {when_text(ev, d, ts)}"
        when2 = f"Next: {rel_day(d, t0)}"
    elif ev.get("pattern"):
        when1 = f"{ev['pattern']} · {when_text(ev, d, ts)}"
        when2 = f"Next: {rel_day(d, t0)}"
    elif through(ev, d):
        st = A.first_start(ev).date()
        when1 = through(ev, d, long=True); when2 = f"Started {DAYNAME[st.weekday()][:3]}, {MONNAME[st.month-1][:3]} {st.day}"
    elif ev.get("all_day"):
        when1 = f"{DAYNAME[d.weekday()]}, {MONNAME[d.month-1]} {d.day}"; when2 = "All day"
    else:
        tod = [A.parse(i["start"]) for i in ev["instances"] if A.parse(i["start"]).date() == d]
        when1 = f"{DAYNAME[d.weekday()]}, {MONNAME[d.month-1]} {d.day}"
        when2 = A.times_line([t.time() for t in tod]) + (" · Two services" if len(tod) == 2 else "")
    if ev["address"]:
        maps = ev["address"] if ev["address"].startswith(("http://", "https://")) else "https://maps.apple.com/?q=" + ev["address"].replace(" ", "+").replace(",", "")  # online events link to their page
        where = f'<a class="q-where" href="{maps}">{E(ev["location"])} <span aria-hidden="true">↗</span></a>'
    else:
        where = f'<span class="q-where">{E(place(ev))}</span>'
    if per_service:
        cal = "".join(f'<button class="q-btn q-solid" type="button" data-quick="{i}">{A.fmt_time(A.parse(g[0]["start"]))}</button>' for i, g in enumerate(A.services(ev)))
        cal_label = '<p class="q-pick">Add to calendar</p>'
    else:
        cal = '<button class="q-btn q-solid" type="button" data-quick="0">Add to calendar</button>'; cal_label = ""
    reg = f'<a class="q-btn q-red" href="{E(ev["registration_url"])}">Register</a>' if ev.get("registration_url") else ""
    hidden_cal = "".join(f'<button class="q-hid" type="button" data-cal="{i}" hidden tabindex="-1" aria-hidden="true"></button>' for i in range(len(menus)))
    color = A.card_color(ev)
    if ev.get("canceled") and ev.get("back_on"):
        bd = A.dt.date.fromisoformat(ev["back_on"])
        banner = f'<p class="q-banner q-banner-x"><strong>Canceled this week.</strong> {E(ev["name"])} is back {DAYNAME[bd.weekday()]}, {MONNAME[bd.month-1][:3]} {bd.day} at the usual time.</p>'
    elif ev.get("canceled"):
        banner = f'<p class="q-banner q-banner-x"><strong>This event is {"postponed" if ev.get("postponed") else "canceled"}.</strong> If you added it to your calendar, it will update there too.</p>'
    elif ev.get("changed_on"):
        cd = A.dt.date.fromisoformat(ev["changed_on"])
        banner = f'<p class="q-banner"><strong>Updated {MONNAME[cd.month-1][:3]} {cd.day}.</strong> The time or place changed. Calendars that subscribed update on their own.</p>'
    else:
        banner = ""
    mslug = A.ministry_slug(ev["ministry"]) if ev["ministry"] not in ("special", "general") else None
    more = f'<a class="q-more" href="{link_b(pages, "m/" + mslug)}">More from {E(MIN[ev["ministry"]]["label"])} →</a>' if mslug else ""
    page = ev.get("page_url")
    if page:
        host = urllib.parse.urlparse(page).netloc.replace("www.", "")
        more = (f'<a class="q-pagelink" href="{E(page)}" style="--c:{color}"><span class="q-pagelink-t">The full {E(ev["name"])} page</span>'
                f'<span class="q-pagelink-u">{E(host + urllib.parse.urlparse(page).path)} ↗</span></a>') + more
    link = f"{A.SITE_URL or PUBLIC_URL}/{ev['slug']}/"
    url = f"{A.SITE_URL}/{ev['slug']}/" if A.SITE_URL else ""
    if ev.get("recurrence"):
        inv_when = f"{DAYNAME[d.weekday()]}s, {when_text(ev, d, ts)}"
    elif through(ev, d):
        inv_when = "Any day " + through(ev, d, long=True)[0].lower() + through(ev, d, long=True)[1:]
    elif ev.get("all_day"):
        inv_when = f"{DAYNAME[d.weekday()]}, {MONNAME[d.month-1]} {d.day}"
    else:
        inv_when = f"{DAYNAME[d.weekday()]}, {MONNAME[d.month-1]} {d.day} at {when_text(ev, d, ts)}"
    inv_where = f" at {place(ev)}" if place(ev) not in (SITE_NAME, "At home") else (" at Yakima Foursquare" if place(ev) == SITE_NAME else "")
    invite = f"Want to come with me to {ev['name']}? {inv_when}{inv_where}. Here are the details: {link}"
    ui = MORE(A.share_ui(assets, link, url, menus, "Share this event", "og/" + ev["slug"] + ".png", "story/" + ev["slug"] + ".png",
                    ev["slug"], ev["name"], when1 + " · " + when2, ev["name"] + " · " + when1 + " · " + when2), invite)
    return f'''<!doctype html><html lang="en"><head>
{head_b(ev["name"] + " · " + SITE_NAME, when1 + " · " + when2 + ". " + flat(ev["description"]), assets, ev["slug"])}
{('<style>' + A.TILE_CSS + A.TILE_MOTION + '</style>') if A.theme_of(ev) else ""}
</head><body>
<script>if(matchMedia('(hover: hover) and (pointer: fine)').matches&&innerWidth>=700)document.documentElement.classList.add('is-desktop')</script>
<div class="q-page{" is-featured" if ev.get("featured") and not ev.get("canceled") else ""}">
<header class="q-bar"><a class="q-link" href="{link_b(pages)}">← Events</a><a href="{link_b(pages)}"><img class="q-logo" src="{assets}static/img/logo-ink.png" alt="{SITE_NAME}" width="88" height="32"></a></header>
<aside class="q-side"><img src="{assets}og/{ev["slug"]}.png" alt="" width="1200" height="630"></aside>
<main class="q-ev">
  {banner}
  {themed_head(ev, d) if A.theme_of(ev) and not ev.get("canceled") else ""}
  <div class="q-head{" q-hide" if A.theme_of(ev) and not ev.get("canceled") else ""}" style="--c:{color}">
  {'<p class="q-feat-tag">Featured</p>' if ev.get("featured") and not ev.get("canceled") else ""}
  <p class="q-bigdate" style="color:{color}">{shape(ev, color, 36, True)}<span>{MON[d.month-1].title()} {d.day}</span></p>
  <h1 class="q-title">{E(ev["name"])}</h1>
  <p class="q-when">{E(when1)}<br><span>{E(when2)}</span></p>
  </div>
  {where}
  <p class="q-desc">{E(ev["description"])}</p>
  {more}
</main>
<aside class="q-actions{" is-canceled" if ev.get("canceled") else ""}" aria-label="Add to calendar and share">
  {reg}{cal_label}
  <div class="q-row2 {"n3" if per_service else ""}">{cal}<button class="q-btn q-line" type="button" id="share">Share</button></div>
  <p class="q-subtle"><button type="button" data-cal="0" id="othercal">Other calendar</button></p>
  <button type="button" id="story" hidden></button>
  {hidden_cal}
</aside>
</div>
<p id="url-line" class="url-line" hidden></p>
<script>window.MENUS_B={json.dumps(menus)};</script>
{ui}
{QUICK_JS}
</body></html>'''

def render_ministry_b(key, events):
    pages, assets = "../../", "../../" + UP
    t0 = A.today(); m = MIN[key]; label = m["label"]; slug = A.ministry_slug(key)
    evs = [e for e in events if e["ministry"] == key]
    items = []
    for ev in evs:
        d, ts = next_info(ev, t0)
        if d: items.append((d, ts, ev))
    items.sort(key=lambda x: (x[0], x[1][0]))
    feed_https = f"{A.SITE_URL or PUBLIC_URL}/m/{slug}.ics"; feed_webcal = "webcal://" + feed_https.split("://", 1)[1]
    q = urllib.parse.quote
    menus = [{"label": f"Subscribe to {label} in…", "ics": feed_webcal,
              "google": "https://calendar.google.com/calendar/r?cid=" + q(feed_webcal),
              "outlook": f"https://outlook.live.com/calendar/0/addfromweb?url={q(feed_https)}&name={q(label + ' · ' + SITE_NAME)}"}]
    link = f"{A.SITE_URL or PUBLIC_URL}/m/{slug}/"; url = f"{A.SITE_URL}/m/{slug}/" if A.SITE_URL else ""
    share_text = f"{label} at {SITE_NAME}: every upcoming date in one place."
    ui = MORE(A.share_ui(assets, link, url, menus, f"Share the {label} calendar", f"og/m-{slug}.png", f"story/m-{slug}.png",
                    f"{slug}-calendar", f"{label} calendar", f"Everything {label} at {SITE_NAME}", share_text,
                    ["Stays up to date", "Stays up to date", "Stays up to date", "One-time copy"]),
              f"Want to come to {label} with me? Everything coming up is here, and you can add it to your calendar: {link}")
    ui = ui.replace('id="o-ics" href="#" download', f'id="o-ics" href="{assets}m/{slug}.ics" download').replace("document.getElementById('o-ics').href=m.ics;", "")
    return f'''<!doctype html><html lang="en"><head>
{head_b(label + " calendar · " + SITE_NAME, share_text, assets, "m/" + slug)}
</head><body>
<script>if(matchMedia('(hover: hover) and (pointer: fine)').matches&&innerWidth>=700)document.documentElement.classList.add('is-desktop')</script>
<div class="q-page">
<header class="q-bar"><a class="q-link" href="{link_b(pages)}">← Events</a><a href="{link_b(pages)}"><img class="q-logo" src="{assets}static/img/logo-ink.png" alt="{SITE_NAME}" width="88" height="32"></a></header>
<aside class="q-side"><img src="{assets}og/m-{slug}.png" alt="" width="1200" height="630"></aside>
<main class="q-ev">
  <p class="q-bigdate" style="color:{A.text_safe(m["deep"])}">{shape(key, m["deep"], 36, True)}<span>Calendar</span></p>
  <h1 class="q-title">{E(label)}</h1>
  <p class="q-when"><span>Subscribe once. New dates show up on your calendar by themselves.</span></p>
  {f'<p class="q-meaning">{shape(key, m["deep"], 16)}{E(m["meaning"])}</p>' if m.get("meaning") else ""}
  {f'<a class="q-pagelink" href="{E(m["page"])}" style="--c:{m["deep"]}"><span class="q-pagelink-t">About {E(label)}</span><span class="q-pagelink-u">{E(urllib.parse.urlparse(m["page"]).netloc.replace("www.", "") + urllib.parse.urlparse(m["page"]).path)} ↗</span></a>' if m.get("page") else ""}
  <div class="q-list">{"".join(row(e, dd, tt, t0, pages) for dd, tt, e in items) or '<p class="q-empty">Nothing on the calendar right now. Subscribe, and the next dates will show up on your calendar on their own.</p>'}</div>
</main>
<aside class="q-actions" aria-label="Subscribe and share">
  <div class="q-row2"><button class="q-btn q-solid" type="button" data-quick="0">Subscribe</button><button class="q-btn q-line" type="button" id="share">Share</button></div>
  <p class="q-subtle"><button type="button" data-cal="0">Other calendar</button></p>
  <button type="button" id="story" hidden></button>
  <button class="q-hid" type="button" data-cal="0" hidden tabindex="-1" aria-hidden="true"></button>
</aside>
</div>
<p id="url-line" class="url-line" hidden></p>
<script>window.MENUS_B={json.dumps(menus)};</script>
{ui}
{QUICK_JS}
</body></html>'''

# ---------- search engines: schema.org Event data, sitemap.xml, robots.txt ----------
LD_MAX = 6   # upcoming dates listed for an event that repeats

def _postal(addr):
    """'700 N 40th Ave, Yakima, WA 98908' -> PostalAddress; anything else stays a plain string."""
    m = A.re.match(r"^\s*(.+?),\s*([^,]+?),\s*([A-Z]{2})\s*(\d{5}(?:-\d{4})?)?\s*$", addr or "")
    if not m: return addr or None
    a = {"@type": "PostalAddress", "streetAddress": m.group(1), "addressLocality": m.group(2),
         "addressRegion": m.group(3), "postalCode": m.group(4), "addressCountry": "US"}
    return {k: v for k, v in a.items() if v}

def _ld_time(s, all_day, end=False):
    if all_day:   # Planning Center's all-day end is the next morning; schema.org wants the last day
        d = A.dt.date.fromisoformat(s[:10])
        return (d - A.dt.timedelta(days=1)).isoformat() if end else d.isoformat()
    from zoneinfo import ZoneInfo
    return A.dt.datetime.fromisoformat(s).replace(tzinfo=ZoneInfo(A.TZ)).isoformat()

# The church itself, as search engines and AI answers should know it. Facts only from yakimafoursquare.org.
CHURCH_ID = "https://www.yakimafoursquare.org/#church"
CHURCH = {
    "@type": ["Church", "Organization"], "@id": CHURCH_ID, "name": SITE_NAME,
    "url": "https://www.yakimafoursquare.org/", "telephone": "+1-509-575-1490",
    "address": {"@type": "PostalAddress", "streetAddress": "700 N 40th Ave", "addressLocality": "Yakima",
                "addressRegion": "WA", "postalCode": "98908", "addressCountry": "US"},
    "sameAs": ["https://www.facebook.com/yakimafoursquarechurch", "https://www.instagram.com/yakimafoursquarechurch/",
               "https://www.youtube.com/c/YakimaFoursquareChurch"],
}

def site_jsonld(events):
    """Homepage data: the church, this events site, and the events on it in date order."""
    base = A.SITE_URL or PUBLIC_URL
    graph = [CHURCH,
             {"@type": "WebSite", "@id": f"{base}/#website", "url": f"{base}/", "name": f"Events · {SITE_NAME}",
              "publisher": {"@id": CHURCH_ID}, "inLanguage": "en-US"},
             {"@type": "ItemList", "name": f"Upcoming events at {SITE_NAME}",
              "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{base}/{ev['slug']}/", "name": ev["name"]}
                                  for i, ev in enumerate(events)]}]
    body = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False).replace("</", "<\\/")
    return f'<script type="application/ld+json">{body}</script>\n'

ONLINE_WORDS = ("online", "zoom", "livestream", "live stream", "youtube", "facebook live", "virtual", "google meet")

def _ld_location(ev, url):
    """Where the event happens, the same way the page shows it. Planning Center gives a name and, after ' - ',
    an address; an online event's 'address' is its link. With no location the page shows the church, so
    the data says the church too. A name with no address (a room such as the MPR) is a room at the church."""
    addr, name = (ev.get("address") or "").strip(), (ev.get("location") or "").strip()
    if addr.startswith(("http://", "https://")) or (not addr and any(w in name.lower() for w in ONLINE_WORDS)):
        return {"location": {"@type": "VirtualLocation", "url": addr if addr.startswith("http") else url},
                "eventAttendanceMode": "https://schema.org/OnlineEventAttendanceMode"}
    if addr:
        loc = {"@type": "Place", "name": name or addr, "address": _postal(addr)}
    else:
        loc = {"@type": "Place", "name": f"{name}, {SITE_NAME}" if name and name != SITE_NAME else SITE_NAME,
               "address": CHURCH["address"]}
    return {"location": loc, "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode"}

def event_jsonld(ev):
    """schema.org Event data for an event page, from the Planning Center fields only; empty fields are left out.
    Regular weekly services (the Sundays ministry) are not marked as Events. Returns "" when there is nothing to mark."""
    if ev.get("ministry") == "sundays": return ""
    url = f"{A.SITE_URL or PUBLIC_URL}/{ev['slug']}/"
    base = {"name": ev.get("name"), "description": flat(ev.get("description") or ev.get("summary") or "") or None,
            "image": ev.get("image_url") or None, "url": url,
            "organizer": {"@type": "Organization", "@id": CHURCH_ID, "name": SITE_NAME, "url": CHURCH["url"]},
            "performer": {"@type": "Organization", "@id": CHURCH_ID, "name": SITE_NAME, "url": CHURCH["url"]}}
    # Offers: an event with a registration link may cost money, and Planning Center doesn't give us the price here,
    # so it gets the link with no price. Anything else is a free church event.
    if ev.get("registration_url"):
        base["offers"] = {"@type": "Offer", "url": ev["registration_url"], "availability": "https://schema.org/InStock"}
    else:
        base["offers"] = {"@type": "Offer", "price": 0, "priceCurrency": "USD", "url": url,
                          "availability": "https://schema.org/InStock"}
    if ev.get("created"):   # when the event was first listed: the date its free spot (or registration) opened
        base["offers"]["validFrom"] = ev["created"]
    base["eventStatus"] = ("https://schema.org/EventPostponed" if ev.get("postponed")
                           else "https://schema.org/EventCancelled" if ev.get("canceled")
                           else "https://schema.org/EventScheduled")
    base.update(_ld_location(ev, url))
    insts = sorted(ev.get("instances") or [], key=lambda i: i["start"])
    if not ev.get("canceled"):   # a canceled date keeps its own date; otherwise list what's still ahead
        today = A.today().isoformat()
        ahead = [i for i in insts if (i.get("end") or i["start"])[:10] >= today]
        insts = ahead or insts[-1:]
    insts = insts[:LD_MAX]
    if not insts: return ""
    out = []
    for i in insts:
        e = {"@context": "https://schema.org", "@type": "Event", **{k: v for k, v in base.items() if v}}
        e["startDate"] = _ld_time(i["start"], ev.get("all_day"))
        if i.get("end"): e["endDate"] = _ld_time(i["end"], ev.get("all_day"), end=True)
        out.append(e)
    body = json.dumps(out[0] if len(out) == 1 else out, ensure_ascii=False).replace("</", "<\\/")
    return f'<script type="application/ld+json">{body}</script>\n'

def sitemap_xml(events):
    base = A.SITE_URL or PUBLIC_URL
    # Trailing slashes: /slug/ loads directly, /slug redirects to it.
    # A canceled single date of a weekly event (young-adults-dec-29) is a page for a few days, then forwards to the
    # weekly event, so listing it would hand Google an address that soon redirects. Its weekly page is listed instead.
    import redirects
    keep = lambda ev: not (ev.get("canceled") and redirects.DATED.match(ev["slug"]))
    locs = ([base + "/"] + [f"{base}/{ev['slug']}/" for ev in events if keep(ev)]
            + [f"{base}/m/{A.ministry_slug(k)}/" for k in A.ministries_in(events)])
    rows = "".join(f"  <url><loc>{E(u)}</loc></url>\n" for u in dict.fromkeys(locs))
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{rows}</urlset>\n'

def robots_txt():
    return f"User-agent: *\nAllow: /\n\nSitemap: {A.SITE_URL or PUBLIC_URL}/sitemap.xml\n"

def write_all(events):
    root = DIST if B_ROOT else DIST / "b"; root.mkdir(exist_ok=True)
    kit = DIST / KIT_PATH; kit.mkdir(exist_ok=True)
    (kit / "index.html").write_text(render_kit(events))
    index = render_index_b(events)
    if B_ROOT: index = index.replace("</head>", site_jsonld(events) + "</head>", 1)
    (root / "index.html").write_text(index)
    for ev in events:
        (root / ev["slug"]).mkdir(exist_ok=True)
        page = render_event_b(ev, events)
        if B_ROOT: page = page.replace("</head>", event_jsonld(ev) + "</head>", 1)
        (root / ev["slug"] / "index.html").write_text(page)
    if B_ROOT:   # only the public site at the root goes to search engines
        (DIST / "sitemap.xml").write_text(sitemap_xml(events))
        (DIST / "robots.txt").write_text(robots_txt())
    for key in A.ministries_in(events):
        p = root / "m" / A.ministry_slug(key); p.mkdir(parents=True, exist_ok=True)
        (p / "index.html").write_text(render_ministry_b(key, events))


# ---------- weekly share kit (for staff and volunteers) ----------
KIT_PATH = A.os.environ.get("KIT_PATH", "share-kit")

def caption(ev, d, ts, link):
    first = flat(ev["description"]).split(". ")[0].rstrip(".") + "."
    where = "" if place(ev) == SITE_NAME else f" · {place(ev)}"
    when = (f"Every {DAYNAME[d.weekday()]} · {when_text(ev, d, ts)}" if ev.get("recurrence")
            else through(ev, d, long=True) if through(ev, d)
            else f"{DAYNAME[d.weekday()]}, {MONNAME[d.month-1]} {d.day} · {when_text(ev, d, ts)}")
    return f"{ev['name']}\n{when}{where}\n\n{first}\n\nDetails and add it to your calendar: {link}"

def kit_card(ev, d, ts, assets, extra=""):
    link = f"{A.SITE_URL or PUBLIC_URL}/{ev['slug']}/"
    inv_when = (f"{DAYNAME[d.weekday()]}s, {when_text(ev, d, ts)}" if ev.get("recurrence")
                else "Any day " + through(ev, d, long=True)[0].lower() + through(ev, d, long=True)[1:] if through(ev, d)
                else f"{DAYNAME[d.weekday()]}, {MONNAME[d.month-1]} {d.day} at {when_text(ev, d, ts)}")
    invite = f"Want to come with me to {ev['name']}? {inv_when}. Here are the details: {link}"
    story_note = "Dates list" if ev.get("recurrence") else "Story"
    return f'''<article class="k-card{" is-canceled" if ev.get("canceled") else ""}">
  <img class="k-og" src="{assets}og/{ev["slug"]}.png" alt="" width="1200" height="630" loading="lazy">
  <div class="k-body">
    <p class="k-when">{flag(ev)}{E(rel_day(d, A.today()))} · {E(when_text(ev, d, ts))}</p>
    <h3 class="k-title">{shape(ev, A.card_color(ev), 16)}{E(ev["name"])}</h3>
    {extra}
    <div class="k-btns">
      <a class="k-btn" href="{assets}story/{ev["slug"]}.png" download="{ev["slug"]}-story.png">{story_note} image</a>
      <a class="k-btn" href="{assets}og/{ev["slug"]}.png" download="{ev["slug"]}-card.png">Post image</a>
      <a class="k-btn" href="{assets}qr/{ev["slug"]}.png" download="{ev["slug"]}-qr.png">QR code</a>
    </div>
    <div class="k-btns">
      <button class="k-btn k-copy" type="button" data-copy="{E(link)}">Copy link</button>
      <button class="k-btn k-copy" type="button" data-copy="{E(caption(ev, d, ts, link))}">Copy caption</button>
      <button class="k-btn k-copy" type="button" data-copy="{E(invite)}">Copy invite</button>
    </div>
  </div>
</article>'''

def render_kit(events):
    pages, assets = "../", "../"
    t0 = A.today()
    week_end = t0 + A.dt.timedelta(days=7)
    this_week, soon = [], []
    for ev in events:
        for dd, tt in A.occurrences(ev, t0):
            if dd < week_end:
                this_week.append((dd, tt, ev))
        nd = next_info(ev, t0)
        if ev.get("featured") and nd[0] and week_end <= nd[0] <= t0 + A.dt.timedelta(days=35):
            soon.append((nd[0], nd[1], ev))
    seen, wk = set(), []
    for x in sorted(this_week, key=lambda x: (x[0], x[1][0])):
        if x[2]["slug"] not in seen: wk.append(x); seen.add(x[2]["slug"])
    soon.sort(key=lambda x: x[0])
    mins = "".join(f'''<article class="k-card">
  <img class="k-og" src="{assets}og/m-{A.ministry_slug(k)}.png" alt="" width="1200" height="630" loading="lazy">
  <div class="k-body">
    <h3 class="k-title">{shape(k, MIN[k]["deep"], 16)}{E(MIN[k]["label"])} calendar</h3>
    <div class="k-btns">
      <a class="k-btn" href="{assets}story/m-{A.ministry_slug(k)}.png" download>Story image</a>
      <a class="k-btn" href="{assets}og/m-{A.ministry_slug(k)}.png" download>Post image</a>
      <a class="k-btn" href="{assets}qr/m-{A.ministry_slug(k)}.png" download>QR code</a>
      <button class="k-btn k-copy" type="button" data-copy="{E((A.SITE_URL or PUBLIC_URL) + "/m/" + A.ministry_slug(k) + "/")}">Copy link</button>
    </div>
  </div>
</article>''' for k in A.ministries_in(events) if any(e["ministry"] == k for e in events))
    monday = t0 - A.dt.timedelta(days=t0.weekday())
    return f'''<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex, nofollow">
<title>Share kit · {SITE_NAME}</title>
<meta name="claude:search" content="A weekly share kit for a church communications team: every upcoming event with its post image, Story image, QR code, link, caption and invite text ready to download or copy.">
<link rel="stylesheet" href="{assets}static/site-b.css?v={CSS_V}">
</head><body>
<div class="q-page k-page">
<header class="q-bar"><img class="q-logo" src="{assets}static/img/logo-ink.png" alt="{SITE_NAME}" width="88" height="32"><a class="q-link" href="{pages}{("" if B_ROOT else "b/") + ("index.html" if A.PREVIEW else "")}">Public site →</a></header>
<h1 class="q-title k-h1">Share kit</h1>
<p class="q-when"><span>Week of {MONNAME[monday.month-1]} {monday.day}. Everything here updates by itself every 15 minutes. Post it, text it, print it.</span></p>
<h2 class="k-h2">This week</h2>
<div class="k-grid">{"".join(kit_card(e, dd, tt, assets) for dd, tt, e in wk) or '<p class="q-when"><span>Nothing on the calendar this week.</span></p>'}</div>
{f'<h2 class="k-h2">Featured, coming up</h2><div class="k-grid">{"".join(kit_card(e, dd, tt, assets) for dd, tt, e in soon)}</div>' if soon else ""}
<h2 class="k-h2">Ministry calendars</h2>
<div class="k-grid">{mins}</div>
<footer class="q-foot">Not linked from the public site. Share this address with your team only.</footer>
</div>
<div class="toast" id="toast" role="status" aria-live="polite"></div>
<script>
{{
  var t=document.getElementById('toast');
  document.querySelectorAll('.k-copy').forEach(function(b){{b.addEventListener('click',function(){{
    var v=b.dataset.copy,l=b.textContent;
    try{{navigator.clipboard.writeText(v).then(function(){{b.textContent='Copied';setTimeout(function(){{b.textContent=l}},1600)}})}}catch(e){{}}
  }})}});
}}
</script>
</body></html>'''
