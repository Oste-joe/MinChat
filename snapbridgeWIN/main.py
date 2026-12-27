"""Run: python main.py   (python main.py --calibrate to redo the mouse positions)"""
import base64
import io
import json
import queue
import shutil
import sys
import time

import pyautogui
import requests
from PIL import ImageGrab

import actions
import schedule
import screen
import web

ROOT = actions.ROOT
POINTS = {
    "message_box": "the message box (open any chat first)",
    "list_edge": "the RIGHT edge of the chat list",
    "chat_search": "the search box above the chat list",
    "search_close": "the X next to the search box (type something first)",
    "close_chat": "the < arrow at the top of an open chat",
    "ghost": "the hollow ghost at the top of the chat list",
    "camera": "the button that opens the camera (close any chat first)",
    "shutter": "the take-snap button (open the camera first)",
    "send_to": "the Send To button (take a snap first)",
    "send_search": "the search box in the Send To list",
    "send_button": "the final send button (select someone to see it, then DON'T send)",
}


def setup_files():
    for name in ("config.json", "streaks.txt", "watch.txt"):
        if not (ROOT / name).exists():
            stem, ext = name.split(".")
            shutil.copy(ROOT / f"{stem}.example.{ext}", ROOT / name)
            print(f"Created {name}. Edit it.")


def countdown(seconds):
    for left in range(seconds, 0, -1):
        print(f"  {left} ", end="\r", flush=True)
        time.sleep(1)


def calibrate():
    pos = {}
    print("For each step: press Enter, Alt+Tab to Snapchat and leave the mouse on the spot.")
    print("You have 10 seconds, and you may click around first to make the button appear.")
    for key, label in POINTS.items():
        input(f"Next: {label}. Press Enter to start: ")
        countdown(10)
        pos[key] = list(pyautogui.position())
        print(f"  saved {pos[key]}\a")
    (ROOT / "positions.json").write_text(json.dumps(pos))
    return pos


def notify(cfg, message):
    """Only names and status go through ntfy, never message text."""
    try:
        requests.post(cfg["ntfy_server"], timeout=10, json={
            "topic": cfg["ntfy_topic"], "title": "Snap bridge",
            "message": message, "click": cfg["page_url"]}).raise_for_status()
        return True
    except requests.RequestException as e:
        print("ntfy failed:", e)
        return False


def handle(cfg, pos, action, value):
    if action == "/open":
        web.state["chat"] = ""
        web.state["open"] = actions.open_chat(pos, value)
        return "" if web.state["open"] else f"Couldn't find {value}"
    if action == "/send":
        if not web.state["open"]:
            return "Not sent. Open a chat first."
        actions.send_message(pos, value)
        return ""
    if value == "pause" or value == "resume":
        if action == "/do":
            web.state["paused"] = value == "pause"
            return f"Automation {value}d"
    if action == "/do" and value == "ntfy":
        return "Notification sent" if notify(cfg, "Test notification") else "ntfy failed"
    if action == "/do" and value == "ocr":
        for text, _, _ in reversed(screen.lines(0, 0, pos["list_edge"][0], pyautogui.size()[1])):
            web.log("OCR: " + text)
        return f"New chats seen: {actions.new_chats(pos, actions.names('watch.txt')) or 'none'}"
    web.state.update(open=False, chat="")  # everything below leaves the chat
    if action == "/do":
        screen.click(pos["ghost" if value == "ghost" else "close_chat"])
        return f"Clicked {value}"
    if action == "/snap":
        return actions.send_streaks(pos, cfg["dry_run"], [value])
    test = value == "test"
    report = actions.send_streaks(
        pos, cfg["dry_run"] or test,
        before_send=schedule.mark_sent if value in ("all", "now") else None)
    if not test:
        notify(cfg, "Streaks. " + report)
    return report


def chat_picture(pos):
    """The open chat as a screenshot: right of the chat list, below any browser bar."""
    left, width_height = pos["list_edge"][0], pyautogui.size()
    buffer = io.BytesIO()
    ImageGrab.grab().crop((left, max(pos["ghost"][1] - 40, 0), *width_height)).save(buffer, "PNG")
    data = base64.b64encode(buffer.getvalue()).decode()
    return f'<img src="data:image/png;base64,{data}">'


def main():
    setup_files()
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8-sig"))
    if "change-me" in cfg["ntfy_topic"]:
        sys.exit("Set your own ntfy_topic in config.json first.")
    cfg = schedule.config()
    web.start(cfg["port"])
    input("Open Snapchat in full screen (F11 in Chrome), then press Enter here: ")
    saved = ROOT / "positions.json"
    pos = None
    if "--calibrate" not in sys.argv and saved.exists():
        pos = json.loads(saved.read_text())
    if not pos or set(POINTS) - set(pos):
        pos = calibrate()
    print("Switch to Snapchat now. Starting in 8 seconds.")
    countdown(8)
    notified = set()
    used = 0  # when you last did something
    web.state["ready"] = True
    while True:
        try:
            cfg = schedule.config()  # picks up changes from the settings page
            try:
                job = web.outbox.get(timeout=cfg["check_seconds"])
            except queue.Empty:
                job = None
                if not web.state["paused"] and schedule.due():
                    job = ("/streak", "daily")
            if job:
                if job == ("/streak", "daily"):
                    if cfg["dry_run"]:
                        schedule.mark_dry_run()
                    else:
                        schedule.mark_sent()  # avoid duplicate daily sends after a crash
                web.state["status"] = handle(cfg, pos, *job)
                web.log(f"{job[0][1:]}: {web.state['status'] or 'done'}")
                time.sleep(1)
                used = time.time()
            # close an idle chat, otherwise its new messages never alert you
            if web.state["open"] and time.time() - used > cfg["close_after_minutes"] * 60:
                screen.click(pos["close_chat"])
                web.state.update(open=False, chat="")
            waiting = set() if web.state["paused"] else actions.new_chats(pos, actions.names("watch.txt"))
            notified &= waiting  # read chats can notify again next time
            for name in waiting - notified:
                if notify(cfg, f"{name} sent you a chat"):
                    notified.add(name)
            if web.state["open"]:
                web.state["chat"] = chat_picture(pos)
        except Exception as e:
            web.state["status"] = f"Error: {e}"
            web.log(f"Error: {e}")
            time.sleep(5)


if __name__ == "__main__":
    main()
