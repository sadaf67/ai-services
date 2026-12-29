"""لاگ ساخت‌یافته (JSONL) با ماسک‌کردن همه‌ی مقادیر محرمانه."""
from __future__ import annotations

import json
import logging
import re
import threading
import time
from pathlib import Path

from .clock import format_tehran

MASK = "***"
_SECRET_KEYS = re.compile(
    r"(access_?token|refresh_?token|id_?token|token|password|passwd|pwd|otp|secret|authorization|"
    r"cookie|set-cookie|xsrf[-_]?token|csrf[-_]?token|verification_?code|sms_?code|activation_?code|captcha)",
    re.I)
_JWT = re.compile(r"eyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]*")
_BEARER = re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{8,}")
_KV = re.compile(
    r"(?i)([\"']?(?:access_?token|refresh_?token|id_?token|token|password|passwd|pwd|otp|secret|"
    r"authorization|cookie|set-cookie|xsrf[-_]?token|csrf[-_]?token|verification_?code|sms_?code|"
    r"activation_?code|captcha)[\"']?\s*[:=]\s*)(\"[^\"]*\"|'[^']*'|[^\s,;&}\]]+)")
_LONG_OPAQUE = re.compile(r"\b[A-Za-z0-9_\-+/=]{40,}\b")


def mask_text(text: str) -> str:
    if not text:
        return text
    text = _JWT.sub(MASK, text)
    text = _BEARER.sub(lambda m: f"{m.group(1)} {MASK}", text)
    text = _KV.sub(lambda m: f'{m.group(1)}"{MASK}"', text)
    return _LONG_OPAQUE.sub(MASK, text)


def mask_obj(obj):
    if isinstance(obj, dict):
        return {k: (MASK if _SECRET_KEYS.search(str(k)) else mask_obj(v)) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [mask_obj(v) for v in obj]
    if isinstance(obj, str):
        return mask_text(obj)
    return obj


class MaskingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = mask_text(str(record.getMessage()))
        record.args = ()
        return True


def setup_console_logging(level=logging.INFO) -> logging.Logger:
    log = logging.getLogger("sarkhati")
    if not log.handlers:
        h = logging.StreamHandler()
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S"))
        h.addFilter(MaskingFilter())
        log.addHandler(h)
    log.setLevel(level)
    return log


class RunLogger:
    """هر اجرا یک فایل JSONL؛ هر خط یک رویداد."""

    def __init__(self, log_dir: str | Path, mode: str):
        self.dir = Path(log_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        self.path = self.dir / f"run_{stamp}_{mode}.jsonl"
        self._lock = threading.Lock()
        self._n = 0

    def write(self, type_: str, **data) -> None:
        now = time.time() * 1000.0
        rec = {"type": type_, "logged_at": format_tehran(now, 3), **mask_obj(data)}
        line = json.dumps(rec, ensure_ascii=False)
        with self._lock:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
            self._n += 1
