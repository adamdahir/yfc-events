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

## What the team controls in Planning Center

See the "YFC Events — Planning Center cheat sheet". In short: Church Center availability
(Published or Featured), one Ministry tag, summary, description, times, registration URL.

## Files

- `sync.py` – Planning Center → `data/events.json`. `--fixture tests/pco` runs it offline.
- `build.py` – `data/events.json` → `dist/`. `PREVIEW=1` links pages as `…/index.html`.
- `data/site.json` – season label and ministry colors. Add a ministry here before using its tag.
- `data/events.sample.json` – the sample events used for design review.
- `static/` – stylesheet, self-hosted fonts, logos.

## Which design is live
The workflow builds with `B_ROOT=1`, so Option B ("Quiet") is the public site at the root.
Option A ("Gallery") is still in `build.py`; remove `B_ROOT` from the workflow to switch back.
Until the Planning Center secrets are added, the site builds from `data/events.json` in this repo.
