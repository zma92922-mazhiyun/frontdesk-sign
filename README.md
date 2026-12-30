# FrontDesk Sign

A front-desk kiosk that turns a Deaf visitor's ASL into a clear English
request ticket staff can act on, and shows their typed reply back in
large text. Built for the Sign-Speak IRIS 5 hackathon.

## How it works

1. The visitor signs to the camera.
2. The clip goes to the Sign-Speak API (`POST /v1/sign/translations`,
   model `iris.5.glance` by default) and comes back as English text.
3. The app categorizes the request (urgent help / appointment / pickup /
   directions / billing / general), flags urgent requests, and shows it
   as a large-type ticket.
4. Staff type a reply, shown back to the visitor in large text.

The app itself does not store video.

## Run it

```sh
python3 app.py            # demo mode, no key needed
SIGN_SPEAK_API_KEY=... python3 app.py   # live IRIS 5 translation
python3 -m unittest      # tests
```

No dependencies beyond Python 3. `GET /health` reports whether live
mode is configured. Without a key, the "Try the ticket flow (demo)"
button exercises the full ticket UI with sample text, clearly labelled
as demo — it does not translate signing.

## API use

Live-verified 2026-12-30 against the official v1 API: the recorded clip is
sent as base64 `input.data` with `mime_type` to
`POST https://api.sign-speak.com/v1/sign/translations` (model
`iris.5.glance`, `X-api-key` header, key server-side only), then the 202 job
is polled at `GET /v1/sign/translations/{id}` until `completed`. A synthetic
avatar clip generated with the Sign-Speak generation API ("Hello, I have an
appointment with the doctor today.") round-tripped through IRIS 5 and produced
an Appointment ticket. The demo video uses that synthetic avatar — no real
person's signing is shown.
