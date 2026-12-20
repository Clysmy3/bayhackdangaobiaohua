"""J5 外抱支架。单位 mm，顶盖平面中心为零，X 朝夹爪，Y 为看屏时的右，Z 向上。"""

from functools import lru_cache
from math import sqrt
from pathlib import Path

import cadquery as cq

from 螺纹 import RELIEF, cone, screw_form
from 螺纹 import cylinder as cyl

ROOT = Path(__file__).resolve().parents[1]
# 盖子、机筒、接线凸台，和 CAM 外壳。按实测改这组数再重新验算。
LID_R, BODY_R, LID_H, BOSS_Y = 31.5, 28.5, 15.0, 14.5
WIDTH, THICK, HEIGHT = 66.25, 21.15, 49.72
BASE, HOOK_GAP = 8.0, 0.60
X, Y = 18.5, 34.0  # 4 × M3 竖向拉紧
POST_Y, PIN_Z, PIN_X = 23.25, 15.6, -16.0  # 2 × M3 由左右外侧锁压臂
HOLE = 3.5
SHORT_Z = 3.0  # 左前唯一沉台的承压面。Ø6.6 深5.0，HM3×12。
EAR_FACE = POST_Y + 5.0
SEAT_Y = EAR_FACE + 2.0  # 后耳改为 L 形，侧边局部只留 2。
THREAD_END = -9.5
LONG = 26
SHORT = 12
REAR = 6
LIP_R, BARREL_R = BODY_R + 0.70, LID_R + 0.45
SIDE_GAP = 0.48
TOP = BASE + HEIGHT
# 装好时，软垫只压在实体外壳上。压臂脚坐到底，螺丝不直接给屏幕施力。
PAD_H = 1.18
SKIN = THICK / 2 + 0.425
W = cq.Workplane


def slab(x0, x1, y0, y1, z0, z1, radius=0):
    o = W("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))
    return o.edges("|Z").fillet(radius) if radius else o


def hexagon(af, z0, z1):
    return W("XY", origin=(0, 0, z0)).polygon(6, 2 * af / sqrt(3)).extrude(z1 - z0)


def transverse(s, sign):
    # 指向外侧的局部 +Z。只镜像无牙毛坯，左右均用旋转后的右旋刀体。
    return s.rotate((0, 0, 0), (1, 0, 0), -90 * sign).translate((PIN_X, sign * EAR_FACE, PIN_Z))


def at(s, x, y):
    return s.translate((x, y, 0))


def across(s):
    return s.mirror("XZ")


def xz(points, y0, y1):
    return W("XZ", origin=(0, y1, 0)).polyline(points).close().extrude(y1 - y0)


def base():
    # 在前后接头处收腰，四个观察窗对原盖螺钉。箭头标明屏幕方向。
    half = [
        (19.6, 0),
        (19.6, 15),
        (24.2, 26),
        (24.2, 39.2),
        (-23.7, 39.2),
        (-25.5, 33.5),
        (-25.5, 16.8),
        (-19.6, 10.5),
        (-19.6, 0),
    ]
    outline = half[1:-1] + [(x, -y) for x, y in reversed(half[1:-1])]
    a = W("XY").polyline(outline).close().extrude(BASE).edges("|Z").fillet(3.5)
    # 后耳为 L 形。侧壁 2 mm，后肋接住根部，压臂脚插入 2.4 深的底槽。
    rear = slab(-24.6, -21.30, 17.65, SEAT_Y, BASE, 18.80).edges("|X and >Z and <Y").fillet(2.5)
    ear = slab(-24.6, -11.20, EAR_FACE, SEAT_Y, BASE, 20.70).edges("|Y and >Z").fillet(2.5)
    ear = ear.union(rear)
    seat = slab(-21.30, -SKIN + 0.35, POST_Y - 5.40, EAR_FACE, BASE - 2.4, BASE + 1)
    # 前沿两处小台阶挡外壳，玻璃和发光面前方后退让空。长边两端各一个侧挡。
    tip = (
        xz(
            [
                (SKIN, BASE),
                (15.6, BASE),
                (15.6, BASE + 2.9),
                (14.35, BASE + 4.15),
                (SKIN + 0.72, BASE + 4.15),
                (SKIN + 0.72, BASE + 1.3),
                (SKIN, BASE + 1.3),
            ],
            19.1,
            28.4,
        )
        .edges("|Z and >X")
        .fillet(1.25)
    )
    side = slab(0.25, 9.85, WIDTH / 2 + SIDE_GAP, WIDTH / 2 + SIDE_GAP + 3.85, BASE, BASE + 6.4, 1.35)
    side = side.edges(">Z").chamfer(0.55)
    for piece in (ear, tip, side):
        a = a.union(piece).union(across(piece))
    for cut in (seat, transverse(cyl(HOLE / 2 + 0.075, -1, 4), 1)):
        a = a.cut(cut).cut(across(cut))
    for i in (1, -1):
        for j in (1, -1):
            a = a.cut(at(cyl(HOLE / 2, -1, BASE + 1), i * X, j * Y))
            a = a.cut(at(cyl(3.60, -1, BASE + 1), i * 19 / sqrt(2), j * 19 / sqrt(2)))
    # 底部开槽、1/4 孔、后盖散热与减重让位。
    a = a.cut(at(cyl(5.0, -1, BASE + 1), 1.025, 0))
    # 正对显示屏看时的左前角。用实体沉台和凹刻数字辨认唯一的短竖螺丝。
    a = a.cut(at(cyl(3.30, SHORT_Z, BASE + 1), X, -Y))
    for x0, x1, y0, y1 in [
        (10.65, 14.55, -36.10, -35.40),
        (10.65, 11.35, -34.25, -31.3),
        (10.65, 12.95, -32.00, -31.30),
        (12.25, 12.95, -34.25, -31.30),
        (12.25, 14.55, -34.25, -33.55),
        (13.85, 14.55, -34.25, -31.30),
    ]:
        a = a.cut(slab(x0, x1, y0, y1, BASE - 0.55, BASE + 1))
    for slot in (
        slab(-5.65, 0.05, 10.0, 27.4, -1, BASE + 1, 1.6),
        slab(-8.5, 8.5, 30.0, 33.0, -1, BASE + 1, 1.45),
    ):
        a = a.cut(slot).cut(across(slot))
    arrow = [(8.0, 1.25), (12.0, 1.25), (12.0, 3.55), (16.0, 0), (12.0, -3.55), (12.0, -1.25), (8.0, -1.25)]
    a = a.cut(W("XY", origin=(0, 0, BASE - 0.8)).polyline(arrow).close().extrude(2))
    return a


def shoe_blank():
    # 由 +Y 水平推入，压紧时 B 顶仍低于 A。两端的平面夹住线缆凸台的侧面。
    z0, z1 = -LID_H - 4.0, -HOOK_GAP
    b = cyl(38.15, z0, z1).intersect(slab(-32.4, 32.4, BOSS_Y + 0.55, 48, z0, z1))
    b = b.edges("|Z").fillet(1.2)
    for x in (X, -X):
        b = b.union(at(cyl(5.50, z0, z1), x, Y))
    # 过渡圆角只落在外侧，保持内壁和止转平面的配合尺寸。
    edges = [e for e in b.edges("|Z").vals() if 24 < e.Center().y < 38 and abs(e.Center().x) > 4]
    b = b.newObject(edges).fillet(2.0)
    b = b.cut(cyl(LIP_R, z0 - 1, 1)).cut(cyl(BARREL_R, -LID_H, 1))
    inner = [
        e
        for e in b.edges("%CIRCLE").vals()
        if abs(e.radius() - BARREL_R) < 0.001 and abs(e.Center().z + LID_H) < 0.001
    ]
    b = b.newObject(inner).fillet(0.45)
    # 下段仅让长杆通过。两端导角内侧为螺纹工作段，无六角螺母仓。
    for x in (X, -X):
        b = b.cut(at(shoe_relief(), x, Y))
    return b


def shoe_relief():
    return (
        cyl(1.85, -21, THREAD_END)
        .union(cone(1.85, 1.25, THREAD_END, THREAD_END + 0.6))
        .union(cone(1.25, 2.05, -HOOK_GAP - 0.55, -HOOK_GAP + 0.25))
    )


def shoe(threaded=True, relief=RELIEF):
    b = shoe_blank()
    tool = screw_form(True, -11.0, 0.5, relief) if threaded else cyl(1.6, -11, 1.0)
    for x in (X, -X):
        b = b.cut(at(tool, x, Y), clean=False)
    return b


def keeper_blank():
    # 侧放打印，根部与悬臂在同一层内。中段退后，给后壳散热片留空。
    hi = TOP + 0.58
    profile = [
        (-21, BASE - 2.4),
        (-SKIN, BASE - 2.4),
        (-SKIN, 18),
        (-13.45, 22),
        (-13.45, TOP - 10),
        (-SKIN, TOP - 6.5),
        (-SKIN, hi),
        (SKIN, hi),
        (SKIN, TOP - 1.3),
        (SKIN + 0.72, TOP - 1.3),
        (SKIN + 0.72, TOP - 4.15),
        (14.00, TOP - 4.15),
        (15.35, TOP - 2.8),
        (15.35, TOP + 4.55),
        (13.10, TOP + 6.8),
        (-17.4, TOP + 6.8),
        (-21, TOP + 3.2),
    ]
    c = xz(profile, POST_Y - 5, POST_Y + 5)
    at = [e for e in c.edges("|Y").vals() if abs(e.Center().x + 13.45) < 0.01]
    c = c.newObject(at).fillet(4.0)
    # 让出顶面按键和卡口。避让区外侧保留连续抗弯截面。
    cut = slab(-9.7, -0.12, 17.0, 24.95, TOP - 1, TOP + 9, 0.95)
    c = c.cut(cut)
    c = c.cut(slab(1.45, 5.35, 20.30, 26.70, TOP - 1, TOP + PAD_H))
    # 安装时从外侧拧入。侧躺打印时孔轴竖直，入口倒角同时让开首层。
    for mouth in (cone(1.25, 1.95, -0.50, 0.20), cone(1.95, 1.25, -10.20, -9.50)):
        c = c.cut(transverse(mouth, 1))
    return c


def keeper(sign=1, threaded=True, relief=RELIEF):
    raw = keeper_blank()
    c = raw if sign == 1 else across(raw)
    tool = screw_form(True, -11.0, 0.5, relief) if threaded else cyl(1.6, -11.0, 1.0)
    return c.cut(transverse(tool, sign), clean=False)


def head():
    # 内六角圆柱头。头下 z=0，螺杆朝 -Z。
    return cyl(2.75, 0, 3).edges(">Z").fillet(0.25).cut(hexagon(2.50, 1.5, 4))


def stem_limit(length):
    tip = 1.163 if length == SHORT else 1.15
    h = 1.55 - tip
    return cone(tip, 1.55, -length, -length + h).union(cyl(1.55, -length + h, 0))


@lru_cache(None)
def screw(length, threaded=True):
    if threaded:
        stem = screw_form(False, -length - 1.0, 1.0).intersect(stem_limit(length), clean=False)
    else:
        stem = cyl(1.50, -length, 0).edges("<Z").chamfer(0.35)
    return head().union(stem, clean=False)


def fasteners():
    """局部原点为头下承压面。转动夹脚 180° 时同步转动螺丝，保持相位。"""
    for sign, side in ((1, "R"), (-1, "L")):
        for x, label in ((X, "F"), (-X, "B")):
            short = side + label == "LF"
            length, z = (SHORT, SHORT_Z) if short else (LONG, BASE)
            # z 相位按整圈设计。移动座面时仍需对齐螺纹。
            yield f"M{length}_{side}{label}", length, (x, sign * Y, z), (0, 0, 0 if sign == 1 else 180)
        yield "M6_" + side, REAR, (PIN_X, sign * SEAT_Y, PIN_Z), (-90 * sign, 0, 0)


def locate(shape, p, r):
    for axis, deg in zip(((1, 0, 0), (0, 1, 0), (0, 0, 1)), r):
        if deg:
            shape = shape.rotate((0, 0, 0), axis, deg)
    return shape.translate(p)


def pad_at(sign):
    pad = slab(1.65, 5.15, 20.5, 26.5, TOP, TOP + PAD_H)
    return pad if sign == 1 else across(pad)


def parts(threaded=True):
    a, b = base(), shoe(threaded)
    yield "A", a
    for sign, side in ((1, "R"), (-1, "L")):
        # 禁止镜像带螺纹的实体。两片 B 是同一件绕 Z 轴转半圈。
        yield "B_" + side, b if sign == 1 else b.rotate((0, 0, 0), (0, 0, 1), 180)
        yield "C_" + side, keeper(sign, threaded)
        yield "Pad_" + side, pad_at(sign)
    for name, length, p, r in fasteners():
        yield name, locate(screw(length, threaded), p, r)


COLORS = {
    "A": "#38505d",
    "B": "#159e95",
    "C": "#ef884b",
    "Pad": "#273e47",
    "M26": "#d4dde1",
    "M12": "#e4a02d",
    "M6": "#79b2df",
}

if __name__ == "__main__":
    for name, obj in parts():
        print(name, round(obj.val().Volume(), 3), obj.val().isValid(), len(obj.solids().vals()), flush=True)
