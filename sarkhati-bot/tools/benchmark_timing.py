"""معیار تحویل: خطای زمان‌بندی در N اجرای متوالی روی شبیه‌ساز محلی (بدون هیچ درخواست بیرونی).

اجرا:  python tools/benchmark_timing.py --runs 100 [--chromium-path ...]
دو خطا گزارش می‌شود: خطای لحظه‌ی کلیک (نسبت به ساعت همگام‌شده) و تأخیر رسیدن به شبیه‌ساز (loopback).
"""
from __future__ import annotations

import argparse
import asyncio
import statistics
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sarkhati.clock import format_tehran  # noqa: E402
from sarkhati.engine import RunSession  # noqa: E402
from sarkhati.models import OrderParams  # noqa: E402
from sarkhati.ntp import ServerResult, SyncResult  # noqa: E402
from sarkhati.sim.server import SimServer, sim_profile  # noqa: E402
import time  # noqa: E402


async def fake_clock():
    return SyncResult(ok=True, offset_ms=0.0, spread_ms=0.0, servers=[ServerResult("a", 0, 1), ServerResult("b", 0, 1)],
                      synced_at_sys_ms=time.time() * 1000)


def pct(v, q):
    v = sorted(v)
    return v[min(len(v) - 1, int(q * len(v)))]


async def main(args):
    sim = await SimServer().start()
    sess = RunSession(sim_profile(sim.base_url), log_dir=tempfile.mkdtemp(), headless=True,
                      executable_path=args.chromium_path, extra_launch_args=["--no-sandbox"], clock_provider=fake_clock)
    await sess.open_browser()
    await sess.sync_clock()
    click_err, arrive = [], []
    for i in range(args.runs):
        t = (sess.true_now_ms() // 1000 + 2) * 1000 + (i % 7) * 111      # هدف‌های متنوع روی ms
        p = OrderParams("شبیه", "buy", 1000, 10, format_tehran(t)[11:], 1, 300, 0, live=True)
        await sess.start(p, min_lead_s=1)
        await sess.wait_done(30)
        click_err.append(sess.summary["max_abs_error_ms"])
        arrive.append(sim.orders[-1]["arrival_ms"] - t)
    await sess.close(); await sim.stop()
    def rep(name, v):
        print(f"{name:34s} میانگین {statistics.fmean(v):7.3f}  میانه {statistics.median(v):7.3f}  "
              f"p95 {pct(v, .95):7.3f}  بیشینه {max(v):7.3f}  (ms)")
    print(f"تعداد اجرا: {args.runs}")
    rep("خطای لحظه‌ی کلیک |فعلی−هدف|", click_err)
    rep("رسیدن به شبیه‌ساز − هدف (loopback)", arrive)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=100)
    ap.add_argument("--chromium-path", default=None)
    asyncio.run(main(ap.parse_args()))
