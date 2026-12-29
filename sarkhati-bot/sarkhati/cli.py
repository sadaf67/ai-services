"""خط فرمان: ui (پیش‌فرض)، check، sim."""
from __future__ import annotations

import argparse
import asyncio
import logging
import sys
import webbrowser
from pathlib import Path

from aiohttp import web

from .engine import RunSession
from .logger import setup_console_logging
from .ntp import sync_clock
from .profile import PanelProfile, ProfileError
from .server import make_control_app
from .sim.server import SimServer, sim_profile

log = logging.getLogger("sarkhati")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="sarkhati", description="ربات سرخطی — فاز ۱")
    p.add_argument("command", nargs="?", default="ui", choices=["ui", "check", "sim", "inspect"],
                   help="ui: اجرای برنامه | check: بررسی ساعت و پروفایل | sim: فقط شبیه‌ساز | inspect: کمک به پر کردن پروفایل")
    p.add_argument("--profile", default="panel_profile.json", help="مسیر پروفایل پنل")
    p.add_argument("--sim", action="store_true", help="استفاده از پنل شبیه‌ساز محلی (بدون ارتباط با کارگزاری)")
    p.add_argument("--port", type=int, default=8765, help="پورت فرم کنترل (فقط 127.0.0.1)")
    p.add_argument("--log-dir", default="logs")
    p.add_argument("--chromium-path", default=None, help="مسیر مرورگر Chromium/Chrome (اختیاری)")
    p.add_argument("--channel", default=None, help="مثلاً chrome یا msedge برای استفاده از مرورگر نصب‌شده")
    p.add_argument("--url", default=None, help="فقط برای inspect: آدرس شروع")
    p.add_argument("--headless", action="store_true", help="فقط برای تست")
    p.add_argument("--no-open", action="store_true", help="فرم کنترل را خودکار باز نکن")
    return p


def cmd_check(args) -> int:
    print("— همگام‌سازی ساعت با NTP …")
    s = sync_clock()
    if s.ok:
        for r in s.servers:
            print(f"  {r.host:24s} اختلاف {r.offset_ms:+8.2f} ms   رفت‌وبرگشت {r.rtt_ms:6.1f} ms")
        print(f"  میانه: {s.offset_ms:+.2f} ms (ساعت سیستم − ساعت واقعی)، پراکندگی {s.spread_ms:.1f} ms")
    for h, e in s.failed:
        print(f"  ✗ {h}: {e}")
    for w in s.warnings:
        print("  ⚠", w)
    print("  ارسال واقعی:", "مجاز از نظر ساعت" if s.live_ok else "مسدود (همگام‌سازی کافی نیست)")
    ok = s.live_ok
    print("— پروفایل پنل")
    try:
        prof = sim_profile("http://127.0.0.1:0") if args.sim else PanelProfile.load(args.profile)
        miss = prof.missing_for_live()
        print("  کامل برای ارسال واقعی ✓" if not miss else "  فیلدهای خالی برای ارسال واقعی: " + "، ".join(miss))
        ok = ok and not miss
    except ProfileError as e:
        print("  ✗", e)
        ok = False
    return 0 if ok else 1


async def _run_ui(args) -> None:
    sim = None
    if args.sim:
        sim = await SimServer().start()
        profile = sim_profile(sim.base_url)
        log.info("شبیه‌ساز محلی روی %s", sim.base_url)
    else:
        profile = PanelProfile.load(args.profile)
    session = RunSession(profile, log_dir=args.log_dir, headless=args.headless,
                         executable_path=args.chromium_path, channel=args.channel,
                         extra_launch_args=["--no-sandbox"] if args.headless else [])
    app = make_control_app(session, port=args.port)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", args.port).start()
    url = f"http://127.0.0.1:{args.port}/"
    log.info("فرم کنترل: %s  (برای خروج Ctrl+C)", url)
    await session.open_browser()
    await session.sync_clock()
    if not args.no_open:
        webbrowser.open(url)
    try:
        await asyncio.Event().wait()
    finally:
        await session.close()
        await runner.cleanup()
        if sim:
            await sim.stop()


async def _run_inspect(args) -> None:
    from playwright.async_api import async_playwright
    from .inspector import NetworkNotes, collect_elements, render_report
    url = args.url
    if not url:
        try:
            url = PanelProfile.load(args.profile).start_url
        except ProfileError:
            url = "about:blank"
    async with async_playwright() as pw:
        kw = {"headless": args.headless, "args": ["--no-sandbox"] if args.headless else []}
        if args.chromium_path:
            kw["executable_path"] = args.chromium_path
        elif args.channel:
            kw["channel"] = args.channel
        browser = await pw.chromium.launch(**kw)
        ctx = await browser.new_context(no_viewport=True)
        net = NetworkNotes()
        net.attach(ctx)
        page = await ctx.new_page()
        if url != "about:blank":
            await page.goto(url)
        print("۱) در مرورگر باز‌شده وارد حساب شوید و صفحه‌ی ثبت سفارش را باز کنید (رمز را فقط در همان مرورگر بزنید).")
        await asyncio.to_thread(input, "   وقتی صفحه‌ی ثبت سفارش آماده بود Enter بزنید … ")
        pages = [p for p in ctx.pages if not p.is_closed()]
        page = pages[-1]
        elements = await collect_elements(page)
        print("۲) اختیاری: اگر می‌خواهید نمونه‌ی پاسخ سرور ثبت شود، خودتان یک سفارش دستی (با مسئولیت خودتان) بدهید.")
        await asyncio.to_thread(input, "   Enter (بدون ثبت سفارش هم می‌توانید ادامه دهید) … ")
        report = render_report(page.url, elements, net.items)
        Path("inspect_report.md").write_text(report, encoding="utf-8")
        print(report)
        print("گزارش در inspect_report.md ذخیره شد. پیش از ارسال آن را مرور کنید.")
        await browser.close()


async def _run_sim(args) -> None:
    sim = await SimServer(port=args.port).start()
    print("شبیه‌ساز:", sim.base_url + "/login", " (Ctrl+C برای خروج)")
    await asyncio.Event().wait()


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    setup_console_logging()
    if args.command == "check":
        return cmd_check(args)
    run = {"ui": _run_ui, "sim": _run_sim, "inspect": _run_inspect}[args.command]
    try:
        asyncio.run(run(args))
    except ProfileError as e:
        print("خطا:", e, file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nخروج.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
