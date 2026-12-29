import asyncio
import os
import sys
from pathlib import Path

import pytest
import pytest_asyncio

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sarkhati.engine import RunSession  # noqa: E402
from sarkhati.ntp import SyncResult, ServerResult  # noqa: E402
from sarkhati.sim.server import SimServer, sim_profile  # noqa: E402


def chromium_path() -> str | None:
    env = os.environ.get("SARKHATI_CHROMIUM_PATH")
    if env:
        return env
    for p in Path("/opt/pw-browsers").glob("chromium-*/chrome-linux64/chrome"):
        return str(p)
    return None


def fake_clock(offset_ms=0.0, servers=2, spread=1.0):
    async def provider():
        import time
        return SyncResult(ok=servers > 0, offset_ms=offset_ms, spread_ms=spread,
                          servers=[ServerResult(f"fake{i}", offset_ms, 5.0) for i in range(servers)],
                          synced_at_sys_ms=time.time() * 1000.0)
    return provider


@pytest_asyncio.fixture
async def sim():
    s = await SimServer().start()
    yield s
    await s.stop()


@pytest_asyncio.fixture
async def make_session(sim, tmp_path):
    sessions = []

    async def _make(offset_ms=0.0, servers=2, **kw):
        sess = RunSession(sim_profile(sim.base_url), log_dir=tmp_path / "logs", headless=True,
                          executable_path=chromium_path(), extra_launch_args=["--no-sandbox"],
                          clock_provider=fake_clock(offset_ms, servers), **kw)
        await sess.open_browser()
        await sess.sync_clock()
        sessions.append(sess)
        return sess
    yield _make
    for s in sessions:
        await s.close()
