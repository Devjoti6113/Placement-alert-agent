import json
import sys
from pathlib import Path

import pytest
from twilio.request_validator import RequestValidator

sys.path.insert(0, str(Path(__file__).parent.parent))
import app as web
import brain
import phone

URL = "https://demo.example/api/whatsapp"


@pytest.fixture
def calls(monkeypatch):
    for key in ("GEMINI_API_KEY", "ANTHROPIC_API_KEY", "ALLOWED_SENDERS"):
        monkeypatch.delenv(key, raising=False)
    for key, value in {"MY_PHONE": "+910000000001", "MY_ROLL": "00XX00001", "DEMO_PASSCODE": "pass", "PUBLIC_URL": "https://demo.example", "TWILIO_AUTH_TOKEN": "token", "TWILIO_ACCOUNT_SID": "sid", "TWILIO_FROM": "+10000000000"}.items():
        monkeypatch.setenv(key, value)
    made = []
    monkeypatch.setattr(phone, "ring", made.append)
    return made


def text_in(body, sender="whatsapp:+910000000001", signed=True, **extra):
    form = {"From": sender, "Body": body, **extra}
    signature = RequestValidator("token").compute_signature(URL, form) if signed else "bad"
    return web.app.test_client().post("/api/whatsapp", data=form, headers={"X-Twilio-Signature": signature})


def test_roll_number_rings(calls):
    assert b"Calling you now" in text_in("Shortlist: 00XX00001, 00XX00002").data
    assert "your roll number" in calls[0]


def test_other_roll_numbers_do_not_ring(calls):
    text_in("Shortlist: 00XX00002, 100XX00001, 00XX000012")
    assert calls == []


def test_form_and_urgent_test_ring(calls):
    text_in("Fill the Google Form by 8 PM")
    text_in("The online test starts in 1 hour")
    assert len(calls) == 2


def test_unrelated_message_does_not_ring(calls):
    assert b"No call needed" in text_in("The canteen menu changes tomorrow").data
    assert calls == []


def test_unsigned_request_is_refused(calls):
    assert text_in("Fill the Google Form", signed=False).status_code == 403
    assert calls == []


def test_stranger_cannot_ring_the_phone(calls):
    assert b"private demo" in text_in("Fill the Google Form", sender="whatsapp:+910000000009").data
    assert calls == []


def test_page_needs_passcode(calls):
    client = web.app.test_client()
    body = {"text": "Fill the Google Form", "call": True}
    assert client.post("/api/notice", json=body).status_code == 401
    assert client.post("/api/notice", json={**body, "passcode": "pass"}).get_json()["called"] is True
    assert client.post("/api/notice", json={**body, "passcode": "pass", "call": False}).get_json()["called"] is False
    assert len(calls) == 1


def test_no_passcode_set_means_locked(calls, monkeypatch):
    monkeypatch.setenv("DEMO_PASSCODE", "")
    assert web.app.test_client().post("/api/notice", json={"text": "x", "passcode": ""}).status_code == 401


def test_ai_answer_is_used(calls, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    answer = {"company": "Acme", "kind": "interview", "action": "Report to Room 5", "when": "3 PM", "where": "Room 5", "summary": "Interview today.", "needs_action_soon": True}
    monkeypatch.setattr(brain, "ask_gemini", lambda p, k: "```json\n" + json.dumps(answer) + "\n```")
    result = brain.decide("Acme interviews at 3 PM", "")
    assert result["ring"] and result["reader"] == "gemini"
    assert "Acme" in brain.spoken(result)


def test_bad_ai_answer_falls_back(calls, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(brain, "ask_gemini", lambda p, k: "sorry")
    assert brain.decide("Fill the Google Form", "")["reader"] == "rules"


def test_files_only_come_from_twilio(calls):
    assert web.pdf_text("https://evil.example/a.pdf") == ""
    assert web.pdf_text("http://api.twilio.com/a.pdf") == ""


def test_failed_call_is_reported(calls, monkeypatch):
    def limit(message):
        raise phone.CallLimit
    monkeypatch.setattr(phone, "ring", limit)
    reply = text_in("Fill the Google Form").data
    assert b"Call limit" in reply and b"Calling you now" not in reply


def test_call_text_and_limit(calls, monkeypatch):
    monkeypatch.undo()
    for key, value in {"TWILIO_ACCOUNT_SID": "s", "TWILIO_AUTH_TOKEN": "t", "TWILIO_FROM": "+1", "MY_PHONE": "+91", "MAX_CALLS_PER_HOUR": "2"}.items():
        monkeypatch.setenv(key, value)
    class Calls:
        past, made = [], []
        def list(self, **k): return self.past
        def create(self, **k):
            self.made.append(k)
            return type("C", (), {"sid": "x"})
    class Fake: calls = Calls()
    monkeypatch.setattr(phone, "client", lambda: Fake)
    phone.ring("A & B <test>")
    assert "A &amp; B &lt;test&gt;" in Calls.made[0]["twiml"]
    Calls.past = [1, 2]
    with pytest.raises(phone.CallLimit):
        phone.ring("x")
