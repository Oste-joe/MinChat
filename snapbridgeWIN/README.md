# Snap bridge

A personal, quiet front end for Snapchat Web: read and reply from your own devices,
get an ntfy alert when chosen people send a chat, and send a daily streak snap.

**Automation is against Snapchat's terms and can get your account banned.**

## Setup
1. Install Python 3.10+, the Snapchat app or web.snapchat.com in Chrome (signed in), Tesseract-OCR with Danish,
   OBS Studio (for its virtual camera) and Tailscale.
2. `pip install -r requirements.txt`
3. `python main.py` once. It creates `config.json`, `streaks.txt` and `watch.txt`, then stops.
4. Edit them. Install the ntfy app and subscribe to your `ntfy_topic`.
5. `tailscale serve --bg 8765`, and put that address in `page_url`.
6. In OBS click "Start Virtual Camera" once, then "Stop Virtual Camera" and close OBS.
   Pick "OBS Virtual Camera" as Snapchat's camera.
7. `python main.py` and follow the calibration prompts.

## Streak settings
Open `/settings` on your Tailscale address to set the time, the +/- minutes and the people.
If today's time has already passed and nothing was sent yet, it sends right away.
The dashboard shows whether automation is running or paused, the current send mode,
and today's planned send time. The Pause button pauses scheduled streaks and chat alerts.

## Debug page
`/debug` has a test run that never sends, single and group snap buttons, a test
notification, OCR output, pause, a log and a screenshot of the server's screen.

## Testing streaks
`dry_run` starts as `true`: it does everything except the final send. Check that the
snap shows your picture and the right people are selected, close the Send To screen,
then set `dry_run` to `false` and restart.
An automatic dry run is recorded separately from a real send, so switching to live
mode later the same day still allows the scheduled send.

## Notes
- Press F11 for full screen before calibrating, and keep it that way.
- Keep the Snapchat app on top, maximized, on an unlocked (or virtual) screen.
- Alerts look for "Ny chat" (or "New Chat"). An open chat closes after `close_after_minutes`.
- Close the blue notification banner before calibrating, or the positions will shift.
- Install the Danish language data when you install Tesseract.
- Anyone who knows your ntfy topic can read the alerts. Use a long random one.
- Opening a chat may mark it as read.
