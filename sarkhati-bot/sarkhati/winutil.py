"""تنظیم دقت تایمر ویندوز (روی سیستم‌عامل‌های دیگر بی‌اثر است)."""
from __future__ import annotations

import sys
from contextlib import contextmanager


@contextmanager
def high_resolution_timer(period_ms: int = 1):
    """timeBeginPeriod/timeEndPeriod؛ تایمر ویندوز را از ~15.6ms به ~1ms می‌رساند."""
    started = False
    if sys.platform == "win32":
        try:
            import ctypes
            started = ctypes.windll.winmm.timeBeginPeriod(period_ms) == 0
        except Exception:  # noqa: BLE001
            started = False
    try:
        yield started
    finally:
        if started:
            import ctypes
            ctypes.windll.winmm.timeEndPeriod(period_ms)
