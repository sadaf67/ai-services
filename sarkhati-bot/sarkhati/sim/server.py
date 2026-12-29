"""شبیه‌ساز محلی پنل کارگزاری برای توسعه و تست. هیچ ارتباطی با سرور واقعی ندارد.

صفحه‌ی ورود فقط یک دکمه دارد و هیچ فیلد رمز یا کد تأییدی ندارد.
"""
from __future__ import annotations

import asyncio
import time

from aiohttp import web

from ..profile import PanelProfile

LOGIN_HTML = """<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><title>ورود (شبیه‌ساز)</title>
<body style="font-family:Tahoma;padding:40px"><h2>پنل شبیه‌ساز — صفحه‌ی ورود</h2>
<p>این یک پنل ساختگی برای تست است. رمز یا کدی نیاز نیست.</p>
<button id="login" onclick="location.href='/order'">ورود به شبیه‌ساز</button></body></html>"""

ORDER_HTML = """<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><title>ثبت سفارش (شبیه‌ساز)</title>
<body style="font-family:Tahoma;padding:30px;max-width:520px">
<h2>ثبت سفارش — شبیه‌ساز</h2>
<label>نماد <input id="symbol"></label><br><br>
<div><button id="side-buy" type="button" onclick="side='buy';this.style.outline='2px solid green'">خرید</button>
<button id="side-sell" type="button" onclick="side='sell';this.style.outline='2px solid red'">فروش</button></div><br>
<label>قیمت <input id="price" inputmode="numeric"></label><br><br>
<label>تعداد <input id="quantity" inputmode="numeric"></label><br><br>
<button id="submit" type="button">ارسال سفارش</button>
<pre id="result"></pre>
<script>
let side=null, n=0;
document.getElementById('submit').addEventListener('click', async () => {
  const body = JSON.stringify({nscId: symbol.value, orderSide: side==='buy'?1:2, price:+price.value, quantity:+quantity.value});
  const r = await fetch('/api/order', {method:'POST', headers:{'Content-Type':'application/json'}, body});
  const t = await r.text(); document.getElementById('result').textContent += r.status + ' ' + t + '\\n';
});
</script></body></html>"""


def make_app() -> web.Application:
    app = web.Application()
    app["orders"] = []          # هر مورد: {arrival_ms, body}
    app["behavior"] = {"mode": "accept", "delay_ms": 0, "fail_on": None}

    async def login(_):
        return web.Response(text=LOGIN_HTML, content_type="text/html")

    async def order_page(_):
        return web.Response(text=ORDER_HTML, content_type="text/html")

    async def api_order(request: web.Request):
        arrival = time.time() * 1000.0
        body = await request.text()
        app["orders"].append({"arrival_ms": arrival, "body": body})
        n = len(app["orders"])
        b = app["behavior"]
        if b["delay_ms"]:
            await asyncio.sleep(b["delay_ms"] / 1000)
        mode = "reject" if b["fail_on"] == n else b["mode"]
        if mode == "reject":
            return web.json_response({"isSuccess": False, "message": "رد شد (شبیه‌ساز)"})
        if mode == "401":
            return web.json_response({"message": "unauthorized"}, status=401)
        if mode == "429":
            return web.json_response({"message": "too many"}, status=429)
        if mode == "hang":
            await asyncio.sleep(60)
        return web.json_response({"isSuccess": True, "message": "ثبت شد",
                                  "orderId": f"SIM-{n}", "token": "eyJhbGciOi.shouldBeMasked.signature"})

    async def set_behavior(request: web.Request):
        app["behavior"].update(await request.json())
        return web.json_response(app["behavior"])

    async def reset(_):
        app["orders"].clear()
        app["behavior"].update({"mode": "accept", "delay_ms": 0, "fail_on": None})
        return web.json_response({"ok": True})

    async def orders(_):
        return web.json_response(app["orders"])

    app.add_routes([
        web.get("/", login), web.get("/login", login), web.get("/order", order_page),
        web.post("/api/order", api_order), web.post("/sim/behavior", set_behavior),
        web.post("/sim/reset", reset), web.get("/sim/orders", orders),
    ])
    return app


def sim_profile(base_url: str) -> PanelProfile:
    return PanelProfile(
        name="simulator", login_url=f"{base_url}/login", order_page_url=f"{base_url}/order",
        symbol_input="#symbol", side_buy="#side-buy", side_sell="#side-sell", price_input="#price",
        quantity_input="#quantity", submit_button="#submit", order_request_url_contains="/api/order",
        rejection_json_paths=[{"path": "isSuccess", "bad_values": [False]}],
        logged_out_url_contains=["/login"],
    )


class SimServer:
    def __init__(self, port: int = 0):
        self.app = make_app()
        self.runner = web.AppRunner(self.app)
        self.port = port
        self.base_url = ""

    async def start(self) -> "SimServer":
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", self.port)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]  # noqa: SLF001
        self.base_url = f"http://127.0.0.1:{self.port}"
        return self

    async def stop(self) -> None:
        await self.runner.cleanup()

    @property
    def orders(self) -> list:
        return self.app["orders"]

    def set(self, **kw) -> None:
        self.app["behavior"].update(kw)

    def reset(self) -> None:
        self.app["orders"].clear()
        self.app["behavior"].update({"mode": "accept", "delay_ms": 0, "fail_on": None})
