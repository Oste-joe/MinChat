"""Shows a picture on the OBS virtual camera while a snap is taken."""
import random
import threading
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pyvirtualcam
from PIL import Image, ImageOps

IMAGES = Path(__file__).parent / "images"


def picture():
    files = [p for p in IMAGES.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png")]
    if files:
        img = Image.open(random.choice(files)).convert("RGB")
        return np.array(ImageOps.fit(img, (1280, 720)))
    return np.full((720, 1280, 3), [random.randrange(256) for _ in range(3)], np.uint8)


@contextmanager
def showing():
    frame, stop = picture(), threading.Event()
    with pyvirtualcam.Camera(width=1280, height=720, fps=20) as cam:
        def feed():
            while not stop.is_set():
                cam.send(frame)
                cam.sleep_until_next_frame()

        thread = threading.Thread(target=feed, daemon=True)
        thread.start()
        try:
            yield
        finally:
            stop.set()
            thread.join()


if __name__ == "__main__":  # keep the camera on, so you can pick it in the browser
    with showing():
        input("Virtual camera is on. Press Enter to stop. ")
