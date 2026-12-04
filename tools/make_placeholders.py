#!/usr/bin/env python3
"""Draw the brand-coloured placeholder art and icons.

Run once, by hand, with Playwright installed. It never overwrites a PNG or the
favicon if you have already replaced them with real brand files, unless you
pass --force.
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FORCE = "--force" in sys.argv

G9, G7, T6, T4, CREAM = "#063631", "#044f48", "#427872", "#64908b", "#f4eee6"


def svg(width, height, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="{width}" height="{height}" preserveAspectRatio="xMidYMid slice">{body}</svg>\n')


def windows(x, y, w, h, step, colour, opacity):
    return "".join(
        f'<path d="M{x} {row}h{w}" stroke="{colour}" stroke-width="2" opacity="{opacity}"/>'
        for row in range(y, y + h, step))


def hero():
    body = f'<rect width="1600" height="740" fill="{CREAM}"/>'
    towers = [
        (90, 300, 230, G7, 60), (300, 150, 260, G9, -40), (640, 250, 210, T6, 30),
        (830, 60, 290, G9, 70), (1160, 210, 230, G7, -50), (1360, 330, 220, T4, 40),
    ]
    for x, top, w, colour, slant in towers:
        peak = top + abs(slant)
        left, right = (top, peak) if slant > 0 else (peak, top)
        body += f'<path d="M{x} 740V{left}L{x + w} {right}V740Z" fill="{colour}"/>'
        body += windows(x + 16, max(left, right) + 24, w - 32, 740 - max(left, right) - 30, 26, CREAM, 0.16)
        body += f'<path d="M{x + w // 2} {(left + right) // 2}V740" stroke="{CREAM}" stroke-width="2" opacity="0.12"/>'
    return svg(1600, 740, body)


def principles():
    """Interlocking arches. Deliberately nothing that could read as a chart."""
    body = f'<rect width="1000" height="720" fill="{G7}"/>'
    for radius, colour in [(430, T6), (340, G9), (250, T4), (160, G9)]:
        body += f'<path d="M{500 - radius} 720V430a{radius} {radius} 0 0 1 {radius * 2} 0v290Z" fill="{colour}"/>'
    body += f'<path d="M500 270V720" stroke="{CREAM}" stroke-width="3" opacity="0.35"/>'
    return svg(1000, 720, body)


def research():
    """A continuous wall of window frames, so that any crop still looks whole."""
    body = f'<rect width="1000" height="800" fill="{CREAM}"/>'
    shades = [T4, T6, G7, G9]
    for row in range(7):
        for col in range(9):
            x, y = col * 116 - 18, row * 116 - 14
            body += f'<rect x="{x}" y="{y}" width="104" height="104" fill="{shades[(row + col * 3) % 4]}"/>'
            body += f'<path d="M{x + 52} {y}v104M{x} {y + 52}h104" stroke="{CREAM}" stroke-width="2" opacity="0.22"/>'
    return svg(1000, 800, body)


def contact():
    """A table seen from above with places around it. No arrows or slopes."""
    body = f'<rect width="1200" height="760" fill="{G9}"/>'
    for radius, colour in [(340, G7), (230, T6), (150, T4)]:
        body += f'<circle cx="600" cy="380" r="{radius}" fill="{colour}"/>'
    for cx, cy in [(600, 95), (885, 380), (600, 665), (315, 380)]:
        body += f'<circle cx="{cx}" cy="{cy}" r="46" fill="{CREAM}" opacity="0.85"/>'
    return svg(1200, 760, body)


def n_shape(colour):
    """A plain geometric initial. A stand-in only, not the brand mark."""
    return f'<path d="M150 372V140h52l108 148V140h52v232h-52L202 224v148Z" fill="{colour}"/>'


FAVICON = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">'
           f'<rect width="512" height="512" fill="{G9}"/>{n_shape(CREAM)}</svg>\n')


def save(path, text, protect=False):
    if protect and path.exists() and not FORCE:
        print("kept", path.relative_to(ROOT))
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print("wrote", path.relative_to(ROOT))


def main():
    for name, art in [("hero", hero()), ("principles", principles()),
                      ("research", research()), ("contact", contact())]:
        save(ASSETS / "placeholders" / f"{name}.svg", art)
    save(ASSETS / "brand" / "favicon.svg", FAVICON, protect=True)

    font = (ASSETS / "fonts" / "source-serif-4-latin-500-normal.woff2").as_uri()
    sans = (ASSETS / "fonts" / "jost-latin-400-normal.woff2").as_uri()
    page_dir = ROOT / ".tmp"
    page_dir.mkdir(exist_ok=True)
    og = f"""<!doctype html><meta charset="utf-8"><style>
@font-face{{font-family:S;src:url('{font}')}} @font-face{{font-family:J;src:url('{sans}')}}
body{{margin:0;width:1200px;height:630px;background:{G9};color:{CREAM};display:flex;flex-direction:column;justify-content:center;padding:0 90px;box-sizing:border-box}}
h1{{font:500 92px/1 S;margin:0 0 34px;text-transform:uppercase;white-space:nowrap}}
p{{font:400 40px/1.3 J;margin:0;color:#a9c4c0}}</style>
<h1>Nuvont Capital</h1><p>Backing the leaders of tomorrow, today.</p>"""
    icon = f"<!doctype html><style>body{{margin:0}}svg{{display:block;width:100vw;height:100vh}}</style>{FAVICON}"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for name, html, width, height in [
                ("og-image.png", og, 1200, 630),
                ("favicon-32.png", icon, 32, 32),
                ("apple-touch-icon.png", icon, 180, 180)]:
            target = ASSETS / "brand" / name
            if target.exists() and not FORCE:
                print("kept", target.relative_to(ROOT))
                continue
            source = page_dir / "render.html"
            source.write_text(html, encoding="utf-8")
            page = browser.new_page(viewport={"width": width, "height": height})
            page.goto(source.as_uri())
            page.evaluate("document.fonts.ready")
            page.screenshot(path=str(target))
            page.close()
            print("wrote", target.relative_to(ROOT))
        browser.close()
    for leftover in page_dir.iterdir():
        leftover.unlink()
    page_dir.rmdir()


if __name__ == "__main__":
    main()
