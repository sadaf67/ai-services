import time
from datetime import datetime

import pytest

from sarkhati.clock import TZ, format_tehran, parse_send_time
from sarkhati.models import ValidationError
from sarkhati.ntp import sync_clock


def fake_transport(local_offset_s: float, rtt_s: float = 0.02, fail: set | None = None):
    """سروری که ساعتش درست است و ساعت محلی local_offset_s ثانیه جلوتر است."""
    fail = fail or set()

    def t(host, timeout):
        if host in fail:
            raise TimeoutError("timeout")
        true = time.time()
        t0 = true + local_offset_s
        t1 = true + rtt_s / 2
        t2 = t1
        t3 = t0 + rtt_s
        return t0, t1, t2, t3
    return t


def test_offset_sign_and_value():
    r = sync_clock(["a", "b", "c"], samples=2, transport=fake_transport(0.250))
    assert r.ok and r.live_ok
    assert r.offset_ms == pytest.approx(250, abs=5)        # ساعت سیستم ۲۵۰ms جلوتر است


def test_median_ignores_outlier_server():
    base = fake_transport(0.100)
    bad = fake_transport(2.0)

    def mixed(host, timeout):
        return (bad if host == "x" else base)(host, timeout)
    r = sync_clock(["a", "b", "x"], samples=1, transport=mixed)
    assert r.offset_ms == pytest.approx(100, abs=5)
    assert any("اختلاف سرورها" in w for w in r.warnings) and not r.live_ok


def test_partial_failure_still_ok_but_single_server_blocks_live():
    r = sync_clock(["a", "b"], samples=1, transport=fake_transport(0, fail={"b"}))
    assert r.ok and len(r.failed) == 1 and not r.live_ok


def test_total_failure_blocks():
    r = sync_clock(["a", "b"], samples=1, transport=fake_transport(0, fail={"a", "b"}))
    assert not r.ok and not r.live_ok and r.warnings


def test_best_rtt_sample_chosen():
    n = {"i": 0}

    def t(host, timeout):
        n["i"] += 1
        true = time.time()
        rtt = 0.4 if n["i"] == 1 else 0.02       # نمونه‌ی اول کند و نامتقارن
        return true, true + 0.35, true + 0.35, true + rtt
    r = sync_clock(["a"], samples=2, transport=t)
    assert r.servers[0].rtt_ms < 100


def test_tehran_format_and_parse():
    now = datetime(2026, 12, 29, 8, 0, 0, tzinfo=TZ).timestamp() * 1000
    t = parse_send_time("08:44:59.900", now)
    assert format_tehran(t) == "2026-12-29 08:44:59.900"
    assert t - now == pytest.approx((44 * 60 + 59.9) * 1000, abs=1)
    assert datetime.fromtimestamp(t / 1000, TZ).utcoffset().total_seconds() == 3.5 * 3600


def test_past_time_rejected():
    now = datetime(2026, 12, 29, 9, 0, 0, tzinfo=TZ).timestamp() * 1000
    with pytest.raises(ValidationError):
        parse_send_time("08:44:59.900", now)
    with pytest.raises(ValidationError):
        parse_send_time("09:00:00.000", now)       # دقیقاً حالا هم «گذشته» است
