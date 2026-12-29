from sarkhati.inspector import NetworkNotes, collect_elements, render_report, suggest_selector
from conftest import chromium_path
from playwright.async_api import async_playwright


def el(**kw):
    base = dict(tag="input", type="", id="", name="", placeholder="", aria="", testid="", classes=[], text="")
    return {**base, **kw}


def test_selector_priority_and_quality():
    assert suggest_selector(el(testid="p", id="price")) == ('[data-testid="p"]', "good")
    assert suggest_selector(el(id="price")) == ("#price", "good")
    assert suggest_selector(el(id="input-8f3a2b9c1d", name="price"))[0] == 'input[name="price"]'   # id تصادفی رد می‌شود
    assert suggest_selector(el(id=":r1:", placeholder="قیمت"))[0] == 'input[placeholder="قیمت"]'
    assert suggest_selector(el(tag="button", text="ارسال", classes=["btn", "btn-primary"]))[1] == "weak"
    assert suggest_selector(el(tag="button", text="ارسال"))[1] == "text-only"


def test_report_masks_and_flags():
    r = render_report("https://x/y?token=abc", [{"tag": "button", "type": "", "text": "ارسال", "placeholder": "",
                      "disabled": False, "selector": "#submit", "quality": "good", "matches": 1, "usable_in_profile": True}],
                      [{"method": "POST", "url": "https://x/api/order", "status": 200, "body": '{"token": "***"}'}])
    assert "token=abc" not in r and "#submit" in r and "POST https://x/api/order" in r


async def test_collect_on_simulator_page(sim):
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=chromium_path(), args=["--no-sandbox"])
        page = await b.new_page()
        notes = NetworkNotes(); notes.attach(page.context)
        await page.goto(sim.base_url + "/order")
        els = await collect_elements(page)
        sels = {e["selector"] for e in els if e["usable_in_profile"]}
        assert {"#symbol", "#price", "#quantity", "#submit", "#side-buy", "#side-sell"} <= sels
        await page.click("#submit")
        await page.wait_for_function("document.getElementById('result').textContent.length>0")
        await b.close()
    assert notes.items and notes.items[0]["url"].endswith("/api/order")
    assert "shouldBeMasked" not in str(notes.items)
