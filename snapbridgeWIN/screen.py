"""Screen reading (OCR) plus real mouse and keyboard."""
import difflib
from functools import lru_cache
import os
import re
import sys
import time

import pyautogui
import pyperclip
import pytesseract
from PIL import ImageGrab, ImageOps, ImageStat

TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if os.path.exists(TESSERACT):
    pytesseract.pytesseract.tesseract_cmd = TESSERACT


@lru_cache(maxsize=1)
def ocr_language():
    return "dan+eng" if "dan" in pytesseract.get_languages() else "eng"


def lines(left, top, right, bottom):
    """Text lines in a screen area as (text, x, y), top to bottom."""
    img = ImageOps.grayscale(ImageGrab.grab().crop((left, top, right, bottom)))
    if ImageStat.Stat(img).mean[0] < 128:  # dark mode
        img = ImageOps.invert(img)
    img = img.resize((img.width * 2, img.height * 2))
    d = pytesseract.image_to_data(img, lang=ocr_language(), output_type=pytesseract.Output.DICT)
    found = {}
    for i, word in enumerate(d["text"]):
        if word.strip():
            found.setdefault((d["block_num"][i], d["par_num"][i], d["line_num"][i]), []).append(i)
    out = []
    for ids in found.values():
        i = ids[0]
        out.append((" ".join(d["text"][n] for n in ids),
                    left + (d["left"][i] + d["width"][i] // 2) // 2,
                    top + (d["top"][i] + d["height"][i] // 2) // 2))
    return sorted(out, key=lambda line: line[2])


def same_name(a, b, strictness=1.0):
    a, b = a.casefold().strip(), b.casefold().strip()
    return difflib.SequenceMatcher(None, a, b).ratio() >= strictness


def click(pos, wait=1.0):
    pyautogui.click(*pos)
    time.sleep(wait)


def paste(text):
    old = pyperclip.paste()
    pyperclip.copy(text)
    mod = "command" if sys.platform == "darwin" else "ctrl"
    pyautogui.hotkey(mod, "a")
    pyautogui.hotkey(mod, "v")
    time.sleep(0.3)
    pyperclip.copy(old)


def pick_result(found, name):
    """The one search result that is this person, or None. Never guesses."""
    header = next((y for text, _, y in found if text.startswith(("Resultater", "Results"))), None)
    rows, above = [], ""
    for text, x, y in found:
        ask_ai = " " in name.strip() and re.search(r"my a[il1]", above, re.I)  # OCR reads AI as Al  # the "Spørg My AI" card repeats what you typed
        above = text
        if ask_ai or (header is not None and y <= header):
            continue
        text = re.sub(r"\s+\d+.*$", "", text)  # drop the streak count
        rows.append((text, x, y))
    # OCR often reads the avatar as a stray character in front of the name
    rows = [(t if same_name(t, name) else re.sub(r"^\S\s+", "", t), x, y) for t, x, y in rows]
    exact = [r for r in rows if same_name(r[0], name)]
    if not exact and header is not None and len(rows) == 1:
        # emoji after a name confuse OCR, so accept it if it's the only result
        exact = [r for r in rows if r[0].casefold().startswith(name.casefold())]
    return exact[0][1:] if exact else None


def search_and_click(search_box, left, right, name):
    """Type a name in a search box and click that person in the results."""
    click(search_box, 0.5)
    paste(name)
    time.sleep(2)
    spot = pick_result(lines(left, search_box[1] + 25, right, pyautogui.size()[1]), name)
    if spot:
        click(spot)
    return bool(spot)
