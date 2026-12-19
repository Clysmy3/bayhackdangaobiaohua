"""PineaCam / MaixCAM2. No camera, microphone or motor access."""
import socket
import time

from maix import app, display, image, touchscreen
from cues import PORT, Screen
from face import draw


def run():
    disp = display.Display()
    touch = touchscreen.TouchScreen()
    screen = Screen()
    down = None
    start = time.monotonic()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
        udp.bind(("", PORT))
        udp.setblocking(False)
        while not app.need_exit():
            now = time.monotonic()
            for _ in range(32):
                try:
                    data, sender = udp.recvfrom(128)
                except BlockingIOError:
                    break
                if len(data) < 128:
                    screen.receive(data, sender, now)
            _, _, pressed = touch.read()
            if pressed:
                if down is None:
                    down = now
                if now - down >= 1.5:
                    break
            elif down is not None:
                if now - down < 0.6:
                    screen.tap(now)
                down = None
            frame = draw(screen.current(now), now - start, screen.demo is not None)
            disp.show(image.cv2image(frame, bgr=True, copy=True))
            time.sleep(max(0.001, 1 / 24 - (time.monotonic() - now)))


if __name__ == "__main__":
    run()
