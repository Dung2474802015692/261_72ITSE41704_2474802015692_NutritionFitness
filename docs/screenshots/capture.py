"""Take report screenshots of the running NutriLog app with headless Edge over the DevTools protocol.

usage: python capture.py <out_dir> [base_url]
"""
import asyncio
import base64
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import websockets

OUT = Path(sys.argv[1])
BASE = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:5057"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
PORT = 9333
PROFILE = Path(__file__).with_name("edge-profile")


class Page:
    def __init__(self, ws):
        self.ws, self.n = ws, 0

    async def send(self, method, **params):
        self.n += 1
        my = self.n
        await self.ws.send(json.dumps({"id": my, "method": method, "params": params}))
        while True:
            msg = json.loads(await self.ws.recv())
            if msg.get("id") == my:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg.get("result", {})

    async def js(self, expr):
        r = await self.send("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        return r.get("result", {}).get("value")

    async def settle(self):
        for _ in range(100):
            await asyncio.sleep(0.1)
            if await self.js("document.readyState") == "complete":
                await asyncio.sleep(0.25)
                return

    async def go(self, path):
        await self.send("Page.navigate", url=BASE + path)
        await self.settle()

    async def submit(self, selector, values, button=None):
        """Fill fields (name -> value) in the form matched by selector and submit it like a user."""
        await self.js(f"""(() => {{
            const f = document.querySelector({json.dumps(selector)});
            const v = {json.dumps(values)};
            for (const [k, val] of Object.entries(v)) {{
                const el = f.elements[k];
                if (el instanceof RadioNodeList) {{ for (const r of el) r.checked = (r.value === val); }}
                else el.value = val;
            }}
            f.noValidate = true;
            f.requestSubmit({json.dumps(button)} ? f.querySelector({json.dumps(button or 'x')}) : undefined);
        }})()""")
        await self.settle()

    async def shot(self, name, full=False, height=820):
        h = height
        if full:
            h = int(await self.js("Math.ceil(document.documentElement.scrollHeight)"))
        await self.send("Emulation.setDeviceMetricsOverride", width=1280, height=h, deviceScaleFactor=1.5, mobile=False)
        await asyncio.sleep(0.3)
        data = await self.send("Page.captureScreenshot", format="png")
        (OUT / f"{name}.png").write_bytes(base64.b64decode(data["data"]))
        await self.send("Emulation.setDeviceMetricsOverride", width=1280, height=820, deviceScaleFactor=1.5, mobile=False)
        print("shot", name, h)


async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    targets = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list"))
    url = next(t["webSocketDebuggerUrl"] for t in targets if t["type"] == "page")
    async with websockets.connect(url, max_size=50_000_000) as ws:
        p = Page(ws)
        await p.send("Page.enable")
        await p.send("Emulation.setDeviceMetricsOverride", width=1280, height=820, deviceScaleFactor=1.5, mobile=False)

        # UC-01: login page and a refused registration (TC-07)
        await p.go("/login")
        await p.shot("s01_login")
        await p.go("/register")
        await p.submit("form.stack", {"username": "thu_le", "password": "abc1234", "confirm": "abc1234"})
        await p.shot("s02_register_refused")

        # Member session
        await p.go("/login")
        await p.submit("form.stack", {"username": "lan_nguyen", "password": "Demo@2026"})
        await p.shot("s03_dashboard", full=True)

        # UC-02
        await p.go("/profile")
        await p.shot("s04_profile")
        await p.submit("form.stack", {"goal_type": "lose", "weekly_rate_kg": "1.5", "target_weight_kg": "55"})
        await p.shot("s05_profile_refused")

        # UC-03
        await p.go("/meals/new?meal_type=lunch&q=c%C6%A1m")
        await p.shot("s06_meal_search")
        await p.submit("tbody tr:first-child form", {"grams": "180"})
        await p.shot("s07_meal_logged")
        entry = await p.js("document.querySelector('a[href*=\"/meals/\"][href$=\"/edit\"]').getAttribute('href')")
        await p.go(entry)
        await p.shot("s08_meal_edit")

        # UC-04
        await p.go("/workouts")
        await p.shot("s09_workouts")

        # UC-05
        await p.go("/progress")
        await p.shot("s10_progress", full=True)

        # UC-06
        await p.go("/recipes")
        await p.shot("s11_recipes")
        await p.go("/recipes/new")
        await p.js("""(() => {
            const f = document.querySelector('form.stack');
            f.name.value = 'Bún tôm rau sống'; f.servings.value = '2';
            const pick = (i, txt, g) => { const s = f['food_' + i];
                s.value = [...s.options].find(o => o.text.startsWith(txt)).value; f['grams_' + i].value = g; };
            pick(0, 'Bún', '400'); pick(1, 'Tôm', '200'); pick(2, 'Xà lách', '100'); pick(3, 'Giá đỗ', '80');
            pick(4, 'Nước mắm', '20');
        })()""")
        await p.shot("s12_recipe_new", full=True)
        await p.js("document.querySelector('form.stack').requestSubmit()")
        await p.settle()
        await p.shot("s13_recipe_detail")

        # FR-13: another Member's entry is not found
        await p.go("/meals/5283/edit")   # first entry of minh_tran
        await p.shot("s14_not_found")

        # UC-07 Administrator
        await p.js("document.querySelector('form.logout').requestSubmit()")
        await p.settle()
        await p.go("/login")
        await p.submit("form.stack", {"username": "admin", "password": "Admin@2026"})
        await p.shot("s15_admin_foods")
        await p.go("/admin/foods/new")
        await p.submit("form.stack", {"name": "Mỡ heo (lard)", "kcal": "950", "protein": "0", "carbs": "0", "fat": "100"})
        await p.shot("s16_admin_food_refused")


if __name__ == "__main__":
    PROFILE.mkdir(exist_ok=True)
    edge = subprocess.Popen([EDGE, "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={PROFILE}",
                             "--no-first-run", "--disable-extensions", "--window-size=1280,820", "about:blank"])
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/version", timeout=1)
                break
            except OSError:
                time.sleep(0.2)
        asyncio.run(main())
    finally:
        edge.terminate()
