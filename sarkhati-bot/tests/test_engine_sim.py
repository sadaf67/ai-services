"""تست‌های یکپارچه روی شبیه‌ساز محلی با مرورگر واقعی (headless)."""
import asyncio
import json
import time

import pytest

from sarkhati.clock import format_tehran
from sarkhati.models import OrderParams
from sarkhati.engine import StartError


def params(sim_time_ms, **kw):
    """ساعت ارسال را از epoch (وقت تهران) می‌سازد."""
    t = format_tehran(sim_time_ms)[11:]
    base = dict(symbol="شبیه", side="buy", price=1000, quantity=10, send_time=t, count=1,
                interval_ms=300, lead_ms=0, live=False)
    base.update(kw)
    return OrderParams(**base)


def target_in(sess, seconds):
    ms = (sess.true_now_ms() // 1000 + seconds) * 1000   # سر ثانیه‌ی کامل
    return ms


def read_log(sess):
    return [json.loads(l) for l in open(sess.log_path, encoding="utf-8")]


async def test_dry_run_sends_nothing(make_session, sim):
    s = await make_session()
    t = target_in(s, 3)
    await s.start(params(t, count=3, live=False), min_lead_s=1)
    await s.wait_done(30)
    assert s.state == "done"
    assert sim.orders == []                              # هیچ سفارشی به سرور نرسید
    clicks = [r for r in read_log(s) if r["type"] == "click"]
    assert len(clicks) == 3 and all(c["mode"] == "dry" for c in clicks)
    assert abs(s.summary["max_abs_error_ms"]) < 20


async def test_live_burst_timing_and_interval(make_session, sim):
    s = await make_session()
    t = target_in(s, 3)
    await s.start(params(t, count=4, interval_ms=300, live=True), min_lead_s=1)
    await s.wait_done(30)
    assert s.state == "done" and len(sim.orders) == 4
    arr = [o["arrival_ms"] for o in sim.orders]
    for i, a in enumerate(arr):                           # رسیدن به سرور نزدیک ساعت برنامه‌ریزی‌شده
        assert 0 <= a - (t + i * 300) < 25, (i, a - (t + i * 300))
    gaps = [b - a for a, b in zip(arr, arr[1:])]
    assert all(abs(g - 300) < 15 for g in gaps)
    log = read_log(s)
    resp = [r for r in log if r["type"] == "response"]
    assert len(resp) == 4 and all(r["status"] == 200 for r in resp)
    assert "shouldBeMasked" not in open(s.log_path, encoding="utf-8").read()   # توکن در بدنه‌ی پاسخ ماسک شد


async def test_clock_offset_is_applied(make_session, sim):
    # ساعت سیستم ۲۵۰ms جلوتر از ساعت واقعی فرض می‌شود → ارسال باید ۲۵۰ms دیرتر در ساعت سیستم رخ دهد
    s = await make_session(offset_ms=250.0)
    t = target_in(s, 3)                                   # t بر حسب ساعت واقعی
    await s.start(params(t, live=True), min_lead_s=1)
    await s.wait_done(30)
    arrival_true = sim.orders[0]["arrival_ms"] - 250.0
    assert 0 <= arrival_true - t < 25


async def test_lead_ms_moves_send_earlier(make_session, sim):
    s = await make_session()
    t = target_in(s, 3)
    await s.start(params(t, live=True, lead_ms=100), min_lead_s=1)
    await s.wait_done(30)
    d = sim.orders[0]["arrival_ms"] - (t - 100)
    assert 0 <= d < 25


async def test_rejected_order_stops_further_requests(make_session, sim):
    sim.set(fail_on=1)                                    # اولین سفارش رد می‌شود
    s = await make_session()
    t = target_in(s, 3)
    await s.start(params(t, count=5, interval_ms=600, live=True), min_lead_s=1)
    await s.wait_done(30)
    assert s.state == "aborted" and len(sim.orders) == 1  # بعد از رد، درخواست بعدی نرفت
    assert "رد" in s.message


async def test_http_401_stops(make_session, sim):
    sim.set(mode="401")
    s = await make_session()
    t = target_in(s, 3)
    await s.start(params(t, count=5, interval_ms=600, live=True), min_lead_s=1)
    await s.wait_done(30)
    assert s.state == "aborted" and len(sim.orders) == 1


async def test_user_stop_prevents_remaining(make_session, sim):
    s = await make_session()
    t = target_in(s, 3)
    await s.start(params(t, count=6, interval_ms=600, live=True), min_lead_s=1)
    while len(sim.orders) < 2:
        await asyncio.sleep(0.02)
    await s.stop()
    await s.wait_done(30)
    assert s.state == "aborted" and 2 <= len(sim.orders) <= 3


async def test_stop_before_target_sends_nothing(make_session, sim):
    s = await make_session()
    t = target_in(s, 4)
    await s.start(params(t, count=3, live=True), min_lead_s=1)
    await asyncio.sleep(0.5)
    await s.stop()
    await s.wait_done(30)
    assert s.state == "aborted" and sim.orders == []


async def test_logged_out_page_stops(make_session, sim):
    s = await make_session()
    t = target_in(s, 4)
    await s.start(params(t, count=3, live=True), min_lead_s=1)
    page = s._armed_page
    await page.evaluate("history.pushState({}, '', '/login')")    # شبیه‌سازی خروج از حساب (آدرس ورود)
    await s.wait_done(30)
    assert s.state == "aborted" and sim.orders == []
    assert "خروج" in s.message


async def test_timeout_does_not_retry(make_session, sim, monkeypatch):
    import sarkhati.engine as eng
    monkeypatch.setattr(eng, "RESPONSE_TIMEOUT_S", 2.0)
    sim.set(mode="hang")
    s = await make_session()
    t = target_in(s, 3)
    await s.start(params(t, count=1, live=True), min_lead_s=1)
    await s.wait_done(30)
    assert len(sim.orders) == 1                           # بدون تکرار
    assert any("timeout" in e["msg"] for e in s.events)


async def test_live_blocked_when_ntp_fails(make_session, sim):
    s = await make_session(servers=0)
    t = target_in(s, 3)
    with pytest.raises(StartError):
        await s.start(params(t, live=True), min_lead_s=1)
    assert sim.orders == []


async def test_live_blocked_with_single_ntp_server(make_session, sim):
    s = await make_session(servers=1)
    with pytest.raises(StartError):
        await s.start(params(target_in(s, 3), live=True), min_lead_s=1)


async def test_past_time_and_short_lead_rejected(make_session, sim):
    s = await make_session()
    with pytest.raises(Exception):
        await s.start(params(s.true_now_ms() - 5000), min_lead_s=1)
    with pytest.raises(StartError):
        await s.start(params(s.true_now_ms() + 1000, live=False), min_lead_s=5)


async def test_incomplete_profile_blocks_live(make_session, sim):
    s = await make_session()
    s.profile.order_request_url_contains = ""
    with pytest.raises(StartError) as e:
        await s.start(params(target_in(s, 3), live=True), min_lead_s=1)
    assert "پروفایل" in str(e.value)


async def test_timing_error_distribution_20_runs(make_session, sim):
    """نسخه‌ی کوتاه معیار تحویل؛ نسخه‌ی ۱۰۰ تایی: tools/benchmark_timing.py"""
    s = await make_session()
    errs = []
    for _ in range(20):
        t = target_in(s, 2)
        await s.start(params(t, count=1, live=False), min_lead_s=1)
        await s.wait_done(30)
        errs.append(s.summary["max_abs_error_ms"])
    assert max(errs) < 10, errs
