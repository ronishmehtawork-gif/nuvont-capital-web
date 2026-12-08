#!/usr/bin/env python3
"""Build the Nuvont Capital website into dist/.

Standard library only. Reads site.config.json, fills the page bodies in pages/
and wraps each one in the shared header and footer. The design follows the
Figma board "Nuvont Capital Management - Review" (Home, Our Offerings, Team,
Contact Us, Menu, loading and flash screens).

Drop-in assets: if a real headshot exists at assets/team/<slug>.jpg it is used
automatically. Otherwise a neutral placeholder is shown.
"""

import json
import os
import re
import shutil
import sys
import zipfile
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT / "site.config.json").read_text(encoding="utf-8"))

# Two ways to publish the same pages: GitHub Pages (the preview, under a
# sub-path) and GoDaddy hosting (the domain root, with an .htaccess file).
# `python3 build.py --godaddy` makes the GoDaddy folder and an upload zip.
GODADDY = "--godaddy" in sys.argv or os.environ.get("NUVONT_TARGET") == "godaddy"
DIST = ROOT / ("dist-godaddy" if GODADDY else "dist")
UPLOAD_ZIP = ROOT / "nuvont-capital-godaddy-upload.zip"

PUB = dict(CONFIG["publishing"])
if GODADDY:
    PUB["base_path"] = "/"
CO = CONFIG["company"]
REG = CONFIG["regulatory"]
PERF = CONFIG["performance"]

# The enquiry form on the Contact page opens the visitor's email app, so the
# only form target allowed is a mailto: link.
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
    "font-src 'self'; connect-src 'none'; object-src 'none'; base-uri 'none'; "
    "form-action mailto:; upgrade-insecure-requests"
)

# key, label, path
NAV = [
    ("home", "Home", ""),
    ("offerings", "Our Offerings", "our-offerings/"),
    ("team", "Team", "team/"),
    ("contact", "Contact Us", "contact/"),
]

# key, output path, <title>, description, nav item to highlight
PAGES = [
    ("home", "", "Nuvont Capital | Backing the leaders of tomorrow, today",
     "Nuvont Capital Management Private Limited is a Mumbai-based investment firm built on disciplined, research-led work.",
     "home"),
    ("our-offerings", "our-offerings/", "Our Offerings | Nuvont Capital",
     "Nuvont Capital's Category III Alternative Investment Fund: approach, structure and risk management. Registration with SEBI is in progress.",
     "offerings"),
    ("team", "team/", "Our Team | Nuvont Capital",
     "The people at Nuvont Capital.",
     "team"),
    ("contact", "contact/", "Contact Us | Nuvont Capital",
     "Email and registered office of Nuvont Capital Management Private Limited, Mumbai, and an enquiry form.",
     "contact"),
    ("disclaimer", "disclaimer/", "Disclaimer | Nuvont Capital",
     "Important information about the use of this website.", None),
    ("privacy", "privacy/", "Privacy Policy | Nuvont Capital",
     "How Nuvont Capital handles personal information connected with this website.", None),
    ("terms", "terms/", "Terms and Conditions | Nuvont Capital",
     "The terms that apply to the use of this website.", None),
]

# Pages that carry a thin rule under the header, as on the Figma board.
RULED = {"team", "contact"}

# Only these asset folders and files are published. Older files that may still
# sit in the repository (3D scene, earlier fonts) are not copied.
PUBLISH_DIRS = ("brand", "css", "fonts", "img", "js", "team")
PUBLISH_FONTS = ("source-serif-4-latin-opsz-normal.woff2", "jost-latin-wght-normal.woff2",
                 "LICENSE-SourceSerif4.txt", "LICENSE-Jost.txt")
PUBLISH_JS = ("boot.js", "site.js")

# The logo mark (arrow), traced from the supplied logo file. Used large on the
# About Us band.
MARK_POINTS = "263,2 83,116 0,208 102,174 262,3 219,103 236,163 271,117"

ICONS = {
    "coins": '<ellipse cx="24" cy="15" rx="9" ry="3.5"/><path d="M15 15v6c0 2 4 3.5 9 3.5s9-1.5 9-3.5v-6M15 21v6c0 2 4 3.5 9 3.5s9-1.5 9-3.5v-6M15 27v6c0 2 4 3.5 9 3.5s9-1.5 9-3.5v-6"/>',
    "hourglass": '<path d="M16 12h16M16 36h16M17 12c0 7 7 8.5 7 12s-7 5-7 12M31 12c0 7-7 8.5-7 12s7 5 7 12"/>',
    "chart": '<path d="M13 35h22M15 35V13M19 31v-6M24 31V20M29 31v-8M34 31V15"/><path d="M16 22l6-5 5 4 7-8"/>',
    "swap": '<circle cx="17" cy="17" r="5"/><circle cx="31" cy="31" r="5"/><path d="M24 17h8l-3-3M24 31h-8l3 3"/>',
    "gear": '<circle cx="24" cy="24" r="5"/><circle cx="24" cy="24" r="10"/><path d="M24 11v3M24 34v3M11 24h3M34 24h3M15 15l2 2M31 31l2 2M33 15l-2 2M17 31l-2 2"/>',
    "hand": '<circle cx="28" cy="16" r="5"/><path d="M12 29h6l7 3h6c2 0 2.500 3 0 3h-7M12 26v10M18 29l5-2.500c2-1 4 1.500 2 3"/>',
}


def asset_exists(*parts):
    return ROOT.joinpath("assets", *parts).is_file()


def first_asset(folder, stem, extensions):
    for ext in extensions:
        if asset_exists(folder, f"{stem}.{ext}"):
            return f"assets/{folder}/{stem}.{ext}"
    return None


def logo(prefix, kind="dark"):
    """The wordmark and arrow as supplied, in dark green, sage or cream."""
    size = {"dark": "logo-dark-1200.png", "light": "logo-light-1200.png", "sage": "logo-sage.png"}[kind]
    width, height = (2000, 209) if kind == "sage" else (1200, 125)
    return (f'<img class="logo-img" src="{prefix}assets/brand/{size}" alt="{escape(CO["brand"])}" '
            f'width="{width}" height="{height}">')


def team_cards(prefix):
    out = []
    for person in CONFIG["team"]:
        real = first_asset("team", person["slug"], ["jpg", "jpeg", "png", "webp"])
        if real:
            visual = (f'<img class="portrait" src="{prefix}{real}" '
                      f'alt="Portrait of {escape(person["name"])}" loading="lazy" width="842" height="898">')
        else:
            initials = "".join(word[0] for word in person["name"].split())
            visual = (f'<div class="portrait placeholder" aria-hidden="true">'
                      f'<span>{escape(initials)}</span></div>')
        out.append(
            f'<li class="person">{visual}'
            f'<h2 class="person-name">{escape(person["name"])}</h2>'
            + (f'<p class="person-role">{escape(person["role"])}</p>' if person.get("role") else "")
            + (f'<p class="person-bio">{escape(person["bio"])}</p>' if person.get("bio") else "")
            + '</li>'
        )
    return "\n".join(out)


def beacon_lenses():
    return "\n".join(
        f'<li class="lens"><h3>{escape(p["title"])}</h3><p>{escape(p["text"])}</p></li>'
        for p in CONFIG["beacon"]
    )


def principle_slides(prefix):
    total = len(CONFIG["principles"])
    out = []
    for number, p in enumerate(CONFIG["principles"], start=1):
        out.append(
            f'<li class="slide" role="group" aria-roledescription="slide" '
            f'aria-label="{number} of {total}">'
            f'<div class="slide-text"><p class="step">Step {number:02d}</p>'
            f'<h3>{escape(p["title"])}</h3></div>'
            f'<img class="slide-img" src="{prefix}assets/img/{p["image"]}.jpg" alt="" '
            f'width="705" height="452" loading="lazy"></li>'
        )
    return "\n".join(out)


def principle_dots():
    total = len(CONFIG["principles"])
    return "".join(
        f'<button type="button" class="dot" aria-label="Go to step {n}"></button>'
        for n in range(1, total + 1)
    )


def fund_cards():
    out = []
    for fact in CONFIG["fund_facts"]:
        out.append(
            '<li class="fact"><span class="fact-icon" aria-hidden="true">'
            '<svg viewBox="0 0 48 48" width="93" height="93" fill="none" stroke="currentColor" '
            'stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round">'
            '<circle cx="24" cy="24" r="23"/>'
            f'<g transform="translate(5.600 5.600) scale(0.766)">{ICONS[fact["icon"]]}</g></svg></span>'
            f'<p class="fact-title">{escape(fact["title"])}</p>'
            f'<p class="fact-value">{escape(fact["value"])}</p></li>'
        )
    return "\n".join(out)


def performance_card():
    """The Figma 'Performance' card. A performance claim: see site.config.json."""
    if not PERF["enabled"]:
        return ""
    arrow = ('<svg class="perf-arrow" viewBox="0 0 24 24" width="24" height="24" fill="none" '
             'stroke="currentColor" stroke-width="1.4" aria-hidden="true"><path d="M7 17L17 7M8 7h9v9"/></svg>')
    return (f'<aside class="perf" data-claim="performance" aria-label="{escape(PERF["label"])}">'
            f'<p class="perf-label">{escape(PERF["label"])}{arrow}</p>'
            f'<p class="perf-figure"><span>{escape(PERF["figure"])}</span><span>{escape(PERF["metric"])}</span></p>'
            f'<p class="perf-caption">{escape(PERF["caption"])}</p></aside>')


def about_mark():
    return (f'<svg class="about-mark" viewBox="0 0 272 208" preserveAspectRatio="none" aria-hidden="true" '
            f'focusable="false"><polygon points="{MARK_POINTS}"/></svg>')


def regulatory_block():
    """SLOT: regulatory details. Empty in site.config.json means nothing is shown."""
    lines = []
    if REG["registration_number"]:
        lines.append(f'{REG["registration_label"]}: {REG["registration_number"]}')
    lines.extend(REG["disclosure_lines"])
    if not lines:
        return "<!-- Regulatory details slot: filled from site.config.json -->"
    items = " ".join(escape(line) for line in lines)
    return f'<p class="footer-regulatory">{items}</p>'


def status_statement():
    """Shown on the Disclaimer page only while no registration number is set."""
    if REG["registration_number"]:
        return ""
    return ("<p>Nothing on this website should be read as a statement that the Company, "
            "or any fund or service, has been registered with or approved by the Securities "
            "and Exchange Board of India or any other authority.</p>")


def header(prefix, active, home_href, page_key):
    links = []
    for key, label, path in NAV:
        href = (prefix + path) or "./"
        current = ' aria-current="page"' if key == active else ""
        css = "nav-link nav-cta" if key == "contact" else "nav-link"
        links.append(f'<li><a class="{css}" href="{href}"{current}>{label}</a></li>')
    ruled = " ruled" if page_key in RULED else ""
    office = "<br>".join(escape(x) for x in CO["office_lines"])
    return f"""<a class="skip-link" href="#main">Skip to content</a>
<header class="site-header{ruled}">
  <div class="wrap header-row">
    <a class="logo" href="{home_href}" aria-label="{escape(CO['brand'])} home">{logo(prefix, 'dark')}</a>
    <button type="button" class="menu-button" aria-expanded="false" aria-controls="site-nav">Menu</button>
    <nav id="site-nav" class="site-nav" aria-label="Main">
      <button type="button" class="menu-close">Close</button>
      <ul>{''.join(links)}</ul>
      <div class="menu-extra">
        <p class="menu-heading">Email</p>
        <p><a href="mailto:{CO['email']}">{CO['email']}</a></p>
        <p class="menu-heading">Visit us</p>
        <p><a class="underlined" href="{escape(CO['maps_url'])}" target="_blank" rel="noopener noreferrer">Google map address<span class="visually-hidden"> (opens in a new tab)</span></a></p>
        <address class="visually-hidden">{escape(CO['legal_name'])}, {office}</address>
      </div>
    </nav>
  </div>
</header>"""


def footer(prefix, home_href):
    office = ", ".join(escape(x) for x in CO["office_lines"])
    return f"""<footer class="site-footer">
  <div class="wrap">
    <a class="footer-logo" href="{home_href}" aria-label="{escape(CO['brand'])} home">{logo(prefix, 'sage')}</a>
    <div class="footer-legal">
      <p class="footer-title">Regulatory disclaimer</p>
      <p>This website is for general information only and does not constitute an offer, solicitation or advice to deal in any securities or financial instruments. Registration of the fund with SEBI is in progress, and no units are offered through this website. Any Category III AIF offering will be made only to eligible investors, in line with SEBI regulations and through the fund&rsquo;s Disclosure Document. Past performance is not indicative of future results. The value of investments may fluctuate and can go up or down, and investors may not get back the amount originally invested. Investors are requested to read the Disclosure Document and Terms &amp; Conditions carefully, when available, and to seek independent professional advice before making any investment decision. Nuvont Capital and its affiliates accept no liability for any direct or consequential losses arising from the use of this website.</p>
      <p>{escape(CO['legal_name'])} &middot; CIN {CO['cin']} &middot; Registered office: {office} &middot; <a href="mailto:{CO['email']}">{CO['email']}</a> &middot; <a href="tel:{CO['phone_link']}">{CO['phone_display']}</a> &middot; Queries and grievances: {escape(CO['grievance_name'])}, {escape(CO['grievance_title'])}</p>
      {regulatory_block()}
      <p class="footer-copy">&copy; {PUB['copyright_year']} {escape(CO['brand'])} all rights reserved <span aria-hidden="true">|</span> <a href="{prefix}disclaimer/">Disclaimer</a> <span aria-hidden="true">|</span> <a href="{prefix}terms/">Terms and conditions</a> <span aria-hidden="true">|</span> <a href="{prefix}privacy/">Privacy policy</a></p>
    </div>
  </div>
</footer>"""


def intro(prefix):
    """Loading counter and flash screen from the Figma board. Shown once per visit."""
    return f"""<div id="intro" class="intro" aria-hidden="true">
  <div class="intro-load"><div class="intro-fill"></div><p class="intro-count"><span id="intro-n">0</span></p></div>
  <div class="intro-flash"><img src="{prefix}assets/brand/logo-light-1200.png" alt="" width="1200" height="125"></div>
</div>"""


def document(*, title, description, canonical, prefix, active, body, page_class, page_key, indexable):
    home_href = prefix or "./"
    robots = "index, follow" if indexable else "noindex, nofollow"
    origin = PUB["canonical_origin"]
    canonical_tags = ""
    if canonical is not None:
        url = f"{origin}/{canonical}"
        canonical_tags = f"""<link rel="canonical" href="{url}">
<meta property="og:url" content="{url}">"""
    return f"""<!DOCTYPE html>
<html lang="en-IN">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="referrer" content="strict-origin-when-cross-origin">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="{escape(description)}">
<meta name="robots" content="{robots}">
{canonical_tags}
<meta property="og:type" content="website">
<meta property="og:locale" content="en_IN">
<meta property="og:site_name" content="{escape(CO['brand'])}">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(description)}">
<meta property="og:image" content="{origin}/assets/brand/og-image.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#163530">
<link rel="icon" href="{prefix}assets/brand/favicon.svg" type="image/svg+xml">
<link rel="icon" href="{prefix}assets/brand/favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="{prefix}assets/brand/apple-touch-icon.png">
<link rel="preload" href="{prefix}assets/fonts/source-serif-4-latin-opsz-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{prefix}assets/fonts/jost-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{prefix}assets/css/styles.css">
<script src="{prefix}assets/js/boot.js"></script>
<script src="{prefix}assets/js/site.js" defer></script>
</head>
<body class="{page_class}">
{intro(prefix)}
{header(prefix, active, home_href, page_key)}
<main id="main" tabindex="-1">
{body}
</main>
{footer(prefix, home_href)}
</body>
</html>
"""


def fill(template, prefix):
    values = {
        "prefix": prefix,
        "email": CO["email"],
        "legal_name": escape(CO["legal_name"]),
        "brand": escape(CO["brand"]),
        "cin": CO["cin"],
        "office": "<br>".join(escape(x) for x in CO["office_lines"]),
        "office_inline": " ".join(escape(x) for x in CO["office_lines"]),
        "maps_url": escape(CO["maps_url"]),
        "phone_display": CO["phone_display"],
        "phone_link": CO["phone_link"],
        "grievance_name": escape(CO["grievance_name"]),
        "grievance_title": escape(CO["grievance_title"]),
        "last_updated": PUB["last_updated"],
        "team_cards": team_cards(prefix),
        "beacon_lenses": beacon_lenses(),
        "principle_slides": principle_slides(prefix),
        "principle_dots": principle_dots(),
        "fund_cards": fund_cards(),
        "performance_card": performance_card(),
        "about_mark": about_mark(),
        "status_statement": status_statement(),
    }

    def swap(match):
        key = match.group(1)
        if key not in values:
            raise KeyError(f"Unknown placeholder: {key}")
        return values[key]

    return re.sub(r"\{\{\s*([a-z0-9_]+)\s*\}\}", swap, template)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def copy_assets():
    """Copy only the folders and files the site uses."""
    for folder in PUBLISH_DIRS:
        source = ROOT / "assets" / folder
        if not source.is_dir():
            continue
        for path in sorted(source.rglob("*")):
            if not path.is_file() or path.name in (".gitkeep", ".DS_Store"):
                continue
            relative = path.relative_to(ROOT / "assets")
            if folder == "fonts" and path.name not in PUBLISH_FONTS:
                continue
            if folder == "js" and path.name not in PUBLISH_JS:
                continue
            target = DIST / "assets" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def build():
    if PUB["indexable"] and PERF["enabled"] and not PERF["approved"]:
        raise SystemExit(
            "Refusing to build an indexable site that shows the Performance card without "
            "compliance approval. Set performance.approved to true after review, or "
            "performance.enabled to false.")
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    copy_assets()

    for key, path, title, description, active in PAGES:
        prefix = "../" * path.count("/")
        template = (ROOT / "pages" / f"{key}.html").read_text(encoding="utf-8")
        write(DIST / path / "index.html", document(
            title=title, description=description, canonical=path, prefix=prefix,
            active=active, body=fill(template, prefix), page_class=f"page-{key}",
            page_key=key, indexable=PUB["indexable"]))

    # The 404 page can be served from any depth, so it needs absolute paths.
    base = PUB["base_path"]
    template = (ROOT / "pages" / "404.html").read_text(encoding="utf-8")
    write(DIST / "404.html", document(
        title="Page not found | Nuvont Capital",
        description="The page you asked for could not be found.",
        canonical=None, prefix=base, active=None, body=fill(template, base),
        page_class="page-404", page_key="404", indexable=False))

    origin = PUB["canonical_origin"]
    urls = "\n".join(f"  <url><loc>{origin}/{p[1]}</loc></url>" for p in PAGES)
    write(DIST / "sitemap.xml",
          '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          f"{urls}\n</urlset>\n")
    write(DIST / "robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {origin}/sitemap.xml\n")
    if GODADDY:
        rules = (ROOT / "deploy" / "godaddy.htaccess").read_text(encoding="utf-8")
        write(DIST / ".htaccess", rules.replace("{{csp}}", CSP))
        with zipfile.ZipFile(UPLOAD_ZIP, "w", zipfile.ZIP_DEFLATED) as bundle:
            for item in sorted(DIST.rglob("*")):
                if item.is_file():
                    bundle.write(item, item.relative_to(DIST).as_posix())
        print(f"Wrote the upload zip {UPLOAD_ZIP.name}")
    print(f"Built {len(PAGES) + 1} pages into {DIST}")


if __name__ == "__main__":
    build()
