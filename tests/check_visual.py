#!/usr/bin/env python3
"""Browser checks with Playwright: layout, text size, fonts, errors, menu, 3D scene,
Beacon ring, principles deck, section rail, motion settings and no-script use.

Screenshots are written to the folder given in SHOTS_DIR (default: .tmp/shots).
"""

import functools
import json
import os
import shutil
import sys
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
BASE = json.loads((ROOT / "site.config.json").read_text())["publishing"]["base_path"]
SHOTS = Path(os.environ.get("SHOTS_DIR", ROOT / ".tmp" / "shots"))

PAGES = ["", "our-offerings/", "philosophy/", "research-focus/", "team/", "contact/",
         "disclaimer/", "privacy/", "terms/", "404.html"]
# name, width, height, is a phone, save screenshots
VIEWPORTS = [
    ("desktop-1512", 1512, 900, False, True),
    ("desktop-1440", 1440, 900, False, True),
    ("mobile-393", 393, 852, True, True),
    ("narrow-320", 320, 720, True, False),
    ("tablet-768", 768, 1024, True, False),
    ("laptop-1024", 1024, 768, False, False),
]

LAYOUT_CHECK = """
() => {
  const out = [];
  const vw = document.documentElement.clientWidth;
  if (document.documentElement.scrollWidth > vw) {
    out.push(`page scrolls sideways: ${document.documentElement.scrollWidth} > ${vw}`);
  }
  const ignore = el => el.closest('.visually-hidden, .skip-link, head, script');
  const shown = el => el.checkVisibility ? el.checkVisibility({visibilityProperty: true}) : el.offsetParent !== null;
  const label = el => el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().replace(/\\s+/g, '.') : '');
  for (const el of document.body.querySelectorAll('*')) {
    if (ignore(el) || !shown(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0) continue;
    // A panel that has not been revealed yet is invisible and tilted; it is judged once it appears.
    if (el.closest('.reveal:not(.in)') && getComputedStyle(el.closest('.reveal:not(.in)')).opacity === '0') continue;
    if (r.right > vw + 0.5 || r.left < -0.5) out.push(`${label(el)} sticks out (${Math.round(r.left)} to ${Math.round(r.right)})`);
  }
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let node, smallest = 999;
  while ((node = walker.nextNode())) {
    const el = node.parentElement;
    if (!node.textContent.trim() || ignore(el) || !shown(el)) continue;
    const size = parseFloat(getComputedStyle(el).fontSize);
    smallest = Math.min(smallest, size);
    if (size < 12) out.push(`text below 12px in ${label(el)}: ${size}`);
    const range = document.createRange();
    range.selectNodeContents(node);
    for (const r of range.getClientRects()) {
      if (r.right > vw + 0.5 || r.left < -0.5) out.push(`text runs off screen: "${node.textContent.trim().slice(0, 40)}"`);
      for (let box = el; box && box !== document.body; box = box.parentElement) {
        const style = getComputedStyle(box);
        if (style.overflow === 'visible') continue;
        const b = box.getBoundingClientRect();
        if (r.right > b.right + 1 || r.bottom > b.bottom + 1) out.push(`text clipped inside ${label(box)}`);
      }
    }
  }
  const brokenImages = [...document.images].filter(i => shown(i) && (!i.complete || i.naturalWidth === 0));
  for (const i of brokenImages) out.push('image did not load: ' + i.getAttribute('src'));
  for (const family of ['Instrument Serif', 'IBM Plex Sans']) {
    if (![...document.fonts].some(f => f.family.replace(/["']/g, '') === family && f.status === 'loaded')) {
      out.push('font not loaded: ' + family);
    }
  }
  return {problems: [...new Set(out)], smallest};
}
"""

errors = []

# Software WebGL for the headless browser, and the browser's own performance chatter
# about it, which is not a fault in the site.
GL_ARGS = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
BROWSER_NOISE = ("GL Driver Message", ".WebGL-", "swiftshader", "software WebGL", "GPU stall")


def expect(condition, message):
    if not condition:
        errors.append(message)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve():
    """Serve dist/ under the same sub-path that GitHub Pages will use."""
    root = Path(tempfile.mkdtemp())
    sub = BASE.strip("/")
    shutil.copytree(DIST, root / sub if sub else root, dirs_exist_ok=True)
    handler = functools.partial(Quiet, directory=str(root))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}{BASE}"


def watch(page, origin, where):
    page.on("console", lambda m: m.type in ("error", "warning")
            and not any(noise in m.text for noise in BROWSER_NOISE)
            and errors.append(f"{where}: console {m.type}: {m.text}"))
    page.on("pageerror", lambda e: errors.append(f"{where}: script error: {e}"))
    page.on("requestfailed", lambda r: errors.append(f"{where}: request failed: {r.url}"))
    page.on("request", lambda r: expect(r.url.startswith(origin) or r.url.startswith("data:"),
                                        f"{where}: request to another site: {r.url}"))
    page.on("response", lambda r: expect(r.status < 400, f"{where}: {r.status} for {r.url}"))


def load(page, url):
    page.goto(url, wait_until="networkidle")
    # Scroll through so that lazy images load, then return to the top.
    page.evaluate("""async () => {
      for (const img of document.images) img.loading = 'eager';
      await Promise.all([...document.images].map(i => i.decode().catch(() => {})));
      await document.fonts.ready;
    }""")


def main():
    if SHOTS.exists():
        shutil.rmtree(SHOTS)
    SHOTS.mkdir(parents=True)
    server, site = serve()
    origin = site[: site.index(BASE)] if BASE != "/" else site
    smallest_seen = 999
    runs = 0

    with sync_playwright() as p:
        browser = p.chromium.launch(args=GL_ARGS)

        for name, width, height, phone, keep in VIEWPORTS:
            context = browser.new_context(viewport={"width": width, "height": height},
                                          is_mobile=phone, has_touch=phone,
                                          reduced_motion="reduce")
            for path in PAGES:
                page = context.new_page()
                where = f"{name} /{path}"
                watch(page, origin, where)
                load(page, site + path)
                result = page.evaluate(LAYOUT_CHECK)
                errors.extend(f"{where}: {x}" for x in result["problems"])
                smallest_seen = min(smallest_seen, result["smallest"])
                runs += 1
                if keep:
                    slug = path.strip("/").replace(".html", "") or "home"
                    page.screenshot(path=str(SHOTS / f"{name}__{slug}.png"), full_page=True)
                page.close()
            context.close()

        # Phone menu, keyboard use and the principles deck.
        context = browser.new_context(viewport={"width": 393, "height": 852}, is_mobile=True, has_touch=True)
        page = context.new_page()
        watch(page, origin, "phone interaction")
        load(page, site)
        expect("scene-on" in page.evaluate("document.documentElement.className"), "phone: 3D scene did not start")
        button = page.locator(".menu-button")
        nav = page.locator("#site-nav")
        expect(button.is_visible() and not nav.is_visible(), "menu: should start closed")
        page.keyboard.press("Tab")
        expect(page.evaluate("document.activeElement.className") == "skip-link",
               "keyboard: first Tab should reach the skip link")
        button.click()
        expect(nav.is_visible() and button.get_attribute("aria-expanded") == "true", "menu: did not open")
        expect(page.locator(".nav-link").count() >= 5, "menu: links missing")
        page.wait_for_timeout(700)
        page.screenshot(path=str(SHOTS / "mobile-393__menu-open.png"))
        result = page.evaluate(LAYOUT_CHECK)
        errors.extend(f"menu open: {x}" for x in result["problems"])
        page.keyboard.press("Escape")
        page.wait_for_timeout(900)
        expect(not nav.is_visible() and button.get_attribute("aria-expanded") == "false",
               "menu: Escape did not close it")
        expect(page.locator(".rail").count() == 0 or not page.locator(".rail").is_visible(),
               "phone: section rail should be hidden")

        deck = page.locator("[data-deck]")
        deck.scroll_into_view_if_needed()
        expect("is-deck" in (deck.get_attribute("class") or ""), "deck: not switched on")
        count = page.locator("[data-deck] .slide").count()
        expect(count == 5, f"deck: expected 5 principles, found {count}")
        current = "[...document.querySelectorAll('[data-deck] .dot')].findIndex(d => d.getAttribute('aria-current') === 'true') + 1"
        shown = "[...document.querySelectorAll('[data-deck] .slide')].map((s,i)=>s.getAttribute('aria-hidden')==='true'?null:i+1).filter(Boolean)"
        expect(page.evaluate(current) == 1, "deck: should start on step 1")
        for step in (2, 3, 4, 5, 1):
            page.get_by_label("Next principle").click()
            page.wait_for_timeout(900)
            expect(page.evaluate(current) == step, f"deck: next did not reach step {step}")
            expect(step in page.evaluate(shown), f"deck: step {step} not shown")
            result = page.evaluate(LAYOUT_CHECK)
            errors.extend(f"deck step {step}: {x}" for x in result["problems"])
        page.get_by_label("Previous principle").click()
        expect(page.evaluate(current) == 5, "deck: previous did not wrap to 5")
        page.locator("[data-deck] .dot").nth(2).click()
        expect(page.evaluate(current) == 3, "deck: dot did not select step 3")
        page.keyboard.press("ArrowRight")
        expect(page.evaluate(current) == 4, "deck: arrow key did not move")
        expect(not page.evaluate("document.querySelector('[data-drum]').classList.contains('is-drum')"),
               "phone: Beacon should be a plain list, not a ring")
        context.close()

        # Desktop: Beacon ring, section rail, next-page card, tilt, scroll progress.
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        watch(page, origin, "desktop interaction")
        load(page, site)
        expect("scene-on" in page.evaluate("document.documentElement.className"), "desktop: 3D scene did not start")
        expect(page.locator("#stage").evaluate("c => c.width > 0 && c.height > 0"), "desktop: canvas has no size")
        drum = page.locator("[data-drum]")
        drum.scroll_into_view_if_needed()
        expect("is-drum" in (drum.get_attribute("class") or ""), "ring: not switched on")
        total = page.locator("[data-drum] .pillar").count()
        expect(total == 6, f"ring: expected 6 lenses, found {total}")
        front = "[...document.querySelectorAll('[data-drum] .pillar')].findIndex(p => p.classList.contains('is-front')) + 1"
        expect(page.evaluate(front) == 1, "ring: should start on lens 1")
        page.get_by_label("Next lens").click()
        page.wait_for_timeout(1200)
        expect(page.evaluate(front) == 2, "ring: next did not reach lens 2")
        expect("2 of 6" in page.locator("[data-drum] .count").inner_text().lower(), "ring: counter did not update")
        page.get_by_label("Previous lens").click()
        page.get_by_label("Previous lens").click()
        page.wait_for_timeout(1200)
        expect(page.evaluate(front) == 6, "ring: previous did not wrap to lens 6")
        result = page.evaluate(LAYOUT_CHECK)
        errors.extend(f"ring: {x}" for x in result["problems"])
        page.locator("[data-drum] .drum-view").focus()
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(1000)
        expect(page.evaluate(front) == 1, "ring: arrow key did not move")

        rail = page.locator(".rail")
        expect(rail.is_visible(), "rail: should show on wide screens")
        links = page.locator(".rail a")
        expect(links.count() >= 5, "rail: too few sections")
        links.nth(2).click()
        page.wait_for_timeout(1800)
        marked = page.evaluate("[...document.querySelectorAll('.rail a')].findIndex(a => a.getAttribute('aria-current') === 'true')")
        expect(marked == 2, f"rail: expected section 3 to be marked, got {marked}")

        card = page.locator(".about-panel.tilt, .tilt").first
        card.scroll_into_view_if_needed()
        box = card.bounding_box()
        page.mouse.move(box["x"] + box["width"] * 0.8, box["y"] + box["height"] * 0.3)
        page.mouse.move(box["x"] + box["width"] * 0.82, box["y"] + box["height"] * 0.32)
        expect("is-tilting" in (card.get_attribute("class") or ""), "tilt: card did not respond to the pointer")
        page.mouse.move(2, 2)
        page.wait_for_timeout(200)
        expect("is-tilting" not in (card.get_attribute("class") or ""), "tilt: card did not settle")

        page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
        page.wait_for_timeout(400)
        progress = float(page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--p')") or 0)
        expect(progress > 0.95, f"progress bar did not reach the end ({progress})")
        page.locator(".next-card").click()
        page.wait_for_load_state("networkidle")
        expect(page.url.rstrip("/").endswith("our-offerings"), f"next card went to {page.url}")
        context.close()

        # Visitors whose browser cannot do WebGL still get a complete site.
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        context.add_init_script("HTMLCanvasElement.prototype.getContext = function () { return null; };")
        page = context.new_page()
        load(page, site)
        classes = page.evaluate("document.documentElement.className")
        expect("no-3d" in classes and "scene-on" not in classes, f"no WebGL: expected the plain background, got '{classes}'")
        expect(not page.locator("#stage").is_visible(), "no WebGL: canvas should be hidden")
        expect(page.locator(".hero-title").is_visible(), "no WebGL: headline hidden")
        result = page.evaluate(LAYOUT_CHECK)
        errors.extend(f"no WebGL: {x}" for x in result["problems"])
        page.screenshot(path=str(SHOTS / "desktop-1440__no-3d.png"))
        context.close()

        # Motion is switched off for visitors who ask for it.
        for setting, wanted in (("reduce", "none"), ("no-preference", "rise")):
            context = browser.new_context(reduced_motion=setting)
            page = context.new_page()
            load(page, site)
            got = page.evaluate("getComputedStyle(document.querySelector('.hero-inner > *')).animationName")
            expect(got == wanted, f"motion ({setting}): animation is '{got}'")
            context.close()

        # Without scripts everything must still be readable and reachable.
        context = browser.new_context(viewport={"width": 393, "height": 852},
                                      java_script_enabled=False, is_mobile=True)
        page = context.new_page()
        page.goto(site, wait_until="networkidle")
        expect(page.locator("#site-nav a").first.is_visible(), "no scripts: navigation hidden")
        expect(page.locator(".slide").nth(4).is_visible(), "no scripts: principles hidden")
        expect(page.locator(".pillar").nth(5).is_visible(), "no scripts: Beacon lenses hidden")
        expect(page.locator(".hero-title").is_visible(), "no scripts: headline hidden")
        context.close()
        browser.close()

    server.shutdown()
    if errors:
        print(f"FAILED: {len(errors)} problem(s)")
        for line in errors[:80]:
            print("  -", line)
        sys.exit(1)
    print(f"PASSED: {runs} page and screen-size runs, no sideways scroll or clipping, "
          f"smallest text {smallest_seen:g}px; menu, keyboard, deck, ring, rail, tilt, 3D fallback, motion and no-script checks")


if __name__ == "__main__":
    main()
