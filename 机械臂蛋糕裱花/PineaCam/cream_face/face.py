"""640 × 480 BGR drawing shared by the board and desktop previews."""
from math import cos, pi, sin

import cv2
import numpy as np


def bgr(rgb):
    return tuple(reversed(bytes.fromhex(rgb)))


INK, CREAM, PINK, JAM, GOLD, MINT, WHITE = map(
    bgr, ("211627", "fff1d6", "ff8197", "e94768", "ffcc63", "6be0c7", "ffffff"))
AA = cv2.LINE_AA


def draw(mode, t, demo=False):
    im = np.full((480, 640, 3), INK, np.uint8)

    def oval(x, y, w, h, color, angle=0):
        cv2.ellipse(im, (round(x), round(y)), (round(w), round(h)),
                    angle, 0, 360, color, -1, AA)

    def poly(points, color):
        cv2.fillPoly(im, [np.rint(points).astype(np.int32)], color, AA)

    def stroke(points, color, width):
        cv2.polylines(im, [np.rint(points).astype(np.int32)], False, color, width, AA)
        for x, y in (points[0], points[-1]):
            oval(x, y, width / 2, width / 2, color)

    def arc(x, y, w, height, color, width):
        stroke([(x + w * i / 16, y + height * (1 - (i / 16) ** 2))
                for i in range(-16, 17)], color, width)

    def glint(x, y, r, color):
        poly([(x + r * a, y + r * b) for a, b in
              [(0, -1.3), (.26, -.28), (1, 0), (.26, .28),
               (0, 1.3), (-.26, .28), (-1, 0), (-.26, -.28)]], color)

    def heart(x, y, scale, color):
        pts = []
        for i in range(64):
            u = pi * i / 32
            pts.append((x + scale * sin(u)**3,
                        y - scale * (13*cos(u)-5*cos(2*u)-2*cos(3*u)-cos(4*u))/16))
        poly(pts, color)

    # Raspberry and whipped cream crest
    bob = 5 * sin(t * 3.5)
    y = 65 + bob
    if mode in ("fault", "lost", "pause"):
        if mode == "fault":
            stroke([(320, y-31), (320, y+5)], GOLD, 16)
            oval(320, y+28, 9, 9, GOLD)
        elif mode == "pause":
            for x in (305, 335):
                stroke([(x, y-20), (x, y+20)], MINT, 14)
        else:
            for i in range(3):
                oval(285+i*35, y-8*sin(t*4-i), 9, 9, GOLD)
    else:
        oval(318, y+30, 59, 14, PINK)
        for dx, dy, r in ((-30, 20, 24), (0, 17, 28), (31, 23, 22)):
            oval(320+dx, y+dy, r, 17, CREAM)
        oval(318, y-11, 27, 25, JAM)
        oval(307, y-20, 8, 5, PINK, -30)
        oval(336, y-36, 16, 7, MINT, -32)
        oval(313, y-37, 11, 6, MINT, 30)
        for x, dy in ((301, -6), (318, -2), (332, -12)):
            oval(x, y+dy, 2, 3, CREAM)

    happy = mode in ("smile", "done")
    worried = mode in ("fault", "lost")
    focus = mode in ("focus", "puff", "swirl")
    blink = max(0, 1 - abs(t % 3.7 - 2.85) / .105)
    dx, dy = 6*sin(1.7*t), bob
    if mode == "look":
        dx, dy = 21 + 7*sin(t*3), 30 + bob
    if mode == "swirl":
        dx, dy = 28*cos(t*4), 15 + 17*sin(t*4)
    if mode == "done":
        dy = 10*sin(t*7)
        for i in range(12):
            v = (t*.48 + i*.39) % 1
            x = 35 + 570*((i*.618) % 1) + 12*sin(t*3+i)
            if abs(x-320) > 230 or v < .24 or v > .85:
                oval(x, 500*v-10, 5, 11, (MINT, GOLD, PINK)[i%3], i*80+t*90)

    for sign in (-1, 1):
        x, y = 320 + sign*151 + dx, 218 + dy
        blush = 320 + sign*207 + dx*.45
        cheek_y = 312 + dy*.5
        if not worried:
            radius = 45 + (9*sin(t*8) if mode == "puff" else 0)
            oval(blush, cheek_y, radius, 21, JAM)
            for d in (-17, 0, 17):
                stroke([(blush+d-3, cheek_y+6), (blush+d+3, cheek_y-6)], PINK, 5)
        if mode == "love":
            heart(x, y, 58 + 7*sin(t*6), PINK)
            glint(x-22, y-24, 11, CREAM)
        elif mode == "wow":
            glint(x, y, 51+6*sin(t*5), GOLD)
            glint(x+sign*66, y-41, 15, CREAM)
        elif happy:
            arc(x, y+13, 53, -46, CREAM, 26)
            if mode == "done":
                glint(320+sign*243, 151+sign*dy, 24+6*sin(t*6), GOLD)
        elif mode == "pause":
            arc(x, y, 51, 21, CREAM, 18)
        elif mode == "puff":
            stroke([(x+sign*34, y-31), (x-sign*30, y), (x+sign*34, y+31)], CREAM, 21)
        else:
            if focus or worried:
                slope = -1 if worried else 1
                brow = y - (94 if worried else 74)
                stroke([(x-sign*42, brow+14*slope), (x+sign*39, brow-14*slope)],
                       GOLD if worried else CREAM, 13)
            h = (49 if focus else 67) * (1-blink)
            oval(x, y, 46, max(8, h), CREAM)
            if h > 18:
                oval(x-4, y+2, 30, h*.75, INK)
                oval(x-15, y-h*.28, 11, 12, WHITE)
                oval(x+10, y+h*.35, 6, 6, GOLD)

    x, y = 320+dx*.5, 308+dy*.72
    if mode == "done":
        oval(x, y-10, 67, 64, CREAM)
        cv2.rectangle(im, (round(x-69), round(y-76)), (round(x+69), round(y-19)), INK, -1)
        stroke([(x-59, y-18), (x+59, y-18)], CREAM, 14)
        oval(x, y+8, 45, 33, JAM)
        oval(x, y+21, 30, 15, PINK)
        heart(405, 88+bob, 22, PINK)
    elif worried:
        arc(x, y+25, 41, -21, GOLD, 13)
    elif mode in ("puff", "look", "wow"):
        r = 20 + 4*sin(t*7)
        oval(x, y, r, r+5, CREAM)
        oval(x, y, r-10, r-6, INK)
    elif focus:
        arc(x, y, 36, 11, CREAM, 14)
        if mode == "swirl":
            glint(535, 96+bob, 19, MINT)
    else:
        for sign in (-1, 1):
            arc(x+sign*26, y, 26, 21 if happy else 17, CREAM, 14)
        if happy:
            heart(534, 113+bob, 23, PINK)
    if demo:
        cv2.putText(im, "DEMO", (22, 455), cv2.FONT_HERSHEY_SIMPLEX, .75, MINT, 2, AA)
    return im
