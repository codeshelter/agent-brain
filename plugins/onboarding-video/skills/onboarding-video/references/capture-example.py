"""Capture the screens of a walkthrough, with real data blurred in the page before each screenshot.

A worked example for a web app with a sign-in form. Copy it and change the selectors, scenes and
blur rules for your app. Blurring happens in the browser first, so no saved image holds readable data.

usage:  PORTAL_URL=https://<app> U=<user> P=<password> python3 -I capture.py <out-dir>
Writes <out-dir>/<scene>.jpg (3840x2160) and <out-dir>/targets.json (highlight boxes, 1920x1080 coords).
BLUR_WORDS (comma separated) blurs any text holding those words, such as the signed-in user's name.
ONLY (comma separated scene names) retakes some screens. The browser context is discarded at the end.
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

B = os.environ["PORTAL_URL"].rstrip("/")
O = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "shots")
ONLY = set(filter(None, os.environ.get("ONLY", "").split(",")))
os.makedirs(O, exist_ok=True)
TP = os.path.join(O, "targets.json")
T = json.load(open(TP)) if os.path.exists(TP) else {}
WORDS = [w.strip().lower() for w in os.environ.get("BLUR_WORDS", "").split(",") if w.strip()]

# What holds real data in your app: table cells, titles, avatars, greeting, side panels.
BLUR_SELECTORS = ["table tbody td", "main h1 .user-name", ".avatar", "aside .description", "aside .comment"]

BLUR_JS = r"""([selectors, words]) => {
  const blur = (e) => { e.style.filter = 'blur(6px)'; };
  selectors.forEach(s => document.querySelectorAll(s).forEach(blur));
  if (words.length) document.querySelectorAll('body *').forEach(e => {
    if (e.childElementCount === 0 && words.some(w => (e.textContent || '').toLowerCase().includes(w))) blur(e);
  });
}"""


def box(page, selector):
    """Bounding box of the first match, or None."""
    loc = page.locator(selector)
    b = loc.first.bounding_box() if loc.count() else None
    return [b["x"], b["y"], b["width"], b["height"]] if b else None


def put(key, *boxes):
    """Store one highlight box that covers every box found, clipped to the viewport."""
    found = [b for b in boxes if b]
    if found:
        x0, y0 = max(0, min(b[0] for b in found)), max(0, min(b[1] for b in found))
        x1, y1 = min(1920, max(b[0] + b[2] for b in found)), min(1080, max(b[1] + b[3] for b in found))
        T[key] = [round(x0), round(y0), round(x1 - x0), round(y1 - y0)]
    print(" ", key, T.get(key, "MISSING") if found else "MISSING", flush=True)


def shot(page, name):
    """Blur, then screenshot. The mouse is parked first so no hover state shows."""
    page.mouse.move(4, 1076)
    page.wait_for_timeout(900)
    page.evaluate(BLUR_JS, [BLUR_SELECTORS, WORDS])
    page.wait_for_timeout(300)
    page.screenshot(path=f"{O}/{name}.jpg", type="jpeg", quality=88)
    print("shot", name, flush=True)


def want(name):
    return not ONLY or name in ONLY


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=2,
                                      service_workers="block")
        page = context.new_page()
        page.set_default_timeout(30000)

        page.goto(B + "/login", wait_until="networkidle")
        if want("login"):
            put("login.fields", box(page, 'input[name="username"]'), box(page, 'input[name="password"]'))
            put("login.button", box(page, 'button:has-text("Sign in")'))
            shot(page, "login")
        page.fill('input[name="username"]', os.environ["U"])
        page.fill('input[name="password"]', os.environ["P"])
        page.click('button:has-text("Sign in")')
        page.wait_for_url(lambda u: "/login" not in u, timeout=45000)
        page.wait_for_timeout(3000)

        if want("home"):
            put("home.search", box(page, "input[placeholder*='Search']"))
            put("home.new", box(page, "button:has-text('New page')"))
            shot(page, "home")
        if want("editor"):
            page.click("button:has-text('New page')")
            page.wait_for_timeout(1500)
            put("editor.publish", box(page, "button:has-text('Publish')"))
            shot(page, "editor")

        context.close()
        browser.close()
    json.dump(T, open(TP, "w"), indent=1)


if __name__ == "__main__":
    main()
