"""Streak time: a random minute around the time you choose, picked once per day."""
import json
import random
import re
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).parent


def _read(name, default):
    try:
        return json.loads((ROOT / name).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return default


def settings():
    return _read("schedule.json", {"time": "14:00", "jitter": 15})


def names_text():
    path = ROOT / "streaks.txt"
    return path.read_text(encoding="utf-8-sig") if path.exists() else ""


def save(time, jitter, names):
    """Raises ValueError on bad input, so nothing half-valid gets saved."""
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", time) or not 0 <= int(jitter) <= 180:
        raise ValueError("bad time or range")
    (ROOT / "schedule.json").write_text(json.dumps({"time": time, "jitter": int(jitter)}))
    clean = [n.strip() for n in names.splitlines() if n.strip()]
    (ROOT / "streaks.txt").write_text("\n".join(clean) + "\n", encoding="utf-8")


OPTIONS = {"dry_run": True, "close_after_minutes": 3, "check_seconds": 5}


def config():
    return {**OPTIONS, **_read("config.json", {})}


def save_options(dry_run, close_after, check, watch):
    close_after, check = int(close_after), int(check)
    if not (1 <= close_after <= 120 and 2 <= check <= 300):
        raise ValueError("out of range")
    new = {**_read("config.json", {}), "dry_run": dry_run,
           "close_after_minutes": close_after, "check_seconds": check}
    (ROOT / "config.json").write_text(json.dumps(new, indent=2))
    (ROOT / "watch.txt").write_text(watch.replace("\r", ""), encoding="utf-8")


def watch_text():
    path = ROOT / "watch.txt"
    return path.read_text(encoding="utf-8-sig") if path.exists() else ""


def todays_time():
    now, s = datetime.now(), settings()
    key = f"{now.date()} {s['time']} {s['jitter']}"
    plan = _read("plan.json", {})
    if plan.get("key") != key:  # new day or new settings
        hour, minute = map(int, s["time"].split(":"))
        at = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        at += timedelta(seconds=random.randint(-s["jitter"] * 60, s["jitter"] * 60))
        first = now.replace(hour=0, minute=0, second=0, microsecond=0)
        at = min(max(at, first), first.replace(hour=23, minute=59))  # stay on today
        plan = {"key": key, "at": at.isoformat()}
        (ROOT / "plan.json").write_text(json.dumps(plan))
    return datetime.fromisoformat(plan["at"])


def sent_today():
    path = ROOT / "last_streak.txt"
    return path.exists() and path.read_text() == datetime.now().date().isoformat()


def dry_run_today():
    path = ROOT / "last_dry_run.txt"
    return path.exists() and path.read_text() == datetime.now().date().isoformat()


def mark_sent():
    (ROOT / "last_streak.txt").write_text(datetime.now().date().isoformat())


def mark_dry_run():
    (ROOT / "last_dry_run.txt").write_text(datetime.now().date().isoformat())


def due():
    if sent_today():
        return False
    if config()["dry_run"] and dry_run_today():
        return False
    return datetime.now() >= todays_time()
