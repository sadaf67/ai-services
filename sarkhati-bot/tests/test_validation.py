import pytest

from sarkhati.models import OrderParams, ValidationError, normalize_text

OK = dict(symbol="وبملت", side="buy", price="12330", quantity="4037", send_time="08:44:59.900",
          count="1", interval_ms="300", lead_ms="0")


def test_valid_and_persian_digits():
    p = OrderParams.from_form({**OK, "price": "۱۲٬۳۳۰", "quantity": "۴۰۳۷", "send_time": "۰۸:۴۴:۵۹.۹۰۰", "side": "خرید"})
    assert (p.price, p.quantity, p.side, p.send_time) == (12330, 4037, "buy", "08:44:59.900")
    assert p.live is False                      # پیش‌فرض آزمایشی


def test_arabic_letters_normalized():
    assert normalize_text("ويژه كار") == "ویژه کار"


@pytest.mark.parametrize("field,val", [
    ("symbol", ""), ("side", "hold"), ("price", "0"), ("price", "-5"), ("price", "12.5"), ("price", "abc"),
    ("quantity", "0"), ("send_time", "8:44"), ("send_time", "25:00:00.000"), ("send_time", "08:44:59"),
    ("count", "0"), ("count", "11"), ("count", "x"),
])
def test_invalid_fields(field, val):
    with pytest.raises(ValidationError):
        OrderParams.from_form({**OK, field: val})


def test_count_cap_is_ten():
    OrderParams.from_form({**OK, "count": "10", "interval_ms": "300"})
    with pytest.raises(ValidationError):
        OrderParams.from_form({**OK, "count": "11"})


def test_interval_minimum_only_when_multiple():
    with pytest.raises(ValidationError):
        OrderParams.from_form({**OK, "count": "2", "interval_ms": "299"})
    OrderParams.from_form({**OK, "count": "1", "interval_ms": "5"})        # تک‌درخواست: فاصله بی‌اثر
    OrderParams.from_form({**OK, "count": "2", "interval_ms": "300"})


def test_all_errors_reported_together():
    with pytest.raises(ValidationError) as e:
        OrderParams.from_form({**OK, "symbol": "", "price": "0", "count": "99"})
    assert len(e.value.errors) >= 3


def test_fingerprint_changes_with_params():
    a = OrderParams.from_form(OK)
    assert a.fingerprint() == OrderParams.from_form(OK).fingerprint()
    assert a.fingerprint() != OrderParams.from_form({**OK, "price": "12331"}).fingerprint()
