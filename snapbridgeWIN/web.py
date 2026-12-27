"""The page you use from your phone or other devices."""
import html
import io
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

HEAD = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Chat</title><style>body{margin:0;padding:6px;background:#111;color:#eee;font-family:system-ui}
div{white-space:pre-wrap;border-bottom:1px solid #333;padding:8px 0}img{display:block;max-width:100%}
form{display:flex;gap:6px;padding:4px 0}input{flex:1;font-size:16px;padding:8px}iframe{width:100%;height:65vh;border:0}</style>"""

JS = """<script>for (const f of document.forms) f.onsubmit = async e => {
  e.preventDefault();
  const r = await fetch(f.getAttribute('action'), {method:'POST', body:new URLSearchParams(new FormData(f))}).catch(() => null);
  document.getElementById('s').textContent = r && r.ok ? 'Queued' : 'Not sent';
  if (r && r.ok) f.reset();
};</script>"""

SHELL = HEAD + """<form action=/open><input name=v placeholder="Person (exact name)" required><button>Open chat</button></form>
<iframe src=/chat></iframe><small id=s></small>
<form action=/send><input name=v placeholder=Message autocomplete=off required><button>Send</button></form>
<form action=/streak><input type=hidden name=v value=now><button>Send streaks now</button></form>
<p><a href=/settings style=color:#6bf>Settings</a> · <a href=/debug style=color:#6bf>Debug</a></p>
""" + JS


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
    return (HEAD + "<p><a href=/ style=color:#6bf>Back</a> · <a href=/screen.png style=color:#6bf>See server screen</a></p>"
            "<form action=/snap><input name=v placeholder='Send a snap to one person' required><button>Send snap</button></form>"
            + buttons + "<small id=s></small><iframe src=/log style=height:40vh></iframe>" + JS)


def settings_page():
    s, c = schedule.settings(), schedule.config()
    when = ("Sent today." if schedule.sent_today()
            else f"Today's send time: {schedule.todays_time():%H:%M}")
    return HEAD + f"""<p><a href=/ style=color:#6bf>Back</a></p><p>{when}</p>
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
<button>Save</button></form>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = SHELL
        if self.path == "/settings":
            body = settings_page()
        elif self.path == "/debug":
            body = debug_page()
        elif self.path == "/log":
            state_line = "PAUSED" if state["paused"] else "Running"
            body = (HEAD + f"<meta http-equiv=refresh content=3><p>{state_line}</p>"
                    + "".join(f"<div>{html.escape(l)}</div>" for l in state["log"]))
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
