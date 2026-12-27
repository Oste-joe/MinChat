"""What the bot does: open chats, send messages, spot new chats, keep streaks."""
import re
from pathlib import Path

import pyautogui

import camera
import screen

ROOT = Path(__file__).parent


def names(filename):
    path = ROOT / filename
    text = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    return [l.strip() for l in text.splitlines() if l.strip() and not l.startswith("#")]


def open_chat(pos, name):
    found = screen.search_and_click(pos["chat_search"], 0, pos["list_edge"][0], name)
    screen.click(pos["search_close"])  # bring the normal chat list back
    return found


def send_message(pos, text):
    screen.click(pos["message_box"], 0.4)
    screen.paste(text)
    pyautogui.press("enter")


def new_chats(pos, watched):
    """Watched names with 'Ny chat' under them in the chat list. Snaps are ignored."""
    found, above = set(), []
    for text, _, y in screen.lines(0, 0, pos["list_edge"][0], pyautogui.size()[1]):
        if re.search(r"\b(ny|new)\b.*\bchat", text, re.I):
            for name in watched:
                # OCR slips a little, so allow a near match here (nothing gets sent)
                if any(0 < y - ay < 60 and screen.same_name(a, name, 0.85) for a, ay in above):
                    found.add(name)
        above.append((text, y))
    return found


def send_streaks(pos, dry_run, people=None, before_send=None):
    """Take one snap and send it to everyone in streaks.txt. Returns a report."""
    people = people or names("streaks.txt")
    if not people:
        return "streaks.txt is empty"
    screen.click(pos["ghost"], 2)  # back to the start screen with the big camera
    with camera.showing():
        screen.click(pos["camera"], 4)
        screen.click(pos["shutter"], 3)
    screen.click(pos["send_to"], 2)
    missing = [n for n in people
               if not screen.search_and_click(
                   pos["send_search"], pos["list_edge"][0], pyautogui.size()[0], n)]
    picked = len(people) - len(missing)
    if picked and not dry_run:
        if before_send:
            before_send()
        screen.click(pos["send_button"], 3)
    result = f"{'TEST, not sent' if dry_run else 'Sent'}: {picked}/{len(people)}"
    return result + (f". Not found: {', '.join(missing)}" if missing else "")
