#!/usr/bin/env python3
"""Build the Nuvont Capital website into dist/.

Standard library only. Reads site.config.json, fills the page bodies in pages/
and wraps each one in the shared header and footer.

Drop-in assets: if a real logo, photo or headshot file exists under assets/,
it is used automatically. Otherwise a brand-coloured placeholder is shown.
"""

import json
import re
import shutil
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
CONFIG = json.loads((ROOT / "site.config.json").read_text(encoding="utf-8"))

PUB = CONFIG["publishing"]
CO = CONFIG["company"]
REG = CONFIG["regulatory"]

CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
    "font-src 'self'; connect-src 'none'; object-src 'none'; base-uri 'none'; "
    "form-action 'none'; upgrade-insecure-requests"
)

# key, label, path, short line shown in the phone menu and on the "next page" cards
NAV = [
    ("home", "Home", "", "Start here"),
    ("offerings", "Our Offerings", "our-offerings/", "The fund"),
    ("philosophy", "Philosophy", "philosophy/", "How we think"),
    ("research", "Research Focus", "research-focus/", "What we study"),
    ("team", "Team", "team/", "The people"),
    ("contact", "Contact Us", "contact/", "Get in touch"),
]

# Which 3D camera leg each page uses (see tools/scene/scene.src.js)
SCENES = {"home": "home", "our-offerings": "research", "philosophy": "philosophy", "research-focus": "research",
          "team": "team", "contact": "contact", "disclaimer": "legal", "privacy": "legal",
          "terms": "legal"}

# key, output path, <title>, description, nav item to highlight
PAGES = [
    ("home", "", "Nuvont Capital | Backing the leaders of tomorrow, today",
     "Nuvont Capital Management Private Limited is a Mumbai-based investment firm built on disciplined, research-led work.",
     "home"),
    ("our-offerings", "our-offerings/", "Our Offerings | Nuvont Capital",
     "Nuvont Capital's Category III Alternative Investment Fund: approach, structure and risk management. Registration with SEBI is in progress.",
     "offerings"),
    ("philosophy", "philosophy/", "Investment Philosophy | Nuvont Capital",
     "The Beacon framework and the five principles that guide research at Nuvont Capital.",
     "philosophy"),
    ("research-focus", "research-focus/", "Research Focus | Nuvont Capital",
     "The company segments and sectors that Nuvont Capital studies, explained for general information.",
     "research"),
    ("team", "team/", "Our Team | Nuvont Capital",
     "The people at Nuvont Capital.",
     "team"),
    ("contact", "contact/", "Contact Us | Nuvont Capital",
     "Email, telephone and registered office of Nuvont Capital Management Private Limited, Mumbai.",
     "contact"),
    ("disclaimer", "disclaimer/", "Disclaimer | Nuvont Capital",
     "Important information about the use of this website.", None),
    ("privacy", "privacy/", "Privacy Policy | Nuvont Capital",
     "How Nuvont Capital handles personal information connected with this website.", None),
    ("terms", "terms/", "Terms of Use | Nuvont Capital",
     "The terms that apply to the use of this website.", None),
]


def asset_exists(*parts):
    return ROOT.joinpath("assets", *parts).is_file()


def first_asset(folder, stem, extensions):
    for ext in extensions:
        if asset_exists(folder, f"{stem}.{ext}"):
            return f"assets/{folder}/{stem}.{ext}"
    return None


def logo(prefix, tone="light"):
    """The site is dark green throughout, so the light (cream) logo is used."""
    real = first_asset("brand", f"logo-{tone}", ["svg", "png"])
    if real:
        return f'<img class="logo-img" src="{prefix}{real}" alt="{escape(CO["brand"])}">'
    return (f'<span class="logo-mark" aria-hidden="true">N</span>'
            f'<span class="logo-word">{escape(CO["brand"])}</span>')


def team_cards(prefix):
    out = []
    for person in CONFIG["team"]:
        real = first_asset("team", person["slug"], ["jpg", "jpeg", "png", "webp"])
        if real:
            visual = (f'<img class="portrait" src="{prefix}{real}" '
                      f'alt="Portrait of {escape(person["name"])}" loading="lazy">')
        else:
            initials = "".join(word[0] for word in person["name"].split())
            visual = (f'<div class="portrait monogram" aria-hidden="true">'
                      f'<span>{escape(initials)}</span></div>')
        out.append(
            f'<li class="person tilt reveal">{visual}'
            f'<h2 class="person-name">{escape(person["name"])}</h2>'
            + (f'<p class="person-role">{escape(person["role"])}</p>' if person.get("role") else "")
            + (f'<p class="person-bio">{escape(person["bio"])}</p>' if person.get("bio") else "")
            + '</li>'
        )
    return "\n".join(out)


def beacon_items(level):
    return "\n".join(
        f'<li class="pillar"><span class="pillar-no" aria-hidden="true">{n:02d}</span>'
        f'<h{level}>{escape(p["title"])}</h{level}><p>{escape(p["text"])}</p></li>'
        for n, p in enumerate(CONFIG["beacon"], start=1)
    )


def principle_slides(prefix):
    total = len(CONFIG["principles"])
    out = []
    for number, p in enumerate(CONFIG["principles"], start=1):
        out.append(
            f'<li class="slide" role="group" aria-roledescription="slide" '
            f'aria-label="{number} of {total}">'
            f'<p class="step">Step {number:02d}</p>'
            f'<h3>{escape(p["title"])}</h3><p>{escape(p["text"])}</p></li>'
        )
    return "\n".join(out)


def principle_list():
    return "\n".join(
        f'<li><p class="step">{n:02d}</p><div><h3>{escape(p["title"])}</h3>'
        f'<p>{escape(p["text"])}</p></div></li>'
        for n, p in enumerate(CONFIG["principles"], start=1)
    )


def sector_cards():
    return "\n".join(
        f'<li class="sector glass tilt reveal"><span class="sector-no" aria-hidden="true">{n:02d}</span>'
        f'<h3>{escape(s["title"])}</h3><p>{escape(s["text"])}</p></li>'
        for n, s in enumerate(CONFIG["focus_sectors"], start=1)
    )


def outside_items():
    return "\n".join(f"<li>{escape(s)}</li>" for s in CONFIG["outside_focus"])


def regulatory_block():
    """SLOT: regulatory details. Empty in site.config.json means nothing is shown."""
    lines = []
    if REG["registration_number"]:
        lines.append(f'{REG["registration_label"]}: {REG["registration_number"]}')
    lines.extend(REG["disclosure_lines"])
    if not lines:
        return "<!-- Regulatory details slot: filled from site.config.json -->"
    items = "".join(f"<p>{escape(line)}</p>" for line in lines)
    return f'<div class="footer-regulatory">{items}</div>'


def status_statement():
    """Shown on the Disclaimer page only while no registration number is set."""
    if REG["registration_number"]:
        return ""
    return ("<p>Nothing on this website should be read as a statement that the Company, "
            "or any fund or service, has been registered with or approved by the Securities "
            "and Exchange Board of India or any other authority.</p>")


def header(prefix, active, home_href):
    links = []
    for number, (key, label, path, hint) in enumerate(NAV, start=1):
        href = (prefix + path) or "./"
        current = ' aria-current="page"' if key == active else ""
        css = "nav-link nav-cta" if key == "contact" else "nav-link"
        links.append(
            f'<li><a class="{css}" href="{href}"{current}>'
            f'<span class="nav-no" aria-hidden="true">{number:02d}</span>'
            f'<span class="nav-label">{label}</span>'
            f'<span class="nav-hint">{hint}</span></a></li>'
        )
    return f"""<a class="skip-link" href="#main">Skip to content</a>
<header class="site-header">
  <span class="progress" aria-hidden="true"></span>
  <div class="wrap header-row">
    <a class="logo" href="{home_href}" aria-label="{escape(CO['brand'])} home">{logo(prefix)}</a>
    <button type="button" class="menu-button" aria-expanded="false" aria-controls="site-nav"><span class="menu-label">Menu</span><span class="menu-bars" aria-hidden="true"></span></button>
    <nav id="site-nav" class="site-nav" aria-label="Main">
      <ul>{''.join(links)}</ul>
      <div class="menu-extra">
        <p class="menu-heading">Email</p>
        <p><a href="mailto:{CO['email']}">{CO['email']}</a></p>
        <p class="menu-heading">Visit us</p>
        <p>{'<br>'.join(escape(x) for x in CO['office_lines'])}</p>
      </div>
    </nav>
  </div>
</header>"""


def next_card(active, prefix):
    """A large card at the foot of each main page that leads to the next one."""
    keys = [item[0] for item in NAV]
    if active not in keys:
        return ""
    following = NAV[(keys.index(active) + 1) % len(NAV)]
    key, label, path, hint = following
    lead = "Back to the start" if key == "home" else "Next"
    href = (prefix + path) or "./"
    return f"""<section class="wrap next" aria-label="Continue">
  <a class="next-card tilt" href="{href}">
    <span class="eyebrow">{lead}</span>
    <span class="next-title">{label}</span>
    <span class="next-hint">{hint}</span>
    <span class="next-arrow" aria-hidden="true">&rarr;</span>
  </a>
</section>"""


def footer(prefix, home_href):
    office = " ".join(escape(x) for x in CO["office_lines"])
    return f"""<footer class="site-footer">
  <div class="wrap">
    <a class="logo footer-logo" href="{home_href}" aria-label="{escape(CO['brand'])} home">{logo(prefix)}</a>
    <div class="footer-grid">
      <address class="statutory">
        <p class="statutory-name">{escape(CO['legal_name'])}</p>
        <p>CIN: {CO['cin']}</p>
        <p>Registered office: {office}</p>
        <p>Email: <a href="mailto:{CO['email']}">{CO['email']}</a></p>
        <p>Telephone: <a href="tel:{CO['phone_link']}">{CO['phone_display']}</a></p>
        <p>Contact for queries and grievances: {escape(CO['grievance_name'])}, {escape(CO['grievance_title'])}</p>
      </address>
      <nav class="footer-nav" aria-label="Legal">
        <ul>
          <li><a href="{prefix}disclaimer/">Disclaimer</a></li>
          <li><a href="{prefix}privacy/">Privacy Policy</a></li>
          <li><a href="{prefix}terms/">Terms of Use</a></li>
        </ul>
      </nav>
    </div>
    {regulatory_block()}
    <p class="footer-disclaimer">This website gives general information about {escape(CO['legal_name'])}. Nothing on it is investment, legal or tax advice, or an offer, invitation or solicitation to invest in, subscribe for or deal in any security, fund or financial product, including any Alternative Investment Fund. Investing in securities involves risk, including loss of capital. Past performance does not indicate future results.</p>
    <p class="copyright">&copy; {PUB['copyright_year']} {escape(CO['legal_name'])}. All rights reserved.</p>
  </div>
</footer>"""


def document(*, title, description, canonical, prefix, active, body, page_class, scene, indexable):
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
<meta name="theme-color" content="#063631">
<link rel="icon" href="{prefix}assets/brand/favicon.svg" type="image/svg+xml">
<link rel="icon" href="{prefix}assets/brand/favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="{prefix}assets/brand/apple-touch-icon.png">
<link rel="preload" href="{prefix}assets/fonts/instrument-serif-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{prefix}assets/fonts/ibm-plex-sans-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{prefix}assets/css/styles.css">
<script src="{prefix}assets/js/boot.js"></script>
<script src="{prefix}assets/js/site.js" defer></script>
<script src="{prefix}assets/js/scene.js" defer></script>
</head>
<body class="{page_class}" data-scene="{scene}">
<canvas id="stage" aria-hidden="true"></canvas>
{header(prefix, active, home_href)}
<main id="main" tabindex="-1">
{body}
{next_card(active, prefix)}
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
        "beacon_h3": beacon_items(3),
        "principle_slides": principle_slides(prefix),
        "principle_list": principle_list(),
        "sector_cards": sector_cards(),
        "outside_items": outside_items(),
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


def build():
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    shutil.copytree(ROOT / "assets", DIST / "assets",
                    ignore=shutil.ignore_patterns(".gitkeep", ".DS_Store"))

    for key, path, title, description, active in PAGES:
        prefix = "../" * path.count("/")
        template = (ROOT / "pages" / f"{key}.html").read_text(encoding="utf-8")
        write(DIST / path / "index.html", document(
            title=title, description=description, canonical=path, prefix=prefix,
            active=active, body=fill(template, prefix), page_class=f"page-{key}",
            scene=SCENES[key], indexable=PUB["indexable"]))

    # The 404 page can be served from any depth, so it needs absolute paths.
    base = PUB["base_path"]
    template = (ROOT / "pages" / "404.html").read_text(encoding="utf-8")
    write(DIST / "404.html", document(
        title="Page not found | Nuvont Capital",
        description="The page you asked for could not be found.",
        canonical=None, prefix=base, active=None, body=fill(template, base),
        page_class="page-404", scene="missing", indexable=False))

    origin = PUB["canonical_origin"]
    urls = "\n".join(f"  <url><loc>{origin}/{p[1]}</loc></url>" for p in PAGES)
    write(DIST / "sitemap.xml",
          '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          f"{urls}\n</urlset>\n")
    write(DIST / "robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {origin}/sitemap.xml\n")
    print(f"Built {len(PAGES) + 1} pages into {DIST}")


if __name__ == "__main__":
    build()
