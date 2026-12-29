"""اندازه‌گیری اختلاف ساعت سیستم با چند سرور NTP (SNTP، بدون وابستگی خارجی).

تعریف: offset_ms = ساعت سیستم − ساعت واقعی. اگر مثبت باشد ساعت سیستم جلوست.
"""
from __future__ import annotations

import socket
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable

from .constants import (
    NTP_MAX_SPREAD_MS, NTP_MIN_SERVERS_LIVE, NTP_SAMPLES, NTP_SERVERS, NTP_TIMEOUT_S,
)

_NTP_UNIX_DELTA = 2208988800
# transport(host, timeout) -> (t0, t1, t2, t3) به ثانیه‌ی unix
Transport = Callable[[str, float], tuple[float, float, float, float]]


def _ts(b: bytes) -> float:
    sec = int.from_bytes(b[:4], "big")
    frac = int.from_bytes(b[4:8], "big")
    return sec - _NTP_UNIX_DELTA + frac / 2**32


def udp_transport(host: str, timeout: float, port: int = 123) -> tuple[float, float, float, float]:
    addr = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_DGRAM)[0][4]
    packet = bytearray(48)
    packet[0] = 0x1B  # LI=0, VN=3, Mode=3 (client)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(timeout)
        t0 = time.time()
        s.sendto(bytes(packet), addr)
        data, _ = s.recvfrom(512)
        t3 = time.time()
    if len(data) < 48:
        raise ValueError("پاسخ NTP کوتاه است")
    if (data[0] & 7) not in (4, 5) or data[1] == 0:
        raise ValueError("پاسخ NTP نامعتبر (یا kiss-of-death)")
    return t0, _ts(data[32:40]), _ts(data[40:48]), t3


@dataclass
class ServerResult:
    host: str
    offset_ms: float
    rtt_ms: float


@dataclass
class SyncResult:
    ok: bool
    offset_ms: float = 0.0                     # ساعت سیستم − ساعت واقعی
    spread_ms: float = 0.0
    servers: list[ServerResult] = field(default_factory=list)
    failed: list[tuple[str, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    synced_at_sys_ms: float = 0.0

    @property
    def live_ok(self) -> bool:
        """آیا برای ارسال واقعی قابل‌اعتماد است؟"""
        return (self.ok and len(self.servers) >= NTP_MIN_SERVERS_LIVE
                and self.spread_ms <= NTP_MAX_SPREAD_MS)

    def true_now_ms(self) -> float:
        return time.time() * 1000.0 - self.offset_ms

    def to_dict(self) -> dict:
        return {
            "ok": self.ok, "live_ok": self.live_ok, "offset_ms": round(self.offset_ms, 3),
            "spread_ms": round(self.spread_ms, 3),
            "servers": [{"host": s.host, "offset_ms": round(s.offset_ms, 3), "rtt_ms": round(s.rtt_ms, 3)}
                        for s in self.servers],
            "failed": [{"host": h, "error": e} for h, e in self.failed],
            "warnings": self.warnings,
        }


def _query_server(host: str, samples: int, timeout: float, transport: Transport):
    """چند نمونه می‌گیرد و نمونه‌ای با کمترین رفت‌وبرگشت را برمی‌گرداند."""
    best = None
    last_err: Exception | None = None
    for i in range(samples):
        try:
            t0, t1, t2, t3 = transport(host, timeout)
        except Exception as e:  # noqa: BLE001 - هر خطای شبکه یعنی این نمونه ناموفق است
            last_err = e
            continue
        rtt = (t3 - t0) - (t2 - t1)
        if rtt < 0 or rtt > 2.0:
            continue
        theta = ((t1 - t0) + (t2 - t3)) / 2.0  # ساعت واقعی − ساعت محلی
        if best is None or rtt < best[1]:
            best = (theta, rtt)
        if i + 1 < samples:
            time.sleep(0.03)
    if best is None:
        raise last_err or RuntimeError("نمونه‌ی معتبر دریافت نشد")
    return ServerResult(host, -best[0] * 1000.0, best[1] * 1000.0)


def sync_clock(servers=NTP_SERVERS, samples: int = NTP_SAMPLES, timeout: float = NTP_TIMEOUT_S,
               transport: Transport = udp_transport) -> SyncResult:
    results: list[ServerResult] = []
    failed: list[tuple[str, str]] = []
    with ThreadPoolExecutor(max_workers=max(1, len(servers))) as ex:
        futs = {h: ex.submit(_query_server, h, samples, timeout, transport) for h in servers}
        for host, fut in futs.items():
            try:
                results.append(fut.result())
            except Exception as e:  # noqa: BLE001
                failed.append((host, str(e) or e.__class__.__name__))
    now = time.time() * 1000.0
    if not results:
        return SyncResult(ok=False, failed=failed, synced_at_sys_ms=now,
                          warnings=["هیچ سرور NTP پاسخ نداد؛ ارسال واقعی ممکن نیست."])
    offsets = [r.offset_ms for r in results]
    offset = statistics.median(offsets)
    spread = max(offsets) - min(offsets)
    warnings: list[str] = []
    if len(results) < NTP_MIN_SERVERS_LIVE:
        warnings.append("فقط یک سرور NTP پاسخ داد؛ برای ارسال واقعی حداقل دو سرور لازم است.")
    if spread > NTP_MAX_SPREAD_MS:
        warnings.append(f"اختلاف سرورهای NTP زیاد است ({spread:.0f} میلی‌ثانیه)؛ همگام‌سازی قابل‌اعتماد نیست.")
    if abs(offset) > 60_000:
        warnings.append("ساعت سیستم بیش از یک دقیقه اشتباه است؛ ابتدا ساعت ویندوز را درست کنید.")
    return SyncResult(ok=True, offset_ms=offset, spread_ms=spread, servers=results, failed=failed,
                      warnings=warnings, synced_at_sys_ms=now)
