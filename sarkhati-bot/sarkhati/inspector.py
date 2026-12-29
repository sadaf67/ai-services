"""کمک‌ابزار پر کردن پروفایل: المان‌های فرم صفحه‌ی فعلی را می‌خواند و selector پیشنهاد می‌دهد.

حریم خصوصی: فیلدهای password/hidden و «مقدار» هیچ فیلدی خوانده نمی‌شود؛ هدر و کوکی هرگز؛ بدنه‌ی پاسخ
درخواست‌های POST فقط ماسک‌شده و کوتاه ثبت می‌شود. پیش از فرستادن گزارش به کسی، خودتان آن را مرور کنید.
"""
from __future__ import annotations

import re

from .logger import mask_text

COLLECT_JS = """() => {
  const out = [];
  const sel = 'input,button,select,textarea,[role=button],[role=tab],[role=option],a[href]';
  for (const el of document.querySelectorAll(sel)) {
    const type = (el.getAttribute('type') || '').toLowerCase();
    if (type === 'password' || type === 'hidden') continue;
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    out.push({
      tag: el.tagName.toLowerCase(), type, id: el.id || '', name: el.getAttribute('name') || '',
      placeholder: el.getAttribute('placeholder') || '', aria: el.getAttribute('aria-label') || '',
      testid: el.getAttribute('data-testid') || el.getAttribute('data-test') || el.getAttribute('data-cy') || '',
      classes: (typeof el.className === 'string' ? el.className : '').split(/\\s+/).filter(Boolean).slice(0, 3),
      text: type === 'text' || el.tagName === 'INPUT' ? '' : (el.innerText || '').trim().replace(/\\s+/g, ' ').slice(0, 40),
      visible: r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none',
      disabled: !!el.disabled,
    });
  }
  return out;
}"""

_PLAIN = re.compile(r"^[A-Za-z][\w-]*$")
_RANDOMISH = re.compile(r"(\d{4,}|[0-9a-f]{8,}|^:r|^mui-|^react-|^rc[-_]|^headlessui|[A-Za-z]+_[a-z0-9]{5,}$)", re.I)
_CSS_ESC = re.compile(r'(["\\])')


def _q(v: str) -> str:
    return _CSS_ESC.sub(r"\\\1", v)


def suggest_selector(e: dict) -> tuple[str, str]:
    """(selector, quality) برمی‌گرداند. quality: good | weak | text-only(غیرقابل‌استفاده برای ارسال)."""
    tag = e["tag"]
    if e.get("testid"):
        return f'[data-testid="{_q(e["testid"])}"]', "good"
    i = e.get("id", "")
    if i and _PLAIN.match(i) and not _RANDOMISH.search(i):
        return f"#{i}", "good"
    if e.get("name"):
        return f'{tag}[name="{_q(e["name"])}"]', "good"
    if e.get("aria"):
        return f'{tag}[aria-label="{_q(e["aria"])}"]', "good"
    if e.get("placeholder"):
        return f'{tag}[placeholder="{_q(e["placeholder"])}"]', "good"
    cls = [c for c in e.get("classes", []) if _PLAIN.match(c) and not _RANDOMISH.search(c)]
    if cls:
        return tag + "".join("." + c for c in cls), "weak"
    if e.get("text"):
        return f'{tag}:has-text("{_q(e["text"])}")', "text-only"
    return tag, "weak"


async def collect_elements(page) -> list[dict]:
    raw = await page.evaluate(COLLECT_JS)
    rows = []
    for e in raw:
        if not e["visible"]:
            continue
        sel, quality = suggest_selector(e)
        try:
            n = await page.locator(sel).count()
        except Exception:  # noqa: BLE001
            n = -1
        rows.append({"tag": e["tag"], "type": e["type"], "text": e["text"], "placeholder": e["placeholder"],
                     "disabled": e["disabled"], "selector": sel, "quality": quality,
                     "matches": n, "usable_in_profile": quality != "text-only" and n == 1})
    return rows


class NetworkNotes:
    """فقط POST/PUT: روش، آدرس بدون query، وضعیت و بدنه‌ی ماسک‌شده‌ی کوتاه. بدون هدر و کوکی."""

    def __init__(self):
        self.items: list[dict] = []

    def attach(self, context) -> None:
        context.on("response", self._on_response)

    async def _on_response(self, resp) -> None:
        req = resp.request
        if req.method not in ("POST", "PUT"):
            return
        body = ""
        try:
            if "json" in (resp.headers.get("content-type", "")) or "text" in resp.headers.get("content-type", ""):
                body = (await resp.text())[:600]
        except Exception:  # noqa: BLE001
            pass
        self.items.append({"method": req.method, "url": resp.url.split("?")[0].split("#")[0],
                           "status": resp.status, "body": mask_text(body)})


def render_report(url: str, elements: list[dict], net: list[dict]) -> str:
    L = ["# گزارش بازرسی صفحه", "", f"آدرس صفحه (بدون query): `{url.split('?')[0]}`", "",
         "## المان‌های فرم", "", "| نوع | متن/placeholder | selector پیشنهادی | کیفیت | یکتا؟ |", "|---|---|---|---|---|"]
    for e in elements:
        label = (e["text"] or e["placeholder"] or "—").replace("|", "/")
        uniq = "✓" if e["matches"] == 1 else f"✗ ({e['matches']})"
        L.append(f"| {e['tag']}{'/' + e['type'] if e['type'] else ''} | {label} | `{e['selector']}` | {e['quality']} | {uniq} |")
    L += ["", "کیفیت text-only یعنی فقط با متن قابل‌انتخاب است و در زمان‌بند قابل‌استفاده نیست؛ یک ویژگی پایدارتر پیدا کنید.", ""]
    if net:
        L += ["## درخواست‌های POST/PUT دیده‌شده", ""]
        for n in net:
            L += [f"- `{n['method']} {n['url']}` ← **{n['status']}**", f"  - بدنه‌ی پاسخ (ماسک‌شده): `{n['body'] or '—'}`"]
    return "\n".join(L) + "\n"
