# Nuvont Capital website

Public corporate website of Nuvont Capital Management Private Limited.
Static HTML, CSS and a little JavaScript, published on GitHub Pages.
No server, database, forms, cookies set by the company, analytics or
third-party fonts. Fonts: Instrument Serif and IBM Plex Sans.

## Where things are

| Path | What it holds |
|---|---|
| `site.config.json` | Company details, team, principles, sectors, publishing switches |
| `pages/` | The words on each page |
| `assets/` | Styles, scripts, fonts, brand files, team photos (see `ASSETS.md`) |
| `tools/scene/` | Source of the 3D background. `assets/js/scene.js` is built from it |
| `build.py` | Puts the pages together into `dist/` |
| `tests/` | Checks that must pass before anything is published |
| `.github/workflows/deploy.yml` | Builds, checks and publishes on every change to `main` |

## Run it on a computer

    python3 build.py
    python3 tests/check_static.py
    pip install -r requirements-test.txt && playwright install chromium
    python3 tests/check_visual.py

## The 3D background

The towers, the layered logo and the camera that moves as you scroll are drawn
in the browser with WebGL, using a bundled copy of three.js (MIT licence).
Nothing is loaded from another site. Visitors whose device cannot do WebGL, or
who ask for less motion, get a still picture or the plain green background, and
every page still reads the same. To change the scene:

    cd tools/scene && npm install && npm run bundle

Then commit the new `assets/js/scene.js`. The folder `node_modules` is not
committed.

## Rules for content

Information about the firm only. No offer or solicitation, no advice, no
performance or size figures, no fund terms. The checks block the common
slips, but they do not replace a compliance review of new wording.

## Regulatory details

`regulatory` in `site.config.json` is empty on purpose. Fill it only after the
official certificate has been issued and the wording has been approved in
writing. The footer then shows it on every page, and the matching sentence on
the Disclaimer page is removed.

## Going live on nuvontcapital.com

1. In `site.config.json` set `base_path` to `"/"` and `indexable` to `true`.
2. Verify the domain in the GitHub account settings, then add it under the
   repository's Pages settings.
3. Only then change the web records at the domain registrar. Leave the email
   (MX) and SPF (TXT) records as they are.

Until then the preview carries a "do not index" tag.

All rights reserved. Fonts are used under the SIL Open Font License; see
`assets/fonts/`.
