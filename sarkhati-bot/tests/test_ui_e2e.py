"""کاربر واقعی را شبیه می‌کند: فرم فارسی در مرورگر، خلاصه، تأیید و اجرا روی شبیه‌ساز."""
import asyncio

import pytest_asyncio
from aiohttp import web
from playwright.async_api import async_playwright

from sarkhati.clock import format_tehran
from sarkhati.engine import RunSession
from sarkhati.server import make_control_app
from sarkhati.sim.server import sim_profile
from conftest import chromium_path, fake_clock

PORT = 18765


@pytest_asyncio.fixture
async def ui(sim, tmp_path):
    sess = RunSession(sim_profile(sim.base_url), log_dir=tmp_path, headless=True, executable_path=chromium_path(),
                      extra_launch_args=["--no-sandbox"], clock_provider=fake_clock())
    await sess.open_browser()
    await sess.sync_clock()
    runner = web.AppRunner(make_control_app(sess, port=PORT))
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", PORT).start()
    pw = await async_playwright().start()
    br = await pw.chromium.launch(executable_path=chromium_path(), args=["--no-sandbox"])
    page = await br.new_page(viewport={"width": 1100, "height": 760})
    await page.goto(f"http://127.0.0.1:{PORT}/")
    yield sess, page
    await br.close(); await pw.stop(); await runner.cleanup(); await sess.close()


async def fill(page, sess, secs, **over):
    t = format_tehran((sess.true_now_ms() // 1000 + secs) * 1000)[11:]
    vals = dict(symbol="شبیه", price="۱۲۳۴۵", quantity="۱۰۰", send_time=t, count="2", interval_ms="300", lead_ms="0")
    vals.update(over)
    for k, v in vals.items():
        await page.fill(f"#{k}", v)


async def test_dry_run_through_ui(ui, sim):
    sess, page = ui
    sess.params = None
    await fill(page, sess, 7)
    await page.click("#go")
    await page.wait_for_selector("dialog[open]")
    assert "شبیه" in await page.inner_text("#dlgsum") and "آزمایشی" in await page.inner_text("#dlgmode")
    assert await page.is_hidden("#dlglive")                     # در حالت آزمایشی تایپ تأیید لازم نیست
    await page.screenshot(path="/tmp/claude-0/ui_dialog.png")
    await page.click("#ok")
    await page.wait_for_function("document.getElementById('pill').textContent.includes('در انتظار')", timeout=8000)
    await page.screenshot(path="/tmp/claude-0/ui_waiting.png")
    await sess.wait_done(30)
    await page.wait_for_function("document.getElementById('pill').textContent === 'پایان'", timeout=8000)
    assert sim.orders == []


async def test_live_requires_typed_confirmation_in_ui(ui, sim):
    sess, page = ui
    await fill(page, sess, 14, count="1")
    await page.check("#live")
    await page.click("#go")
    await page.wait_for_selector("dialog[open]")
    assert await page.is_visible("#dlglive")
    await page.fill("#confirm", "نه")
    await page.click("#ok")
    await page.wait_for_selector("#errs", state="visible")
    assert "تایید" in await page.inner_text("#errs")
    assert sim.orders == [] and not sess.busy
    await page.click("#go"); await page.wait_for_selector("dialog[open]")
    await page.fill("#confirm", "تایید"); await page.click("#ok")
    await page.wait_for_function("document.getElementById('pill').textContent.includes('در انتظار')", timeout=8000)
    await sess.wait_done(30)
    assert len(sim.orders) == 1


async def test_ui_stop_button(ui, sim):
    sess, page = ui
    await fill(page, sess, 8, count="5", interval_ms="600")
    await page.check("#live"); await page.click("#go")
    await page.wait_for_selector("dialog[open]"); await page.fill("#confirm", "تایید"); await page.click("#ok")
    await page.wait_for_function("document.getElementById('pill').textContent.includes('در انتظار')", timeout=8000)
    await page.screenshot(path="/tmp/claude-0/ui_live_waiting.png")
    await page.click("#stop")
    await sess.wait_done(30)
    assert sess.state == "aborted" and sim.orders == []


async def test_validation_errors_shown_persian(ui):
    sess, page = ui
    await fill(page, sess, 7, count="11", price="0")
    await page.click("#go")
    await page.wait_for_selector("#errs", state="visible")
    txt = await page.inner_text("#errs")
    assert "قیمت" in txt and "تعداد درخواست" in txt
