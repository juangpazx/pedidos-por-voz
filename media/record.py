"""Record the live demo's guided tour and take README screenshots.

    python media/record.py [url]
Needs: pip install playwright (uses the installed Microsoft Edge, no browser download).
"""
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "https://juangpazx.github.io/pedidos-por-voz/"
OUT = Path(__file__).resolve().parent
SIZE = {"width": 1600, "height": 900}
SHOTS = {1: "order", 4: "routes", 5: "loading", 9: "savings"}  # tour step index -> screenshot name
HOLD = [6, 6, 5, 4, 4, 4, 3, 4, 4, 4]  # seconds each tour step stays on screen

with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge")
    ctx = browser.new_context(viewport=SIZE, record_video_dir=str(OUT / "raw"), record_video_size=SIZE,
                              device_scale_factor=1, locale="es-ES")
    page = ctx.new_page()
    page.goto(URL)
    page.wait_for_load_state("networkidle")
    page.evaluate("localStorage.clear()")
    page.reload()
    page.wait_for_load_state("networkidle")
    page.screenshot(path=str(OUT / "home.png"))
    time.sleep(2)
    page.click("#tourBtn")
    for i, hold in enumerate(HOLD):
        page.wait_for_selector("#tourNext:not([disabled])", timeout=60000)
        time.sleep(hold)
        if i in SHOTS:
            page.screenshot(path=str(OUT / f"{SHOTS[i]}.png"))
        page.click("#tourNext")
    time.sleep(2)
    video = page.video
    ctx.close()
    Path(video.path()).replace(OUT / "tour.webm")
    browser.close()
print("ok", sorted(x.name for x in OUT.iterdir()))
