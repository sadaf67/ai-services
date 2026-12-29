import json

from sarkhati.logger import MASK, RunLogger, mask_obj, mask_text

JWT = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abcDEF123_-xyz"


def test_jwt_and_bearer_masked():
    assert JWT not in mask_text(f"token is {JWT}")
    out = mask_text("Authorization: Bearer abcdef0123456789abcdef")
    assert "abcdef0123456789" not in out and MASK in out


def test_key_value_forms_masked():
    for s in ['{"access_token": "secretvalue123"}', "password=hunter2&x=1", "otp: 123456", "Cookie: sid=abc"]:
        out = mask_text(s)
        assert "secretvalue123" not in out and "hunter2" not in out and "123456" not in out and "sid=abc" not in out, out


def test_long_opaque_string_masked():
    assert "A" * 50 not in mask_text("id=" + "A" * 50)


def test_normal_text_untouched():
    s = '{"isSuccess": true, "message": "ثبت شد", "orderId": "SIM-1"}'
    assert mask_text(s) == s


def test_dict_masking_by_key():
    d = mask_obj({"Authorization": "Bearer x", "nested": {"xsrf-token": "t", "ok": 1}, "list": [{"password": "p"}]})
    assert d["Authorization"] == MASK and d["nested"]["xsrf-token"] == MASK and d["list"][0]["password"] == MASK
    assert d["nested"]["ok"] == 1


def test_logger_never_writes_secrets(tmp_path):
    lg = RunLogger(tmp_path, "dry")
    lg.write("response", body=json.dumps({"token": JWT, "msg": "ok"}), headers={"Authorization": "Bearer zzzzzzzzzz"},
             note=f"jwt {JWT}")
    text = lg.path.read_text(encoding="utf-8")
    assert JWT not in text and "zzzzzzzzzz" not in text and "ok" in text
