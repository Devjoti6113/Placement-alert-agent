# Placement Alert Agent

Send a placement notice on WhatsApp. The agent reads it, decides if it matters, and rings your phone to tell you.

This is a clean demo of the alert part of a private system that watches a college placement portal. The portal login code is not in this repo. Built with Claude Code.

## How it works

1. A notice comes in as a WhatsApp message, a PDF, or text on the web page.
2. An AI model pulls out the company, what to do, the deadline and the place.
3. The phone rings if any of these is true:
   - your roll number is in the notice
   - there is a form to fill
   - you must act within 24 hours
4. Anything else gets a short reply and no call.

The roll number check is plain code, not AI, so the model cannot get it wrong. If the AI is down or no key is set, simple rules take over.

## Set up

You need Twilio, Vercel and a Gemini API key.

1. **Vercel:** import this repo and deploy it. Note the web address.
2. **Vercel settings, Environment Variables:** add these, then redeploy.

| Name | Value |
| --- | --- |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` | From the Twilio Console |
| `TWILIO_FROM` | Your Twilio voice number |
| `MY_PHONE` | The phone to ring, such as `+91...`. Verify it in Twilio on a trial account |
| `MY_ROLL` | Your roll number |
| `GEMINI_API_KEY` | From Google AI Studio. Or set `ANTHROPIC_API_KEY` |
| `DEMO_PASSCODE` | A long passcode for the web page |
| `PUBLIC_URL` | Your Vercel address, with no slash at the end |
| `ALLOWED_SENDERS` | Optional. Other numbers that may text the agent, split by commas |
| `MAX_CALLS_PER_HOUR` | Optional. Default 10 |

3. **Twilio WhatsApp Sandbox:** send the join code from your phone. Set "When a message comes in" to `PUBLIC_URL/api/whatsapp` with method POST.
4. Text the sandbox number: `Acme is hiring. Fill the Google Form by 8 PM today.`

## Safety

- Keys live only in environment variables.
- It can only ring the number in `MY_PHONE`.
- WhatsApp requests must carry a valid Twilio signature and come from an allowed number.
- The web page needs a passcode, and calls per hour are limited.
- Notice text is treated as data. The AI can only fill fixed fields.
- Notices go to the AI provider, so do not send anything private.

## Run the tests

```
pip install -r requirements.txt pytest
python -m pytest
```
