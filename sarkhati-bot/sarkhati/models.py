"""ورودی‌های سفارش و اعتبارسنجی. هیچ ورودی نامعتبری به مرحله‌ی اجرا نمی‌رسد."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, asdict

from .constants import (
    MAX_INTERVAL_MS, MAX_LEAD_MS, MAX_REQUESTS, MIN_INTERVAL_MS,
)

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_INVISIBLE = dict.fromkeys(map(ord, "\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"))
_TIME_RE = re.compile(r"^(\d{1,2}):(\d{2}):(\d{2})\.(\d{3})$")


class ValidationError(Exception):
    def __init__(self, errors: list[str] | str):
        self.errors = [errors] if isinstance(errors, str) else list(errors)
        super().__init__("؛ ".join(self.errors))


def normalize_text(value) -> str:
    s = "" if value is None else str(value)
    s = s.translate(_DIGITS).translate(_INVISIBLE).strip()
    return s.replace("ي", "ی").replace("ك", "ک")


def _parse_int(raw, name: str, errors: list[str], lo: int, hi: int | None = None) -> int | None:
    s = normalize_text(raw).replace(",", "").replace("٬", "").replace(" ", "")
    if not re.fullmatch(r"\d{1,15}", s):
        errors.append(f"{name} باید عدد صحیح مثبت باشد.")
        return None
    v = int(s)
    if v < lo:
        errors.append(f"{name} نباید کمتر از {lo} باشد.")
        return None
    if hi is not None and v > hi:
        errors.append(f"{name} نباید بیشتر از {hi} باشد.")
        return None
    return v


def parse_clock_text(text: str) -> tuple[int, int, int, int] | None:
    """«HH:MM:SS.mmm» را به (ساعت، دقیقه، ثانیه، میلی‌ثانیه) تبدیل می‌کند."""
    m = _TIME_RE.match(normalize_text(text))
    if not m:
        return None
    h, mi, s, ms = (int(x) for x in m.groups())
    if h > 23 or mi > 59 or s > 59:
        return None
    return h, mi, s, ms


@dataclass(frozen=True)
class OrderParams:
    symbol: str
    side: str            # "buy" | "sell"
    price: int
    quantity: int
    send_time: str       # HH:MM:SS.mmm به وقت تهران
    count: int = 1
    interval_ms: int = MIN_INTERVAL_MS
    lead_ms: int = 0
    live: bool = False

    @property
    def side_fa(self) -> str:
        return "خرید" if self.side == "buy" else "فروش"

    def fingerprint(self) -> str:
        """اثر انگشت پارامترها؛ تأیید حالت واقعی به همین مقدار وابسته است."""
        payload = json.dumps(asdict(self), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(payload.encode()).hexdigest()[:16]

    @staticmethod
    def from_form(form: dict, live: bool = False) -> "OrderParams":
        errors: list[str] = []
        symbol = normalize_text(form.get("symbol"))
        if not symbol or len(symbol) > 40:
            errors.append("نماد را وارد کنید (حداکثر ۴۰ نویسه).")
        side = normalize_text(form.get("side")).lower()
        side = {"خرید": "buy", "buy": "buy", "فروش": "sell", "sell": "sell"}.get(side, "")
        if not side:
            errors.append("نوع سفارش باید «خرید» یا «فروش» باشد.")
        price = _parse_int(form.get("price"), "قیمت", errors, 1)
        quantity = _parse_int(form.get("quantity"), "تعداد سهم", errors, 1)
        send_time = normalize_text(form.get("send_time"))
        if parse_clock_text(send_time) is None:
            errors.append("ساعت ارسال باید به شکل HH:MM:SS.mmm باشد؛ مثلاً 08:44:59.900")
        count = _parse_int(form.get("count", 1), "تعداد درخواست", errors, 1, MAX_REQUESTS)
        interval = MIN_INTERVAL_MS
        if count is not None and count > 1:
            v = _parse_int(form.get("interval_ms", MIN_INTERVAL_MS), "فاصله‌ی درخواست‌ها", errors,
                           MIN_INTERVAL_MS, MAX_INTERVAL_MS)
            interval = v if v is not None else MIN_INTERVAL_MS
        lead_raw = normalize_text(form.get("lead_ms", 0)) or "0"
        lead = _parse_int(lead_raw, "جلو انداختن", errors, 0, MAX_LEAD_MS)
        if errors:
            raise ValidationError(errors)
        return OrderParams(symbol, side, price, quantity, send_time, count, interval, lead or 0, bool(live))
