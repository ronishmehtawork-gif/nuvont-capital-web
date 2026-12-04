#!/usr/bin/env python3
"""Browser checks with Playwright: layout, text size, fonts, errors, menu, carousel.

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

PAGES = ["", "philosophy/", "research-focus/", "team/", "contact/",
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
  const shown = el => el.checkVisibility ? el.checkVisibility() : el.offsetParent !== null;
  const label = el => el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().replace(/\\s+/g, '.') : '');
  for (const el of document.body.querySelectorAll('*')) {
    if (ignore(el) || !shown(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0) continue;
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
  for (const family of ['Jost', 'Source Serif 4']) {
    if (![...document.fonts].some(f => f.family.replace(/["']/g, '') === family && f.status === 'loaded')) {
      out.push('font not loaded: ' + family);
    }
  }
  return {problems: [...new Set(out)], smallest};
}
"""

errors = []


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
        browser = p.chromium.launch()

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

        # Phone menu, keyboard use and carousel.
        context = browser.new_context(viewport={"width": 393, "height": 852}, is_mobile=True, has_touch=True)
        page = context.new_page()
        watch(page, origin, "interaction")
        load(page, site)
        button = page.locator(".menu-button")
        nav = page.locator("#site-nav")
        expect(button.is_visible() and not nav.is_visible(), "menu: should start closed")
        page.keyboard.press("Tab")
        expect(page.evaluate("document.activeElement.className") == "skip-link",
               "keyboard: first Tab should reach the skip link")
        button.click()
        expect(nav.is_visible() and button.get_attribute("aria-expanded") == "true", "menu: did not open")
        page.wait_for_timeout(300)
        page.screenshot(path=str(SHOTS / "mobile-393__menu-open.png"))
        result = page.evaluate(LAYOUT_CHECK)
        errors.extend(f"menu open: {x}" for x in result["problems"])
        page.keyboard.press("Escape")
        expect(not nav.is_visible() and button.get_attribute("aria-expanded") == "false",
               "menu: Escape did not close it")

        visible_slides = "[...document.querySelectorAll('.slide')].map((s,i)=>s.hidden?null:i+1).filter(Boolean)"
        expect(page.evaluate(visible_slides) == [1], "carousel: should start on step 1")
        for step in (2, 3, 4, 5, 1):
            page.locator("[data-next]").click()
            expect(page.evaluate(visible_slides) == [step], f"carousel: next did not reach step {step}")
            page.wait_for_timeout(450)
            result = page.evaluate(LAYOUT_CHECK)
            errors.extend(f"carousel step {step}: {x}" for x in result["problems"])
        page.locator("[data-prev]").click()
        expect(page.evaluate(visible_slides) == [5], "carousel: previous did not wrap to 5")
        page.locator(".dot").nth(2).click()
        expect(page.evaluate(visible_slides) == [3], "carousel: dot did not select step 3")
        page.keyboard.press("ArrowRight")
        expect(page.evaluate(visible_slides) == [4], "carousel: arrow key did not move")
        context.close()

        # Motion is switched off for visitors who ask for it.
        for setting, wanted in (("reduce", "none"), ("no-preference", "rise")):
            context = browser.new_context(reduced_motion=setting)
            page = context.new_page()
            load(page, site)
            got = page.evaluate("getComputedStyle(document.querySelector('.hero-copy')).animationName")
            expect(got == wanted, f"motion ({setting}): animation is '{got}'")
            context.close()

        # Without scripts everything must still be readable and reachable.
        context = browser.new_context(viewport={"width": 393, "height": 852},
                                      java_script_enabled=False, is_mobile=True)
        page = context.new_page()
        page.goto(site, wait_until="networkidle")
        expect(page.locator("#site-nav a").first.is_visible(), "no scripts: navigation hidden")
        expect(page.locator(".slide").nth(4).is_visible(), "no scripts: principles hidden")
        context.close()
        browser.close()

    server.shutdown()
    if errors:
        print(f"FAILED: {len(errors)} problem(s)")
        for line in errors[:80]:
            print("  -", line)
        sys.exit(1)
    print(f"PASSED: {runs} page and screen-size runs, no sideways scroll or clipping, "
          f"smallest text {smallest_seen:g}px; menu, keyboard, carousel, motion and no-script checks")


if __name__ == "__main__":
    main()
