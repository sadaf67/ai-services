"""هماهنگ‌کننده‌ی اجرا: مرورگر، همگام‌سازی ساعت، پر کردن فرم، آماده‌سازی زمان‌بند و پایش نتیجه."""
from __future__ import annotations

import asyncio
import logging
import statistics
import time
from pathlib import Path
from typing import Awaitable, Callable

from .clock import format_tehran, parse_send_time
from .constants import (
    CLOCK_MAX_AGE_S, MAX_LATE_MS, MIN_ARM_LEAD_S, RESPONSE_TIMEOUT_S, SPIN_MS,
)
from .logger import RunLogger, mask_text
from .models import OrderParams, ValidationError
from .ntp import SyncResult, sync_clock
from .profile import PanelProfile
from .winutil import high_resolution_timer

log = logging.getLogger("sarkhati.engine")
TIMING_JS = (Path(__file__).parent / "timing.js").read_text(encoding="utf-8")
CHROME_ARGS = [
    "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
    "--disable-backgrounding-occluded-windows", "--disable-features=CalculateNativeWinOcclusion",
]

ABORT_TEXT = {
    "user_stop": "توقف توسط کاربر", "user_ui": "توقف توسط کاربر (فرم)", "overlay_stop": "توقف با دکمه‌ی روی صفحه",
    "logged_out_url": "خروج از حساب (آدرس صفحه‌ی ورود)", "logged_out_selector": "خروج از حساب (صفحه‌ی ورود دیده شد)",
    "submit_unavailable": "دکمه‌ی ارسال پیدا نشد یا غیرفعال است", "missed_deadline": "زمان‌بندی دیر شد؛ ارسال انجام نشد",
    "network_error": "خطای شبکه در درخواست سفارش", "rate_limited_429": "سرور محدودیت نرخ داد (۴۲۹)",
    "confirm_not_found": "دکمه‌ی تأیید مرحله‌ی دوم پیدا نشد", "page_reloaded": "صفحه بازآوری شد؛ زمان‌بند از بین رفت",
    "page_closed": "صفحه‌ی مرورگر بسته شد",
}


def abort_text(reason: str | None) -> str:
    if not reason:
        return ""
    if reason.startswith("logged_out_http_"):
        return f"خروج از حساب یا عدم دسترسی ({reason[-3:]})"
    if reason.startswith("http_"):
        return f"پاسخ خطا از سرور ({reason[5:]})"
    if reason.startswith("rejected"):
        return "سفارش رد شد (طبق قاعده‌ی رد در پروفایل)"
    return ABORT_TEXT.get(reason, reason)


class StartError(Exception):
    def __init__(self, errors: list[str] | str):
        self.errors = [errors] if isinstance(errors, str) else list(errors)
        super().__init__("؛ ".join(self.errors))


ClockProvider = Callable[[], Awaitable[SyncResult]]


async def default_clock_provider() -> SyncResult:
    return await asyncio.to_thread(sync_clock)


class RunSession:
    def __init__(self, profile: PanelProfile, log_dir: str | Path = "logs", headless: bool = False,
                 executable_path: str | None = None, channel: str | None = None,
                 extra_launch_args: list[str] | None = None,
                 clock_provider: ClockProvider = default_clock_provider):
        self.profile = profile
        self.log_dir = Path(log_dir)
        self.headless = headless
        self.executable_path = executable_path
        self.channel = channel
        self.extra_launch_args = extra_launch_args or []
        self.clock_provider = clock_provider
        self.sync: SyncResult | None = None
        self.state = "idle"          # idle | preparing | waiting | sending | done | aborted | error
        self.message = ""
        self.events: list[dict] = []
        self.summary: dict | None = None
        self.log_path: str | None = None
        self.target_true_ms: float | None = None
        self.params: OrderParams | None = None
        self._pw = self.browser = self.context = None
        self._task: asyncio.Task | None = None
        self._stop_requested = False

    # ---------- رویدادها ----------
    def event(self, msg: str, level: str = "info") -> None:
        msg = mask_text(msg)
        self.events.append({"t": format_tehran(time.time() * 1000 - (self.sync.offset_ms if self.sync else 0)),
                            "level": level, "msg": msg})
        del self.events[:-300]
        getattr(log, "warning" if level == "warn" else level if level in ("info", "error") else "info")(msg)

    @property
    def busy(self) -> bool:
        return self.state in ("preparing", "waiting", "sending")

    def true_now_ms(self) -> float:
        return time.time() * 1000.0 - (self.sync.offset_ms if self.sync else 0.0)

    # ---------- مرورگر ----------
    async def open_browser(self) -> None:
        from playwright.async_api import async_playwright
        self._pw = await async_playwright().start()
        kw: dict = {"headless": self.headless, "args": CHROME_ARGS + self.extra_launch_args}
        if self.executable_path:
            kw["executable_path"] = self.executable_path
        elif self.channel:
            kw["channel"] = self.channel
        self.browser = await self._pw.chromium.launch(**kw)
        # context موقت: کوکی/توکن روی دیسک ذخیره نمی‌شود و بعد از بستن همه‌چیز پاک است.
        self.context = await self.browser.new_context(no_viewport=True)
        await self.context.add_init_script(script=TIMING_JS)
        page = await self.context.new_page()
        if self.profile.start_url != "about:blank":
            await page.goto(self.profile.start_url)
        self.event("مرورگر باز شد. در همین مرورگر خودتان وارد حساب شوید و به صفحه‌ی ثبت سفارش بروید.")

    async def close(self) -> None:
        try:
            if self.busy:
                await self.stop()
                if self._task:
                    await asyncio.wait_for(self._task, 5)
        except Exception:  # noqa: BLE001
            pass
        for obj, meth in ((self.context, "close"), (self.browser, "close")):
            try:
                if obj:
                    await getattr(obj, meth)()
            except Exception:  # noqa: BLE001
                pass
        if self._pw:
            await self._pw.stop()
        self._pw = self.browser = self.context = None

    def _page(self):
        pages = [p for p in (self.context.pages if self.context else []) if not p.is_closed()]
        if not pages:
            raise StartError("هیچ صفحه‌ی بازی در مرورگر نیست؛ برنامه را دوباره اجرا کنید.")
        base = self.profile.order_page_url
        if base:
            for p in reversed(pages):
                if p.url.startswith(base):
                    return p
        return pages[-1]

    # ---------- ساعت ----------
    async def sync_clock(self) -> SyncResult:
        self.event("در حال همگام‌سازی ساعت با سرورهای NTP …")
        self.sync = await self.clock_provider()
        s = self.sync
        if s.ok:
            self.event(f"اختلاف ساعت سیستم با ساعت واقعی: {s.offset_ms:+.1f} میلی‌ثانیه "
                       f"({len(s.servers)} سرور، پراکندگی {s.spread_ms:.1f}ms)")
        for w in s.warnings:
            self.event(w, "warn")
        return s

    # ---------- شروع ----------
    async def start(self, params: OrderParams, *, min_lead_s: float = MIN_ARM_LEAD_S) -> None:
        if self.busy:
            raise StartError("یک اجرا در حال انجام است.")
        self.state, self.message, self.summary = "preparing", "", None
        self._stop_requested = False
        try:
            await self._prepare_and_arm(params, min_lead_s)
        except (StartError, ValidationError) as e:
            self.state, self.message = "error", str(e)
            self.event(f"شروع نشد: {e}", "warn")
            raise StartError(e.errors) from e
        except Exception as e:  # noqa: BLE001
            self.state, self.message = "error", f"خطای غیرمنتظره: {e}"
            self.event(self.message, "error")
            raise StartError(self.message) from e
        self._task = asyncio.create_task(self._monitor())

    async def _prepare_and_arm(self, p: OrderParams, min_lead_s: float) -> None:
        prof = self.profile
        missing = prof.missing_for_live() if p.live else prof.missing_for_dry()
        if missing:
            raise StartError("پروفایل پنل ناقص است؛ این فیلدها خالی‌اند: " + "، ".join(missing)
                             + ". راهنما: PANEL_NEEDS.md")

        age = (time.time() * 1000 - self.sync.synced_at_sys_ms) / 1000 if self.sync else 1e9
        if age > CLOCK_MAX_AGE_S:
            await self.sync_clock()
        s = self.sync
        if p.live and not (s and s.live_ok):
            raise StartError("همگام‌سازی ساعت (NTP) برای ارسال واقعی کافی نیست؛ ارسال انجام نمی‌شود. "
                             + " ".join(s.warnings if s else []))
        if not (s and s.ok):
            self.event("هشدار: ساعت همگام نشد؛ حالت آزمایشی با ساعت سیستم ادامه می‌یابد.", "warn")

        target_true = parse_send_time(p.send_time, self.true_now_ms())
        if target_true - self.true_now_ms() < min_lead_s * 1000:
            raise StartError(f"ساعت ارسال باید حداقل {min_lead_s:g} ثانیه بعد از لحظه‌ی شروع باشد.")

        page = self._page()
        if prof.order_page_url and not page.url.startswith(prof.order_page_url):
            self.event("رفتن به صفحه‌ی ثبت سفارش …")
            await page.goto(prof.order_page_url)
        await self._fill_form(page, p)

        offset = s.offset_ms if s and s.ok else 0.0
        planned = [target_true + i * p.interval_ms for i in range(p.count)]
        scheduled_true = [t - p.lead_ms for t in planned]
        targets_sys = [t + offset for t in scheduled_true]

        if not p.live and prof.order_request_url_contains:      # دفاع در عمق: در حالت آزمایشی POST سفارش مسدود
            pattern = prof.order_request_url_contains

            async def _block(route):
                if route.request.method == "POST" and pattern in route.request.url:
                    self.event("درخواست سفارش در حالت آزمایشی مسدود شد.", "warn")
                    await route.abort()
                else:
                    await route.continue_()
            await page.route("**/*", _block)
            self._route_page = page
        else:
            self._route_page = None

        mode = "live" if p.live else "dry"
        self.logger = RunLogger(self.log_dir, mode)
        self.log_path = str(self.logger.path)
        self.params, self.target_true_ms = p, target_true
        self._planned, self._scheduled_true, self._offset = planned, scheduled_true, offset
        self.logger.write(
            "run_start", mode=mode, symbol=p.symbol, side=p.side, price=p.price, quantity=p.quantity,
            count=p.count, interval_ms=p.interval_ms, lead_ms=p.lead_ms,
            planned=[format_tehran(t) for t in planned], clock=(s.to_dict() if s else None),
            page_url=page.url.split("?")[0])

        cfg = {"targets": targets_sys, "live": p.live, "submit": prof.submit_button,
               "confirm": prof.confirm_button or None, "pattern": prof.order_request_url_contains,
               "rejection": prof.rejection_config(), "loggedOut": prof.logged_out_config(),
               "spinMs": SPIN_MS, "maxLateMs": MAX_LATE_MS, "overlay": prof.show_stop_overlay}
        self._armed_page = page
        await page.evaluate("cfg => window.__sk.arm(cfg)", cfg)
        self.state = "waiting"
        self.event(f"آماده؛ ارسال {'واقعی' if p.live else 'آزمایشی'} در {format_tehran(scheduled_true[0])} "
                   f"(وقت تهران) — {p.count} درخواست.")

    async def _fill_form(self, page, p: OrderParams) -> None:
        f = self.profile
        for sel in (f.submit_button, f.symbol_input, f.side_buy, f.side_sell, f.price_input, f.quantity_input):
            if await page.locator(sel).count() == 0:
                raise StartError(f"المان «{sel}» در صفحه‌ی فعلی پیدا نشد. به صفحه‌ی ثبت سفارش بروید یا پروفایل را اصلاح کنید.")
        await page.fill(f.symbol_input, p.symbol)
        if f.symbol_suggestion:
            await page.click(f.symbol_suggestion, timeout=5000)
        await page.click(f.side_buy if p.side == "buy" else f.side_sell)
        await page.fill(f.price_input, str(p.price))
        await page.fill(f.quantity_input, str(p.quantity))
        for sel, want in ((f.price_input, p.price), (f.quantity_input, p.quantity)):
            got = "".join(ch for ch in await page.input_value(sel) if ch.isdigit())
            if got != str(want):
                raise StartError(f"مقدار فرم پنل با ورودی نمی‌خواند ({got!r} به‌جای {want}).")
        if not f.symbol_suggestion and await page.input_value(f.symbol_input) != p.symbol:
            raise StartError("نماد در فرم پنل درست ثبت نشد.")
        self.event("فرم پنل پر شد (سفارش هنوز ارسال نشده).")

    # ---------- توقف ----------
    async def stop(self) -> None:
        self._stop_requested = True
        page = getattr(self, "_armed_page", None)
        if page and not page.is_closed() and self.busy:
            try:
                await page.evaluate("window.__sk && window.__sk.stop('user_ui')")
            except Exception:  # noqa: BLE001
                pass
        self.event("درخواست توقف فوری ثبت شد.", "warn")

    # ---------- پایش ----------
    async def _monitor(self) -> None:
        page, p, lg = self._armed_page, self.params, self.logger
        seen_clicks: set[int] = set()
        seen_resp: set[tuple] = set()
        rows: dict[int, dict] = {}
        last_snap: dict | None = None
        abort_reason: str | None = None
        abort_seen_at: float | None = None
        finished_at: float | None = None
        deadline = time.time() + (self.target_true_ms - self.true_now_ms()) / 1000 \
            + (p.count * p.interval_ms) / 1000 + RESPONSE_TIMEOUT_S + 10
        try:
            with high_resolution_timer():
                while True:
                    try:
                        snap = await page.evaluate("window.__sk ? window.__sk.snapshot() : null")
                    except Exception:  # noqa: BLE001
                        snap = None
                        abort_reason = abort_reason or "page_closed"
                    if snap is None or snap["state"] == "idle":
                        abort_reason = abort_reason or "page_reloaded"
                        break
                    last_snap = snap
                    for c in snap["clicks"]:
                        if c["seq"] in seen_clicks:
                            continue
                        seen_clicks.add(c["seq"])
                        self.state = "sending"
                        rows[c["seq"]] = self._click_row(c)
                        lg.write("click", **rows[c["seq"]])
                        self.event(f"درخواست {c['seq']}: خطای لحظه‌ی کلیک {rows[c['seq']]['click_error_ms']:+.2f}ms"
                                   + (" (آزمایشی؛ ارسال نشد)" if c.get("dry") else ""))
                    for r in snap["responses"]:
                        key = (r["seq"], r["t_req_start"])
                        if key in seen_resp:
                            continue
                        seen_resp.add(key)
                        row = self._response_row(r, rows.get(r["seq"]))
                        rows.setdefault(r["seq"], {}).update(row)
                        lg.write("response", **row)
                        self.event(f"درخواست {r['seq']}: پاسخ {row['status']} در {row['response_ms']:.0f}ms", 
                                   "info" if not r.get("reject") else "warn")
                    if snap["abort"] and abort_reason is None:
                        abort_reason = snap["abortReason"]
                        abort_seen_at = time.time()
                        self.event(f"ارسال متوقف شد: {abort_text(abort_reason)}", "warn")
                    if self._stop_requested and not snap["abort"]:
                        await page.evaluate("window.__sk.stop('user_ui')")
                    if snap["state"] == "finished" and finished_at is None:
                        finished_at = time.time()
                    if snap["pending"] == 0 and (snap["state"] in ("finished", "aborted")):
                        break
                    ref = abort_seen_at or finished_at
                    if ref and time.time() - ref > RESPONSE_TIMEOUT_S:
                        self.event("پاسخی دریافت نشد (timeout). تکرار خودکار انجام نمی‌شود؛ "
                                   "وضعیت سفارش را در پنل کارگزاری بررسی کنید.", "warn")
                        lg.write("response_timeout", pending=snap["pending"])
                        break
                    if time.time() > deadline:
                        abort_reason = abort_reason or "deadline"
                        break
                    await asyncio.sleep(0.05)
            await self._finish(rows, last_snap, abort_reason)
        except Exception as e:  # noqa: BLE001
            self.state, self.message = "error", f"خطا در پایش: {e}"
            self.event(self.message, "error")
            lg.write("error", message=str(e))
        finally:
            await self._cleanup_page(page)

    def _click_row(self, c: dict) -> dict:
        i = c["seq"] - 1
        return {
            "seq": c["seq"], "mode": "live" if c.get("live") else "dry",
            "planned": format_tehran(self._planned[i]), "lead_ms": self.params.lead_ms,
            "scheduled": format_tehran(self._scheduled_true[i]),
            "fired": format_tehran(c["t_fire"] - self._offset, 6),
            "click_error_ms": round(c["t_fire"] - (self._scheduled_true[i] + self._offset), 3),
            "click_duration_ms": round(c["t_after"] - c["t_fire"], 3) if c.get("t_after") else None,
        }

    def _response_row(self, r: dict, click_row: dict | None) -> dict:
        i = max(r["seq"] - 1, 0)
        sched_sys = self._scheduled_true[i] + self._offset
        row = {
            "seq": r["seq"], "status": r.get("status"), "error": r.get("error"),
            "request_start": format_tehran(r["t_req_start"] - self._offset, 6),
            "request_start_error_ms": round(r["t_req_start"] - sched_sys, 3),
            "response_ms": round(r["t_end"] - r["t_req_start"], 3),
            "first_byte_ms": round(r["t_head"] - r["t_req_start"], 3) if r.get("t_head") else None,
            "body": r.get("body", "")[:2000], "url": r.get("url"), "reject": r.get("reject"),
        }
        return row

    async def _finish(self, rows: dict, snap: dict | None, abort_reason: str | None) -> None:
        errs = [r["click_error_ms"] for r in rows.values() if "click_error_ms" in r]
        n_resp = sum(1 for r in rows.values() if "status" in r)
        self.summary = {
            "mode": "live" if self.params.live else "dry", "clicks": len(errs), "responses": n_resp,
            "requested": self.params.count,
            "mean_error_ms": round(statistics.fmean(errs), 3) if errs else None,
            "max_abs_error_ms": round(max(abs(e) for e in errs), 3) if errs else None,
            "abort": abort_text(abort_reason) or None, "log": self.log_path,
        }
        self.logger.write("run_end", abort_reason=abort_reason, **self.summary)
        self.state = "aborted" if abort_reason else "done"
        self.message = abort_text(abort_reason) or "پایان یافت"
        if self.params.live and errs and self.params.count > 1:
            self.event("یادآوری: چند درخواست پشت سر هم می‌تواند چند سفارش ثبت کند؛ پنل کارگزاری را بررسی کنید.", "warn")
        self.event(f"پایان: {self.message}. میانگین خطای زمان‌بندی {self.summary['mean_error_ms']}ms، "
                   f"بیشینه {self.summary['max_abs_error_ms']}ms")

    async def _cleanup_page(self, page) -> None:
        try:
            if not page.is_closed():
                await page.evaluate("window.__sk && window.__sk.cleanup()")
        except Exception:  # noqa: BLE001
            pass
        rp = getattr(self, "_route_page", None)
        if rp and not rp.is_closed():
            try:
                await rp.unroute("**/*")
            except Exception:  # noqa: BLE001
                pass

    async def wait_done(self, timeout: float = 60) -> None:
        if self._task:
            await asyncio.wait_for(self._task, timeout)

    def status(self) -> dict:
        s = self.sync
        return {
            "state": self.state, "message": self.message, "busy": self.busy,
            "now_true_ms": self.true_now_ms(), "target_true_ms": self.target_true_ms,
            "target_text": format_tehran(self.target_true_ms) if self.target_true_ms else None,
            "clock": s.to_dict() if s else None, "summary": self.summary, "events": self.events[-60:],
            "log": self.log_path,
        }
