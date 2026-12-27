# Snap bridge

A personal, quiet front end for Snapchat Web: read and reply from your own devices,
get an ntfy alert when chosen people send a chat, and send a daily streak snap.

**Automation is against Snapchat's terms and can get your account banned.**

## Setup (Linux)
You need an **X11/Xorg** desktop session (not Wayland; pick "Xorg" on the login screen
if your distro offers it), Chrome or Chromium signed in to web.snapchat.com, and
Tailscale. There is no Snapchat desktop app for Linux, and OBS is not needed.

1. `./setup.sh` installs the system packages, the Python packages and the virtual camera.
2. `./run.sh` once. It creates `config.json`, `streaks.txt` and `watch.txt`, then stops.
3. Edit them. Install the ntfy app and subscribe to your `ntfy_topic`.
4. `sudo tailscale serve --bg 8765`, and put that address in `page_url`.
5. Run `.venv/bin/python camera.py`, then open Snapchat in Chrome and pick
   "SnapBridge" as the camera. Press Enter in the terminal when done.
6. `./run.sh` and follow the calibration prompts.

Coming from Windows: you can copy `config.json`, `streaks.txt`, `watch.txt`,
`schedule.json` and your images. Do not copy `positions.json`; calibrate again.

## Streak settings
Open `/settings` on your Tailscale address to set the time, the +/- minutes and the people.
If today's time has already passed and nothing was sent yet, it sends right away.

## Debug page
`/debug` has a test run that never sends, single and group snap buttons, a test
notification, OCR output, pause, a log and a screenshot of the server's screen.

## Testing streaks
`dry_run` starts as `true`: it does everything except the final send. Check that the
snap shows your picture and the right people are selected, close the Send To screen,
then set `dry_run` to `false` and restart.

## Notes
- Press F11 for full screen before calibrating, and keep it that way.
- Keep the browser on top, maximized, on an unlocked screen. Use one monitor.
- `run.sh` turns off screen blanking. Also turn off auto-lock and suspend in your desktop settings.
- Alerts look for "Ny chat" (or "New Chat"). An open chat closes after `close_after_minutes`.
- Close the blue notification banner before calibrating, or the positions will shift.
- Anyone who knows your ntfy topic can read the alerts. Use a long random one.
- Opening a chat may mark it as read.
