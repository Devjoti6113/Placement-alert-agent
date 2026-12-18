import hmac
import io
import os
import re
from urllib.parse import urlparse

import requests
from flask import Flask, Response, jsonify, render_template, request
from pypdf import PdfReader
from twilio.base.exceptions import TwilioException
from twilio.request_validator import RequestValidator
from twilio.twiml.messaging_response import MessagingResponse

import phone
from brain import decide, spoken, written

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
MAX_FILE = 5 * 1024 * 1024


def digits(number):
    return re.sub(r"\D", "", number or "")


def allowed_senders():
    listed = os.environ.get("ALLOWED_SENDERS", "").split(",")
    return {digits(n) for n in [*listed, os.environ.get("MY_PHONE", "")] if digits(n)}


def handle(text, want_call=True):
    result = decide(text, os.environ.get("MY_ROLL", ""))
    result["called"] = False
    result["note"] = ""
    if result["ring"] and want_call:
        try:
            phone.ring(spoken(result))
            result["called"] = True
        except phone.CallLimit:
            result["note"] = "Call limit reached for this hour."
        except (TwilioException, KeyError, requests.RequestException) as error:
            print(f"call failed: {type(error).__name__}")
            result["note"] = "The call could not be placed. Check the Twilio settings."
    return result


def pdf_text(url):
    if urlparse(url).scheme != "https" or urlparse(url).hostname != "api.twilio.com":
        return ""
    login = (os.environ["TWILIO_ACCOUNT_SID"], os.environ["TWILIO_AUTH_TOKEN"])
    with requests.get(url, auth=login, timeout=5, stream=True) as reply:
        reply.raise_for_status()
        data = b""
        for chunk in reply.iter_content(65536):
            data += chunk
            if len(data) > MAX_FILE:
                return ""
    return "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages[:20])


@app.get("/")
def home():
    return render_template("index.html")


@app.post("/api/notice")
def notice():
    body = request.get_json(silent=True) or {}
    secret = os.environ.get("DEMO_PASSCODE", "")
    if not secret or not hmac.compare_digest(str(body.get("passcode", "")).encode(), secret.encode()):
        return jsonify(error="Wrong passcode."), 401
    text = str(body.get("text", "")).strip()
    if not text:
        return jsonify(error="Type a notice first."), 400
    return jsonify(handle(text, body.get("call") is True))


@app.post("/api/whatsapp")
def whatsapp():
    base = os.environ.get("PUBLIC_URL", "").rstrip("/")
    checker = RequestValidator(os.environ.get("TWILIO_AUTH_TOKEN", ""))
    signature = request.headers.get("X-Twilio-Signature", "")
    if not base or not os.environ.get("TWILIO_AUTH_TOKEN") or not checker.validate(base + "/api/whatsapp", request.form, signature):
        return Response(status=403)
    reply = MessagingResponse()
    if digits(request.form.get("From")) not in allowed_senders():
        reply.message("This is a private demo.")
        return Response(str(reply), mimetype="application/xml")
    text = request.form.get("Body", "")
    if request.form.get("MediaContentType0") == "application/pdf":
        try:
            text += "\n" + pdf_text(request.form.get("MediaUrl0", ""))
        except Exception as error:
            print(f"pdf failed: {type(error).__name__}")
    if not text.strip():
        reply.message("Send me a placement notice as text or PDF.")
        return Response(str(reply), mimetype="application/xml")
    result = handle(text)
    message = written(result)
    if result["note"]:
        message = message.replace("*Calling you now*", "*Important notice*") + "\n" + result["note"]
    reply.message(message[:1500])
    return Response(str(reply), mimetype="application/xml")


if __name__ == "__main__":
    app.run(port=5000)
