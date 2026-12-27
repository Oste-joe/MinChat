"""The page you use from your phone or other devices."""
import html
import io
import json
import queue
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import parse_qs

from PIL import ImageGrab

import schedule

outbox = queue.Queue()
state = {"chat": "", "status": "", "open": False, "paused": False, "log": []}


def log(message):
    state["log"] = [f"{time.strftime('%H:%M:%S')} {message}", *state["log"]][:40]
    print(message)


def status_payload():
    sent = schedule.sent_today()
    return {
        "automation": "Paused" if state["paused"] else "Running" if state.get("ready") else "Starting",
        "paused": state["paused"],
        "ready": state.get("ready", False),
        "mode": "Dry run" if schedule.config()["dry_run"] else "Live sending enabled",
        "sent_today": sent,
        "send_at": None if sent else schedule.todays_time().strftime("%H:%M"),
    }


HEAD = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<meta name=theme-color content="#10131d"><title>Snap bridge</title>
<style>
:root{color-scheme:dark;--bg:#10131d;--panel:#191e2b;--line:#2b3345;--muted:#a6afc2;--accent:#8da8ff}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at top,#202945,var(--bg) 55%);color:#f4f6fb;font:16px/1.5 system-ui,sans-serif}
.wrap{width:min(100% - 28px,1040px);margin:32px auto 60px}header{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-bottom:22px}
h1,h2,p{margin-top:0}h1{font-size:clamp(1.8rem,5vw,2.6rem);line-height:1.1;margin-bottom:8px}.eyebrow,.muted{color:var(--muted)}.eyebrow{text-transform:uppercase;letter-spacing:.12em;font-size:.75rem;font-weight:700;margin-bottom:7px}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.card{background:color-mix(in srgb,var(--panel) 94%,transparent);border:1px solid var(--line);border-radius:16px;padding:20px;min-width:0;box-shadow:0 12px 32px #0002}.card h2{font-size:1.05rem;margin-bottom:12px}
.wide{grid-column:1/-1}.badge{display:inline-flex;align-items:center;border:1px solid var(--line);border-radius:99px;padding:6px 11px;color:#c9d3e8;white-space:nowrap}.badge:before{content:"";width:8px;height:8px;border-radius:50%;background:#f4bb62;margin-right:8px}.badge.live:before{background:#69d69d}.badge.paused:before{background:#f4bb62}
.facts{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:0 0 16px}.facts div{padding:10px;background:#111622;border-radius:10px}.facts dt{font-size:.78rem;color:var(--muted)}.facts dd{margin:3px 0 0;font-weight:650}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}button{border:0;border-radius:10px;padding:10px 14px;background:var(--accent);color:#10131d;font:inherit;font-weight:700;cursor:pointer}button:hover{filter:brightness(1.08)}button.secondary{background:#303a50;color:#f4f6fb}
form{display:flex;gap:8px;padding:4px 0}input,textarea{min-width:0;border:1px solid var(--line);border-radius:9px;background:#111622;color:#f4f6fb;font:inherit;padding:10px}input:not([type=checkbox]):not([type=hidden]){flex:1}textarea{width:100%}input[type=checkbox]{accent-color:var(--accent)}label{display:block;margin:12px 0 5px;color:#dce2ef}iframe{width:100%;height:55vh;border:1px solid var(--line);border-radius:12px;background:#111622}#s{display:block;min-height:1.5em;color:var(--muted)}
nav{display:flex;gap:16px;margin-top:16px}
div.logline{white-space:pre-wrap;border-bottom:1px solid var(--line);padding:8px 0}
img{display:block;max-width:100%}
@media(max-width:680px){.wrap{margin-top:20px}.grid{grid-template-columns:1fr}.wide{grid-column:auto}header{align-items:flex-start;flex-direction:column}.facts{grid-template-columns:1fr 1fr}iframe{height:45vh}.card{padding:16px}}
</style>"""

JS = """<script>for (const f of document.forms) f.onsubmit = async e => {
  e.preventDefault();
  const r = await fetch(f.getAttribute('action'), {method:'POST', body:new URLSearchParams(new FormData(f))}).catch(() => null);
  const message = document.getElementById('s');
  if (message) message.textContent = r && r.ok ? 'Queued' : 'Not sent';
  if (r && r.ok) {
    if (f.action.endsWith('/do')) setTimeout(refreshStatus, 500);
    else f.reset();
  }
};
async function refreshStatus() {
  try {
    const r = await fetch('/status', {cache:'no-store'});
    if (!r.ok) return;
    const d = await r.json();
    const badge = document.getElementById('mode');
    if (badge) {
      badge.textContent = d.automation;
      badge.className = 'badge ' + (d.paused ? 'paused' : d.ready ? 'live' : '');
    }
    const mode = document.getElementById('mode-detail');
    if (mode) mode.textContent = d.mode;
    const send = document.getElementById('send-time');
    if (send) send.textContent = d.sent_today ? 'Streak run completed today' : 'Next streak run: ' + d.send_at;
    const action = document.getElementById('pause-action');
    const toggle = document.getElementById('pause-button');
    if (action && toggle) {
      action.value = d.paused ? 'resume' : 'pause';
      toggle.textContent = d.paused ? 'Resume automation' : 'Pause automation';
      toggle.className = d.paused ? 'secondary' : '';
    }
  } catch (_) {}
}
refreshStatus();
setInterval(refreshStatus, 5000);
</script>"""

SHELL = HEAD + """<main class=wrap>
<header><div><p class=eyebrow>Tailnet dashboard</p><h1>Snap bridge</h1>
<p class=muted>Chat controls, streak schedule, and automation status.</p></div>
<span class=badge id=mode>Checking status</span></header>
<div class=grid>
<section class=card><h2>Automation</h2><dl class=facts>
<div><dt>Mode</dt><dd id=mode-detail>Checking…</dd></div>
<div><dt>Schedule</dt><dd id=send-time>Loading…</dd></div>
</dl><form action=/do><input id=pause-action type=hidden name=v value=pause>
<button id=pause-button>Pause automation</button></form>
<small class=muted>This pauses scheduled streaks and chat alerts, not manual actions.</small></section>
<section class=card><h2>Open a chat</h2><form action=/open>
<input name=v placeholder="Exact Snapchat display name" required><button>Open chat</button></form>
<small class=muted>Opening a chat may mark it as read.</small></section>
<section class="card wide"><h2>Chat view</h2><iframe src=/chat title="Current Snapchat chat"></iframe></section>
<section class=card><h2>Send a message</h2><form action=/send>
<input name=v placeholder="Message" autocomplete=off required><button>Send</button></form>
<small class=muted>Messages are sent to the currently open chat.</small></section>
<section class=card><h2>Streaks</h2><p class=muted>Run the configured streak list now.</p>
<form action=/streak><input type=hidden name=v value=now><button class=secondary>Send streaks now</button></form></section>
</div><small id=s></small>
<nav><a href=/settings>Settings</a><a href=/debug>Diagnostics</a></nav>
</main>""" + JS


def button(path, value, label):
    return f"<form action={path}><input type=hidden name=v value={value}><button>{label}</button></form>"


def debug_page():
    buttons = "".join([
        button("/streak", "test", "Test snap run (never sends)"),
        button("/streak", "all", "Send streak snaps now"),
        button("/do", "ntfy", "Test notification"),
        button("/do", "ghost", "Click the ghost"),
        button("/do", "close", "Close chat"),
        button("/do", "ocr", "Read the chat list"),
        button("/do", "pause", "Pause automation"),
        button("/do", "resume", "Resume automation")])
    return (HEAD + "<main class=wrap><header><div><p class=eyebrow>Diagnostics</p><h1>Debug tools</h1></div>"
            "<nav><a href=/>Dashboard</a><a href=/screen.png>See server screen</a></nav></header>"
            "<section class=card><h2>Manual actions</h2>"
            "<form action=/snap><input name=v placeholder='One exact Snapchat display name' required><button>Send snap</button></form>"
            + buttons + "<small id=s></small></section><section class='card wide' style='margin-top:14px'>"
            "<h2>Recent activity</h2><iframe src=/log title='Recent activity' style=height:40vh></iframe>"
            "</section></main>" + JS)


def settings_page():
    s, c = schedule.settings(), schedule.config()
    when = ("Sent today." if schedule.sent_today()
            else f"Today's send time: {schedule.todays_time():%H:%M}")
    return HEAD + f"""<main class=wrap><header><div><p class=eyebrow>Configuration</p><h1>Settings</h1></div>
<nav><a href=/>Dashboard</a><a href=/debug>Diagnostics</a></nav></header>
<section class=card><p class=muted>{when}</p>
<form method=post action=/settings style=flex-direction:column>
<label>Send around <input type=time name=time value="{s['time']}" required></label>
<label>+/- minutes <input type=number name=jitter min=0 max=180 value="{s['jitter']}" required></label>
<label>Streak people, one per line, exactly as Snapchat shows them</label>
<textarea name=names rows=15 style=font-size:16px>{html.escape(schedule.names_text())}</textarea>
<label>Alert me for chats from</label>
<textarea name=watch rows=6 style=font-size:16px>{html.escape(schedule.watch_text())}</textarea>
<label><input type=checkbox name=dry_run {"checked" if c["dry_run"] else ""} style=flex:none> Test mode: never press the final send on snaps</label>
<label>Close an idle chat after (minutes) <input type=number name=close min=1 max=120 value="{c['close_after_minutes']}"></label>
<label>Check for chats every (seconds) <input type=number name=check min=2 max=300 value="{c['check_seconds']}"></label>
<button>Save settings</button></form></section></main>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = SHELL
        if self.path == "/status":
            return self.reply("application/json; charset=utf-8", json.dumps(status_payload()).encode())
        if self.path == "/settings":
            body = settings_page()
        elif self.path == "/debug":
            body = debug_page()
        elif self.path == "/log":
            state_line = "PAUSED" if state["paused"] else "Running"
            body = (HEAD + f"<meta http-equiv=refresh content=3><p>{state_line}</p>"
                    + "".join(f"<div class=logline>{html.escape(l)}</div>" for l in state["log"]))
        elif self.path == "/screen.png":
            buffer = io.BytesIO()
            ImageGrab.grab().save(buffer, "PNG")
            return self.reply("image/png", buffer.getvalue())
        if self.path == "/chat":
            body = (HEAD + "<meta http-equiv=refresh content=5><p>"
                    + html.escape(state["status"]) + "</p>" + state["chat"])
        self.reply("text/html; charset=utf-8", body.encode())

    def reply(self, kind, data):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.headers.get("Sec-Fetch-Site") != "same-origin":  # block other websites
            return self.send_error(403)
        data = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        form = parse_qs(data)
        if self.path == "/settings":
            try:
                get = lambda key: form.get(key, [""])[0]
                schedule.save(get("time"), get("jitter"), get("names"))
                schedule.save_options("dry_run" in form, get("close"), get("check"), get("watch"))
            except ValueError:
                return self.send_error(400)
            self.send_response(303)
            self.send_header("Location", "/settings")
            return self.end_headers()
        value = form.get("v", [""])[0].strip()
        if self.path not in ("/open", "/send", "/streak", "/snap", "/do") or not value:
            return self.send_error(400)
        outbox.put((self.path, value))
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        pass


def start(port):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    Thread(target=server.serve_forever, daemon=True).start()
