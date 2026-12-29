"""پروتکل SNTP واقعی روی UDP محلی: بسته‌ی درخواست و تجزیه‌ی پاسخ."""
import socket
import threading
import time
from functools import partial

from sarkhati.ntp import sync_clock, udp_transport

DELTA = 2208988800


def ntp_bytes(unix: float) -> bytes:
    n = unix + DELTA
    return int(n).to_bytes(4, "big") + int((n % 1) * 2**32).to_bytes(4, "big")


def run_server(skew_s: float, stop: threading.Event):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    s.settimeout(0.2)
    port = s.getsockname()[1]
    seen = {}

    def loop():
        while not stop.is_set():
            try:
                data, addr = s.recvfrom(512)
            except socket.timeout:
                continue
            seen["req"] = data
            now = time.time() + skew_s            # ساعت سرور = ساعت محلی + skew
            resp = bytearray(48)
            resp[0] = 0x24                         # LI=0 VN=4 Mode=4
            resp[1] = 2                            # stratum
            resp[32:40] = ntp_bytes(now)           # receive
            resp[40:48] = ntp_bytes(now)           # transmit
            s.sendto(bytes(resp), addr)
        s.close()
    t = threading.Thread(target=loop, daemon=True)
    t.start()
    return port, seen, t


def test_udp_roundtrip_measures_known_skew():
    stop = threading.Event()
    port, seen, t = run_server(skew_s=0.300, stop=stop)     # سرور ۳۰۰ms جلوتر → سیستم ۳۰۰ms عقب
    try:
        r = sync_clock(["127.0.0.1", "127.0.0.1"], samples=3, transport=partial_port(port))
    finally:
        stop.set(); t.join()
    assert len(seen["req"]) == 48 and seen["req"][0] == 0x1B
    assert r.ok and abs(r.offset_ms - (-300)) < 15, r.offset_ms


def partial_port(port):
    return lambda host, timeout: udp_transport(host, timeout, port=port)
