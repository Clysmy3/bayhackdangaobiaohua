"""Offline display. No network, camera or arm connection required."""
import time
from maix import app, display, image, touchscreen
from face import draw


PLAYLIST = (
    ("idle", 3.5), ("look", 2.0), ("focus", 2.6), ("puff", 1.6),
    ("smile", 2.3), ("swirl", 3.6), ("puff", 1.4), ("wow", 2.0),
    ("love", 2.5), ("done", 3.5),
)


def run():
    disp = display.Display()
    touch = touchscreen.TouchScreen()
    start = since = time.monotonic()
    pressed_at = None
    index = 0
    cycles = 0
    first_frame = True
    while not app.need_exit():
        now = time.monotonic()
        _, _, pressed = touch.read()
        skip = False
        if pressed:
            if pressed_at is None:
                pressed_at = now
            if now - pressed_at >= 1.5:
                return
        elif pressed_at is not None:
            skip = now - pressed_at < .6
            pressed_at = None
        if skip or now - since >= PLAYLIST[index][1]:
            index = (index + 1) % len(PLAYLIST)
            since = now
            if index == 0:
                cycles += 1
                if cycles == 1:
                    print("Cream Loop: completed first cycle", flush=True)
        frame = draw(PLAYLIST[index][0], now - start)
        disp.show(image.cv2image(frame, bgr=True, copy=True))
        if first_frame:
            print("Cream Loop: first frame displayed", disp.width(), disp.height(), flush=True)
            first_frame = False
        time.sleep(max(.001, 1/24 - (time.monotonic() - now)))


if __name__ == "__main__":
    run()
