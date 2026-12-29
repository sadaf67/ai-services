"""کار با ساعت: وقت تهران، تبدیل «HH:MM:SS.mmm» به لحظه‌ی مطلق و فرمت‌کردن."""
from __future__ import annotations

import time
from datetime import datetime
from zoneinfo import ZoneInfo

from .constants import TEHRAN_TZ
from .models import ValidationError, parse_clock_text

TZ = ZoneInfo(TEHRAN_TZ)


def system_now_ms() -> float:
    return time.time() * 1000.0


def format_tehran(epoch_ms: float, digits: int = 3) -> str:
    """نمایش لحظه به وقت تهران با دقت میلی‌ثانیه (یا بیشتر با digits=6)."""
    sec = int(epoch_ms // 1000)
    frac_us = int(round((epoch_ms - sec * 1000) * 1000))
    if frac_us >= 1_000_000:
        sec, frac_us = sec + 1, frac_us - 1_000_000
    dt = datetime.fromtimestamp(sec, TZ)
    frac = f"{frac_us:06d}"[:digits]
    return f"{dt:%Y-%m-%d %H:%M:%S}.{frac}"


def parse_send_time(text: str, now_true_ms: float) -> float:
    """ساعت «HH:MM:SS.mmm» وقت تهران را در همان روز جاری به epoch میلی‌ثانیه تبدیل می‌کند.

    اگر ساعت گذشته باشد خطا می‌دهد (به روز بعد منتقل نمی‌کنیم تا اشتباهاً دیر ارسال نشود).
    """
    parts = parse_clock_text(text)
    if parts is None:
        raise ValidationError("ساعت ارسال باید به شکل HH:MM:SS.mmm باشد.")
    h, m, s, ms = parts
    now = datetime.fromtimestamp(now_true_ms / 1000.0, TZ)
    target = now.replace(hour=h, minute=m, second=s, microsecond=0)
    target_ms = target.timestamp() * 1000.0 + ms
    if target_ms <= now_true_ms:
        raise ValidationError("ساعت ارسال گذشته است. ساعتی در آینده‌ی همین روز (به وقت تهران) وارد کنید.")
    return target_ms
