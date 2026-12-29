"""سرور کنترل محلی (فقط 127.0.0.1) و فرم فارسی.

امنیت: چون هر وب‌سایتی می‌تواند به localhost درخواست بفرستد، همه‌ی درخواست‌ها به توکن تصادفیِ
همین اجرا و Host/Origin محلی نیاز دارند. حالت واقعی علاوه بر این به تأیید صریح نیاز دارد.
"""
from __future__ import annotations

import json
import secrets
from pathlib import Path

from aiohttp import web

from .clock import format_tehran, parse_send_time
from .constants import LIVE_CONFIRM_WORD, MAX_REQUESTS, MIN_INTERVAL_MS
from .engine import RunSession, StartError
from .models import OrderParams, ValidationError

STATIC = Path(__file__).parent / "static"


def make_control_app(session: RunSession, token: str | None = None, port: int = 8765) -> web.Application:
    token = token or secrets.token_urlsafe(24)
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    @web.middleware
    async def guard(request: web.Request, handler):
        if request.host not in allowed_hosts:
            return web.json_response({"errors": ["Host نامعتبر"]}, status=403)
        origin = request.headers.get("Origin")
        if origin and origin.split("://", 1)[-1] not in allowed_hosts:
            return web.json_response({"errors": ["Origin نامعتبر"]}, status=403)
        if request.path != "/" and request.headers.get("X-Sarkhati-Token") != token:
            return web.json_response({"errors": ["توکن نامعتبر"]}, status=403)
        return await handler(request)

    app = web.Application(middlewares=[guard])
    app["token"] = token
    app["session"] = session

    async def index(_):
        html = (STATIC / "index.html").read_text(encoding="utf-8")
        html = (html.replace("__TOKEN__", token).replace("__MAX__", str(MAX_REQUESTS))
                .replace("__MININT__", str(MIN_INTERVAL_MS)).replace("__WORD__", LIVE_CONFIRM_WORD))
        return web.Response(text=html, content_type="text/html", headers={"Cache-Control": "no-store"})

    async def state(_):
        return web.json_response(session.status())

    async def sync(_):
        s = await session.sync_clock()
        return web.json_response(s.to_dict())

    def _parse(body: dict) -> OrderParams:
        return OrderParams.from_form(body.get("form", {}), live=bool(body.get("live")))

    async def preview(request: web.Request):
        body = await request.json()
        try:
            p = _parse(body)
            target = parse_send_time(p.send_time, session.true_now_ms())
        except ValidationError as e:
            return web.json_response({"errors": e.errors}, status=400)
        warnings = []
        if p.count > 1:
            warnings.append(f"{p.count} درخواست پشت سر هم ارسال می‌شود؛ ممکن است {p.count} سفارش جداگانه ثبت شود.")
        missing = session.profile.missing_for_live() if p.live else session.profile.missing_for_dry()
        if missing:
            warnings.append("پروفایل پنل ناقص است: " + "، ".join(missing))
        return web.json_response({
            "fingerprint": p.fingerprint(), "warnings": warnings,
            "summary": {"نماد": p.symbol, "نوع": p.side_fa, "قیمت": f"{p.price:,}", "تعداد سهم": f"{p.quantity:,}",
                        "ساعت ارسال (تهران)": format_tehran(target - p.lead_ms), "تعداد درخواست": p.count,
                        "فاصله (ms)": p.interval_ms if p.count > 1 else "—",
                        "حالت": "واقعی" if p.live else "آزمایشی"},
        })

    async def start(request: web.Request):
        body = await request.json()
        try:
            p = _parse(body)
            if p.live:
                if str(body.get("confirm", "")).strip() != LIVE_CONFIRM_WORD:
                    raise ValidationError(f"برای ارسال واقعی باید کلمه‌ی «{LIVE_CONFIRM_WORD}» را تایپ کنید.")
                if body.get("fingerprint") != p.fingerprint():
                    raise ValidationError("خلاصه‌ی تأییدشده با مقادیر فعلی فرم یکی نیست؛ دوباره تأیید کنید.")
            await session.start(p)
        except (ValidationError, StartError) as e:
            return web.json_response({"errors": e.errors}, status=400)
        return web.json_response({"ok": True})

    async def stop(_):
        await session.stop()
        return web.json_response({"ok": True})

    app.add_routes([web.get("/", index), web.get("/api/state", state), web.post("/api/sync", sync),
                    web.post("/api/preview", preview), web.post("/api/start", start), web.post("/api/stop", stop)])
    return app
