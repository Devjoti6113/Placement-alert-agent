import os
from datetime import datetime, timedelta, timezone

from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse


class CallLimit(Exception):
    pass


def client():
    return Client(os.environ["TWILIO_ACCOUNT_SID"], os.environ["TWILIO_AUTH_TOKEN"])


def ring(message):
    twilio = client()
    to = os.environ["MY_PHONE"]
    limit = int(os.environ.get("MAX_CALLS_PER_HOUR", "10"))
    since = datetime.now(timezone.utc) - timedelta(hours=1)
    if len(twilio.calls.list(to=to, start_time_after=since, limit=limit)) >= limit:
        raise CallLimit
    voice = VoiceResponse()
    voice.pause(length=1)
    for _ in range(2):
        voice.say(message[:900], voice="Polly.Aditi", language="en-IN")
        voice.pause(length=1)
    return twilio.calls.create(to=to, from_=os.environ["TWILIO_FROM"], twiml=str(voice)).sid
