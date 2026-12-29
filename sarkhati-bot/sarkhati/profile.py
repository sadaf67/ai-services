"""پروفایل پنل: آدرس‌ها و selectorها. هیچ مقداری از پنل واقعی در کد حدس زده نشده است.

کاربر/توسعه‌دهنده مقادیر را از DevTools پنل پر می‌کند (راهنما: PANEL_NEEDS.md).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


class ProfileError(Exception):
    pass


@dataclass
class PanelProfile:
    name: str = ""
    login_url: str = ""
    order_page_url: str = ""
    # selectorهای CSS
    symbol_input: str = ""
    symbol_suggestion: str = ""     # اختیاری: آیتم پیشنهاد بعد از تایپ نماد
    side_buy: str = ""
    side_sell: str = ""
    price_input: str = ""
    quantity_input: str = ""
    submit_button: str = ""
    confirm_button: str = ""        # اختیاری: دکمه‌ی تأیید مرحله‌ی دوم
    # تشخیص درخواست سفارش و نتیجه
    order_request_url_contains: str = ""
    rejection_json_paths: list = field(default_factory=list)   # [{"path": "a.b", "bad_values": [false]}]
    rejection_body_contains: list = field(default_factory=list)
    logged_out_url_contains: list = field(default_factory=list)
    logged_out_selector: str = ""
    show_stop_overlay: bool = True

    REQUIRED_FOR_LIVE = (
        "order_page_url", "symbol_input", "side_buy", "side_sell", "price_input",
        "quantity_input", "submit_button", "order_request_url_contains",
    )

    def missing_for_live(self) -> list[str]:
        return [k for k in self.REQUIRED_FOR_LIVE if not getattr(self, k)]

    def missing_for_dry(self) -> list[str]:
        return [k for k in ("symbol_input", "side_buy", "side_sell", "price_input",
                            "quantity_input", "submit_button") if not getattr(self, k)]

    @property
    def start_url(self) -> str:
        return self.login_url or self.order_page_url or "about:blank"

    @staticmethod
    def load(path: str | Path) -> "PanelProfile":
        p = Path(path)
        if not p.exists():
            raise ProfileError(f"فایل پروفایل پیدا نشد: {p}. از panel_profile.example.json کپی بگیرید.")
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise ProfileError(f"فایل پروفایل JSON معتبر نیست: {e}") from e
        known = set(PanelProfile.__dataclass_fields__)
        unknown = [k for k in raw if k not in known and not k.startswith("_")]
        if unknown:
            raise ProfileError(f"کلیدهای ناشناخته در پروفایل: {', '.join(unknown)}")
        return PanelProfile(**{k: v for k, v in raw.items() if k in known})

    def rejection_config(self) -> dict:
        return {"json_paths": self.rejection_json_paths, "body_contains": self.rejection_body_contains}

    def logged_out_config(self) -> dict:
        return {"url_contains": self.logged_out_url_contains, "selector": self.logged_out_selector}
