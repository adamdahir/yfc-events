# YFC Events

The public events site for Yakima Foursquare Church, built from Planning Center Calendar.

Every 15 minutes a GitHub Action pulls the public events from Planning Center (`sync.py`),
builds the pages, share cards, Story images and calendar files (`build.py`), and publishes
them to events.yakimafoursquare.org with GitHub Pages.

## One-time setup

1. **Planning Center token.** In Planning Center, open the developer page
   (api.planningcenteronline.com/oauth/applications), create a Personal Access Token
   with access to Calendar, and keep the Application ID and Secret.
2. **Secrets.** In this repository: Settings → Secrets and variables → Actions → add
   `PCO_APP_ID` and `PCO_SECRET` with those two values.
3. **Pages.** Settings → Pages → Source: **GitHub Actions**. Custom domain:
   `events.yakimafoursquare.org`, then tick **Enforce HTTPS** once it is offered.
4. **DNS.** Where yakimafoursquare.org is managed, add a CNAME record:
   `events` → `<github-username>.github.io`
5. Run the **Publish events site** action once by hand (Actions tab → Run workflow).

## Faster refresh (outside scheduler)

GitHub runs the 15-minute schedule only every few hours, so a free scheduler (cron-job.org) starts the
build every 15 minutes instead. It sends:

    POST https://api.github.com/repos/adamdahir/yfc-events/actions/workflows/publish.yml/dispatches
    Authorization: Bearer <token>
    Accept: application/vnd.github+json
    X-GitHub-Api-Version: 2022-11-28
    Content-Type: application/json

    {"ref":"main"}

The token is a fine-grained GitHub token limited to this repository with one permission,
Actions: Read and write. It can start or stop builds and nothing else. When it expires, make a new one
the same way and paste it into the scheduler's Authorization header. The GitHub schedule stays on as a backup.

## What the team controls in Planning Center

See the "YFC Events — Planning Center cheat sheet". In short: Church Center availability
(Published or Featured), one Ministry tag, summary, description, times, registration URL.
To show an event as canceled or postponed instead of deleting it, make "Canceled" or "Postponed" the first
word of its name ("Canceled: Men's Breakfast"). The site drops the word from the title and labels the event.

## Files

- `sync.py` – Planning Center → `data/events.json`. `--fixture tests/pco` runs it offline.
- `build.py` – `data/events.json` → `dist/`. `PREVIEW=1` links pages as `…/index.html`.
- `data/site.json` – season label and ministry colors. Add a ministry here before using its tag.
- `data/events.sample.json` – the sample events used for design review.
- `static/` – stylesheet, self-hosted fonts, logos.
- Search engines: each build writes `sitemap.xml` (homepage and every event page) and `robots.txt`, and puts
  schema.org Event data on event pages (`event_jsonld` in `variant_b.py`). Sunday services are not marked as Events.

## Which design is live
The workflow builds with `B_ROOT=1`, so Option B ("Quiet") is the public site at the root.
Option A ("Gallery") is still in `build.py`; remove `B_ROOT` from the workflow to switch back.
Until the Planning Center secrets are added, the site builds from `data/events.json` in this repo.
