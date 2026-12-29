import pytest
import pytest_asyncio
from aiohttp.test_utils import TestClient, TestServer

from sarkhati.engine import RunSession
from sarkhati.server import make_control_app
from sarkhati.sim.server import sim_profile
from sarkhati.constants import LIVE_CONFIRM_WORD
from conftest import fake_clock

TOKEN = "t0k3n"
FORM = dict(symbol="x", side="buy", price="1000", quantity="5", send_time="23:59:59.000", count="1")


class Probe(RunSession):
    started = None

    async def start(self, params, **kw):
        Probe.started = params


@pytest_asyncio.fixture
async def client():
    sess = Probe(sim_profile("http://127.0.0.1:1"), clock_provider=fake_clock())
    await sess.sync_clock()
    server = TestServer(make_control_app(sess, token=TOKEN, port=8765), host="127.0.0.1", port=8765)
    c = TestClient(server)
    await c.start_server()
    Probe.started = None
    yield c
    await c.close()


H = {"X-Sarkhati-Token": TOKEN}


async def test_requires_token(client):
    r = await client.post("/api/start", json={"form": FORM}, headers={})
    assert r.status == 403 and Probe.started is None
    r = await client.post("/api/stop", headers={"X-Sarkhati-Token": "bad"})
    assert r.status == 403


async def test_foreign_origin_rejected(client):
    r = await client.post("/api/start", json={"form": FORM}, headers={**H, "Origin": "https://evil.example"})
    assert r.status == 403 and Probe.started is None


async def test_foreign_host_rejected(client):
    r = await client.get("/api/state", headers={**H, "Host": "evil.example"})
    assert r.status == 403


async def test_live_needs_confirm_word_and_fingerprint(client):
    r = await client.post("/api/preview", json={"form": FORM, "live": True}, headers=H)
    assert r.status == 200
    fp = (await r.json())["fingerprint"]
    for body in ({"form": FORM, "live": True},
                 {"form": FORM, "live": True, "fingerprint": fp, "confirm": "yes"},
                 {"form": FORM, "live": True, "fingerprint": "deadbeef", "confirm": LIVE_CONFIRM_WORD},
                 {"form": {**FORM, "price": "1001"}, "live": True, "fingerprint": fp, "confirm": LIVE_CONFIRM_WORD}):
        r = await client.post("/api/start", json=body, headers=H)
        assert r.status == 400, body
        assert Probe.started is None
    r = await client.post("/api/start", json={"form": FORM, "live": True, "fingerprint": fp, "confirm": LIVE_CONFIRM_WORD}, headers=H)
    assert r.status == 200 and Probe.started.live is True


async def test_dry_run_default_needs_no_confirm(client):
    r = await client.post("/api/start", json={"form": FORM}, headers=H)
    assert r.status == 200 and Probe.started.live is False


async def test_invalid_input_rejected_with_messages(client):
    r = await client.post("/api/start", json={"form": {**FORM, "count": "50"}}, headers=H)
    assert r.status == 400 and (await r.json())["errors"] and Probe.started is None
