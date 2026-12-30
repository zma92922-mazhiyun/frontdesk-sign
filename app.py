#!/usr/bin/env python3
"""FrontDesk Sign — Sign-Speak IRIS 5 hackathon prototype.

A Deaf visitor signs to the camera; Sign-Speak's IRIS 5 translates the ASL
clip to English; this app turns the translation into a clear front-desk
ticket (category + large-type text) and shows staff's typed reply back.

Live mode needs SIGN_SPEAK_API_KEY in the environment (never commit it).
Without a key the app runs in clearly-labelled demo mode so the ticket
flow can be tested end to end; demo mode does NOT translate signing.

API shape (official v1 docs docs.sign-speak.com + live-verified 2026-12-30):
  POST https://api.sign-speak.com/v1/sign/translations
  X-api-key: $SIGN_SPEAK_API_KEY
  {"model":"iris.5.glance","input":{"url":...} or {"data":b64,"mime_type":...}}
  Returns 202 job; poll GET /v1/sign/translations/{id} until completed.
"""
import json
import os
import re
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

API_URL = "https://api.sign-speak.com/v1/sign/translations"
MODEL = os.environ.get("SIGN_SPEAK_MODEL", "iris.5.glance")

CATEGORIES = [
    ("Urgent help", r"\b(help|emergency|urgent|hurt|pain|sick|bleeding|dizzy|fell)\b"),
    ("Appointment", r"\b(appointment|doctor|check.?in|scheduled|visit|see|meet)\b"),
    ("Pickup", r"\b(pick ?up|package|prescription|medicine|order|collect)\b"),
    ("Directions", r"\b(where|bathroom|restroom|room|floor|elevator|exit)\b"),
    ("Billing", r"\b(pay|bill|insurance|cost|price|charge)\b"),
]


def categorize(text):
    low = text.lower()
    for name, pattern in CATEGORIES:
        if re.search(pattern, low):
            return name
    return "General request"


def make_ticket(text, source):
    text = " ".join(text.split()).strip()
    if not text:
        raise ValueError("empty translation")
    return {
        "category": categorize(text),
        "text": text,
        "source": source,  # "iris.5.glance" live, or "demo" — never hidden
        "priority": "high" if categorize(text) == "Urgent help" else "normal",
    }


def build_request(inp):
    return {"model": MODEL, "input": inp}


def _api(method, url, api_key, body=None):
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"X-api-key": api_key, "Content-Type": "application/json"},
        method=method,
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode())


def translate_live(inp, api_key, poll_seconds=150):
    job = _api("POST", API_URL, api_key, build_request(inp))
    deadline = time.time() + poll_seconds
    while job.get("status") in ("queued", "in_progress") and time.time() < deadline:
        time.sleep(3)
        job = _api("GET", f"{API_URL}/{job['id']}", api_key)
    return job


def extract_text(payload):
    """Tolerant reader for job/result payloads across doc revisions."""
    if isinstance(payload, dict):
        for key in ("text", "translation", "transcript", "english"):
            if isinstance(payload.get(key), str) and payload[key].strip():
                return payload[key]
        for value in payload.values():
            found = extract_text(value)
            if found:
                return found
    if isinstance(payload, list):
        parts = [extract_text(v) for v in payload]
        parts = [p for p in parts if p]
        return " ".join(parts) if parts else None
    return None


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>FrontDesk Sign</title><style>
body{font-family:system-ui,sans-serif;margin:0;background:#0f172a;color:#f8fafc}
main{max-width:760px;margin:0 auto;padding:24px}
h1{font-size:2rem;margin:.2em 0}.sub{color:#cbd5e1}
video{width:100%;border-radius:16px;background:#000;aspect-ratio:4/3;object-fit:cover}
button{font-size:1.1rem;padding:14px 22px;border:0;border-radius:12px;margin:8px 8px 0 0;cursor:pointer}
.primary{background:#38bdf8;color:#082f49;font-weight:700}.ghost{background:#1e293b;color:#e2e8f0}
.card{background:#f8fafc;color:#0f172a;border-radius:16px;padding:20px;margin-top:20px;display:none}
.cat{font-weight:800;letter-spacing:.05em;text-transform:uppercase;color:#0369a1}
.big{font-size:2rem;line-height:1.25;margin:.3em 0}
textarea{width:100%;font-size:1.2rem;padding:12px;border-radius:12px;box-sizing:border-box}
.reply{font-size:1.8rem;background:#dcfce7;border-radius:12px;padding:16px;margin-top:12px;display:none}
.note{color:#94a3b8;font-size:.95rem}
</style></head><body><main>
<h1>FrontDesk Sign</h1>
<p class="sub">Sign to the camera. We turn your ASL into a clear request
ticket for the front desk, and show their reply back in large text.</p>
<video id="cam" autoplay muted playsinline></video>
<div>
<button class="primary" id="rec">● Start signing</button>
<button class="ghost" id="demo">Try the ticket flow (demo)</button>
</div>
<p class="note" id="status">Your video is used only for translation and is not stored by this app.</p>
<section class="card" id="ticket">
<div class="cat" id="cat"></div><p class="big" id="text"></p>
<p class="note" id="src"></p>
<label>Staff reply<textarea id="replyIn" rows="2" placeholder="Type a reply for the visitor…"></textarea></label>
<button class="primary" id="showReply">Show reply</button>
<div class="reply" id="replyOut"></div>
</section></main><script>
const $=id=>document.getElementById(id);
async function showTicket(body){
  const r=await fetch('/api/ticket',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const t=await r.json();
  if(!r.ok){$('status').textContent=t.error||'Something went wrong.';return;}
  $('cat').textContent=t.category+(t.priority==='high'?' · please help first':'');
  $('text').textContent=t.text;
  $('src').textContent=t.source==='demo'?'Demo text — connect the Sign-Speak API key for live ASL translation.':'Translated by Sign-Speak '+t.source;
  $('ticket').style.display='block';
}
$('demo').onclick=()=>showTicket({demo_text:'Hello, I have an appointment with the doctor today.'});
$('showReply').onclick=()=>{const v=$('replyIn').value.trim();if(v){$('replyOut').textContent=v;$('replyOut').style.display='block';}};
let stream,chunks,recorder;
$('rec').onclick=async()=>{
  if(recorder&&recorder.state==='recording'){recorder.stop();$('rec').textContent='● Start signing';return;}
  try{stream=stream||await navigator.mediaDevices.getUserMedia({video:true,audio:false});}
  catch(e){$('status').textContent='Camera unavailable — the demo button still shows the ticket flow.';return;}
  $('cam').srcObject=stream;chunks=[];
  recorder=new MediaRecorder(stream);
  recorder.ondataavailable=e=>chunks.push(e.data);
  recorder.onstop=async()=>{const blob=new Blob(chunks,{type:recorder.mimeType||'video/webm'});
    $('status').textContent='Translating with Sign-Speak IRIS 5…';
    const b64=await new Promise(res=>{const r=new FileReader();r.onload=()=>res(r.result.split(',')[1]);r.readAsDataURL(blob);});
    showTicket({video_data:b64,mime_type:blob.type});};
  recorder.start();$('rec').textContent='■ Done signing';
  $('status').textContent='Signing… tap Done when finished.';
};
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, PAGE, "text/html; charset=utf-8")
        elif self.path == "/health":
            self._send(200, json.dumps({
                "ok": True,
                "live": bool(os.environ.get("SIGN_SPEAK_API_KEY")),
                "model": MODEL,
            }))
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def do_POST(self):
        if self.path != "/api/ticket":
            return self._send(404, json.dumps({"error": "not found"}))
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length) or b"{}")
            api_key = os.environ.get("SIGN_SPEAK_API_KEY")
            inp = None
            if body.get("video_data"):
                inp = {"data": body["video_data"], "mime_type": body.get("mime_type", "video/webm")}
            elif body.get("video_url"):
                inp = {"url": body["video_url"]}
            if inp and api_key:
                payload = translate_live(inp, api_key)
                text = extract_text(payload)
                if not text:
                    return self._send(200, json.dumps(
                        {"error": "No signing was recognized in that clip. Please sign facing the camera and try again.",
                         "status": payload.get("status")}))
                ticket = make_ticket(text, MODEL)
            elif body.get("demo_text"):
                ticket = make_ticket(body["demo_text"], "demo")
            else:
                return self._send(400, json.dumps(
                    {"error": "Provide video_url with a configured API key, or demo_text."}))
            self._send(200, json.dumps(ticket))
        except Exception as exc:  # surfaced to the visitor, never swallowed
            self._send(500, json.dumps({"error": str(exc)}))

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"FrontDesk Sign on :{port} live={bool(os.environ.get('SIGN_SPEAK_API_KEY'))}")
    HTTPServer(("0.0.0.0", port), Handler).serve_forever()
