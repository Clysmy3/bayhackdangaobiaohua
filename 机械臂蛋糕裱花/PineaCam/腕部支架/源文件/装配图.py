"""对渲染图标注。剖面由真实三角面与径向平面相交得到，电机筒身用标称圆柱。"""

import json
import os
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import trimesh as tr
from PIL import Image, ImageDraw, ImageFont
from shapely.geometry import Polygon, box

TMP = Path(sys.argv[1])
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "图片"
OUT.mkdir(exist_ok=True)
NAVY = "#193441"
DUSK = "#526874"
TEAL = "#007d76"
MINT = "#119e92"
COPPER = "#b54d1d"
ORANGE = "#e17737"
PAPER = "#faf9f5"
RULE = "#d2dadb"
BLUE = "#375566"
FOLDER = Path(os.environ.get("CJK_FONTS", "/usr/share/fonts/opentype/noto"))
F = 2
pts = lambda v: tuple(round(p * F) for p in v)


@lru_cache(None)
def font(size, bold):
    weight = "Bold" if bold else "Regular"
    return ImageFont.truetype(str(FOLDER / f"NotoSansCJK-{weight}.ttc"), size * F, index=2)


def init(w, h):
    global image, draw, W, H
    W, H = w, h
    image = Image.new("RGB", (w * F, h * F), PAPER)
    draw = ImageDraw.Draw(image)


def text(x, y, s, size, c=NAVY, b=True, a="lm"):
    draw.text(pts((x, y)), s, fill=c, font=font(size, b), anchor=a)


def line(seq, c=RULE, width=2):
    draw.line([pts(p) for p in seq], fill=c, width=round(F * width), joint="curve")


def dot(x, y, r, c):
    draw.ellipse(pts((x - r, y - r, x + r, y + r)), fill=c)


def arrow(a, b, c, w=4, head=15):
    v = np.array(b) - a
    d = v / np.linalg.norm(v)
    d1 = np.array([-d[1], d[0]])
    p = np.array(b) - d * head
    line([a, p + d * 2], c, w)
    draw.polygon([pts(b), pts(p + d1 * head * 0.44), pts(p - d1 * head * 0.44)], fill=c)


def view(name, rect):
    im = Image.open(TMP / (name + ".png")).convert("RGBA")
    iw, ih = im.size
    l, t, r, b = im.getbbox()
    x0, y0, x1, y1 = rect
    scale = min((x1 - x0) / (r - l), (y1 - y0) / (b - t))
    width, height = (r - l) * scale, (b - t) * scale
    x = x0 + ((x1 - x0) - width) / 2
    y = y0 + ((y1 - y0) - height) / 2
    img = im.crop((l, t, r, b)).resize(pts((width, height)), Image.Resampling.LANCZOS)
    image.paste(img, pts((x, y)), img)
    proj = np.array(json.loads((TMP / (name + ".json")).read_text()))

    def point(p):
        q = proj[0] + np.array(p) @ (proj[1:] - proj[0]) / 100
        return np.array([x, y]) + (q * [iw, ih] - [l, t]) * scale

    return point


def label(end, via, caption, color=NAVY, side="left", size=27):
    start = list(via[-1])
    chain = [end] + via
    line(chain, PAPER, 6)
    line(chain, color, 2.5)
    dot(*end, 9, PAPER)
    dot(*end, 5, color)
    text(
        start[0] + (12 if side == "left" else -12),
        start[1] - 1,
        caption,
        size,
        color,
        True,
        "lm" if side == "left" else "rm",
    )


def head(i, title, sub):
    text(66, 59, "B601-RS     /     J5     +     PineaCam", 29, TEAL)
    text(W - 66, 59, f"M3 螺纹试配版     ·     {i:02}  /  05", 27, DUSK, True, "rm")
    text(62, 136, title, 59)
    text(W - 66, 145, sub, 30, DUSK, False, "rm")
    line([(66, 204), (W - 66, 204)], RULE, 2)


def foot(s):
    line([(66, H - 100), (W - 66, H - 100)], RULE, 2)
    text(66, H - 54, s, 28, DUSK, False)
    text(W - 66, H - 54, "尺寸单位  mm", 27, TEAL, True, "rm")


def finish(name):
    image.resize((W, H), Image.Resampling.LANCZOS).save(OUT / (name + ".png"), optimize=True)
    image.resize((1350, round(H / W * 1350)), Image.Resampling.LANCZOS).save(
        TMP / (name[0:2] + ".jpg"), quality=94
    )


def section(x, y, scale):
    # 取与 +Y 成 20° 的径向平面，避开螺孔和减重窗。放大图不穿过外圈螺丝。
    store = np.load(ROOT / "源文件/装配网格.npz")
    u = np.radians(20)
    radial = np.array([np.sin(u), np.cos(u), 0])
    n = np.cross(radial, [0, 0, 1])
    rmin, rmax, zmin, zmax = 17.8, 43.2, -23.0, 4.5
    region = box(rmin, zmin, rmax, zmax)
    xy = lambda r, z: (x + (r - rmin) * scale, y + (zmax - z) * scale)

    def paint(poly, col, edge):
        q = poly.intersection(region)
        if q.is_empty:
            return
        for g in getattr(q, "geoms", [q]):
            points = [pts(xy(r, z)) for r, z in g.exterior.coords]
            draw.polygon(points, fill=col)
            draw.line(points, fill=edge, width=3, joint="curve")

    def cad(name, color, outline):
        if name == "A302":
            m = tr.load_mesh(TMP / "ref/A302.stl")
        else:
            m = tr.Trimesh(store[name + "_v"], store[name + "_f"])
        for curve in m.section(plane_normal=n, plane_origin=[0, 0, 0]).discrete:
            paint(Polygon(np.column_stack([curve @ radial, curve[:, 2]])).buffer(0), color, outline)

    paint(box(0, -55, 28.5, -3), "#ced9dd", "#80949d")
    cad("A302", "#f0d2a5", "#9f7642")
    cad("B_R", MINT, TEAL)
    cad("A", BLUE, NAVY)
    line([xy(29.20, -15), xy(31.2, -15)], "#dd4827", 8)
    text(*xy(27, 2.45), "A    底托", 31, "white", True, "mm")
    text(*xy(35.2, -6), "B", 38, "white", True, "mm")
    text(*xy(35.2, -8), "夹脚", 29, "white", True, "mm")
    text(*xy(23.2, -1.45), "原盖", 30, "#76471c", True, "mm")
    text(*xy(22.7, -8.5), "电机筒身", 29, BLUE, True, "mm")
    text(*xy(22.7, -10.1), "Ø57", 27, BLUE, False, "mm")
    # 标注真正的承力接触带，尺寸为半径差，不含原盖倒角。
    label(xy(30.2, -15), [xy(26.4, -17.9), xy(24.9, -17.9)], "扣住下沿", COPPER, "right", 27)
    for r in [29.2, 31.2]:
        line([xy(r, -19.25), xy(r, -21.95)], NAVY, 1.7)
    arrow(xy(27.9, -21.25), xy(29.2, -21.25), NAVY, 2, 10)
    arrow(xy(33.0, -21.25), xy(31.2, -21.25), NAVY, 2, 10)
    text(*xy(33.35, -21.25), "2.00 mm", 28, NAVY)
    return xy


def overview():
    init(2180, 1350)
    head(1, "松果 CAM 的可拆式腕部支架", "原盖四颗沉头螺钉保持原位，无需钻孔或粘接")
    for x, t, c in [(66, "相机立装", NAVY), (714, "底托与夹脚分解", NAVY), (1514, "电机盖局部剖面", NAVY)]:
        text(x, 266, t, 37, c)
    view("hero", (52, 330, 642, 1032))
    low = view("lower", (693, 318, 1447, 1015))
    for s in [-1, 1]:
        arrow(low([8, s * 49, -31]), low([8, s * 28, -31]), TEAL, 5, 18)
    section(1515, 340, 23.0)
    for x, t1, t2, c in [
        (66, "两颗 HM3 × 6 从左右锁紧压臂", "屏幕朝夹爪，软垫压在机壳上。", COPPER),
        (714, "外圈用三颗 26 和一颗 12", "螺丝穿过底托，直接拧进夹脚的 M3 内螺纹。", TEAL),
        (1514, "夹脚向内托住原盖下沿", "夹脚内缘与电机筒身相隔 0.70 mm。", TEAL),
    ]:
        text(x, 1108, t1, 32, c)
        text(x, 1171, t2, 28, DUSK, False)
    foot("先断电试配。原盖是线缆固定件，图示尺寸来自参考模型，尚未验证实物承载。")
    finish("01-固定原理与剖面")


def lower():
    init(2180, 1460)
    head(2, "从原盖下沿锁住底托", "三颗 M3 × 26   ·   一颗 HM3 × 12   ·   夹脚自带右旋内螺纹")
    for x, t in [(66, "1   对准原盖"), (782, "2   从两侧推入夹脚"), (1500, "3   从上方拧入四颗螺丝")]:
        text(x, 273, t, 35)
    stock = view("stock", (98, 393, 609, 964))
    seat = view("seat", (766, 390, 1376, 970))
    under = view("under", (1490, 385, 2105, 979))
    label(stock([13.435, -13.435, -0.2]), [(141, 513), (110, 513)], "原螺钉", NAVY, "right", 24)
    label(stock([31, 0, -8]), [(581, 726), (603, 726)], "线口", NAVY, "left", 25)
    label(seat([18.5, -34, 5.9]), [(785, 817), (765, 817)], "左前 12", COPPER, "right", 25)
    label(seat([13.435, 13.435, 8]), [(1308, 577), (1330, 577)], "观察孔", NAVY, "left", 25)
    label(under([18.5, -34, -19]), [(1658, 1006), (1685, 1006)], "底部留空", TEAL, "left", 26)
    groups = [
        (
            66,
            [
                "支撑腕部，确认盖外径约 63，",
                "盖高约 15，下方筒身外径约 57。",
                "底托箭头朝夹爪。四个观察孔",
                "分别与原盖螺钉对正。",
            ],
        ),
        (
            782,
            [
                "两片夹脚相同，转半圈分列两边。",
                "有牙的一端向上，勾边朝内。",
                "两片夹脚先略低于下沿，水平推入。",
                "凸台两边留出前后插头的位置。",
            ],
        ),
        (
            1500,
            [
                "左前沉孔只用 12，其余三孔用 26。",
                "托住夹脚，四处都对上牙，再对角",
                "逐步收紧。上下件设计间隙 0.60，",
                "切勿拧到两件贴死。",
            ],
        ),
    ]
    for x, rows in groups:
        for j, s in enumerate(rows):
            text(x, 1090 + j * 56, s, 30, NAVY, False)
    foot("确认两片夹脚都扣住下沿，轻推不松脱、不绕盖转动，插头和线束没有受力。")
    finish("02-外夹安装")


def upper():
    init(2180, 1460)
    head(3, "从左右两侧锁住压臂", "两颗 HM3 × 6   ·   两片无胶软垫   ·   从外向内拧")
    rear = view("rear", (80, 259, 1088, 1317))
    label(rear([-17, 24.2, 82]), [(300, 326), (213, 326)], "压臂", COPPER, "right", 30)
    label(rear([3, -23.6, 66]), [(913, 477), (959, 477)], "软垫", TEAL, "left", 30)
    label(rear([-16, 30.25, 15.6]), [(339, 814), (232, 814)], "侧耳", NAVY, "right", 30)
    label(rear([-16, -56, 15.6]), [(1065, 613), (1065, 562)], "6 mm", "#265f99", "right", 28)
    for sign in [-1, 1]:
        arrow(rear([-16, sign * 46.5, 15.6]), rear([-16, sign * 34, 15.6]), "#286db3", 4, 16)
    line([(1132, 283), (1132, 1283)])
    steps = [
        (
            "1   机身落座",
            ["屏幕朝向夹爪，底边放入底托两端的侧挡之间。", "从正面看，左侧是按键，右侧是 USB 接口。"],
        ),
        (
            "2   垫住机壳，插入压臂",
            ["每根压臂的顶槽内放一片 3.5 × 6 × 1.5 的软垫。", "沿机身背面向下插，先让压臂脚坐到底槽内。"],
        ),
        (
            "3   从两侧拧入短螺丝",
            ["左右各用一颗 HM3 × 6，先穿过 2 mm 厚的侧耳，", "再拧进橙色压臂约 4 mm。用手轻拧，贴合即停。"],
        ),
        (
            "4   检查和拆卸",
            [
                "确认软垫落在外壳上，玻璃没有受压，按键能回弹。",
                "拆相机时托住机身，只松两颗短螺丝，先拔压臂。",
            ],
        ),
    ]
    for i, (title, rows) in enumerate(steps):
        y = 346 + i * 251
        text(1210, y, title, 37, TEAL)
        for j, t in enumerate(rows):
            text(1210, y + 77 + 60 * j, t, 31, NAVY, False)
    foot("不要靠螺丝强拉压臂就位。遇到干涉、白化、玻璃受力或滑牙时，先拆下复测。")
    finish("03-相机锁紧与拆卸")


GOLD = "#bf7514"
SKY = "#28699d"
PALETTE = {
    "A": (BLUE, NAVY),
    "B": ("#3ba89e", "#00776f"),
    "C": ("#ed955e", "#ae5325"),
    "M26": ("#becdd6", "#41596c"),
    "M12": ("#f7bf54", "#9c5e0f"),
    "M6": ("#8fc5ef", "#265982"),
}


def axial_section(fastener, center, region):
    """按螺丝轴剖开实际装配网格。用奇偶规则保留螺孔、内六方及内外牙间的空隙。"""
    store = np.load(ROOT / "源文件/装配网格.npz")
    side = fastener == "M6_R"
    normal = [1, 0, 0] if side else [0, 1, 0]
    origin = [-16 + 0.0007, 0, 0] if side else [0, (-34 if fastener == "M12_LF" else 34) + 0.0007, 0]
    other = "C_R" if side else ("B_L" if fastener == "M12_LF" else "B_R")
    for k in ("A", other, fastener):
        g = tr.Trimesh(store[k + "_v"], store[k + "_f"])
        cut = g.section(plane_normal=normal, plane_origin=origin)
        fill, stroke = PALETTE[k.split("_")[0]]
        area = Polygon()
        for curve in cut.discrete:
            assert np.linalg.norm(curve[0] - curve[-1]) < 0.002
            pts2d = curve[:, [1, 2]] if side else (curve[:, [0, 2]] - [18.5, 0])
            area = area.symmetric_difference(Polygon(pts2d).buffer(0))
        clipped = area.intersection(box(*region))
        assert clipped.area > 1.0
        for part in getattr(clipped, "geoms", [clipped]):
            if part.geom_type != "Polygon":
                continue
            for ring, ink in [(part.exterior, fill)] + [(h, PAPER) for h in part.interiors]:
                points = [pts(center(*xy)) for xy in ring.coords]
                draw.polygon(points, fill=ink)
                draw.line(points, fill=stroke, width=2, joint="curve")


def screws():
    init(2180, 1510)
    head(4, "六颗螺丝的孔位与剖面", "M3 × 0.5 右旋   ·   螺丝穿过底托，拧入夹脚或压臂")
    line([(1030, 253), (1030, 1360)])
    text(66, 267, "正对屏幕，从上往下看", 35)
    top = view("plan", (184, 318, 894, 836))
    for s in (1, -1):
        for x in (18.5, -18.5):
            short = s < 0 and x > 0
            cx, cy = top((x, s * 34, 6))
            color = GOLD if short else NAVY
            end = 174 if s < 0 else 903
            label((cx, cy), [(end, cy)], "12" if short else "26", color, "right" if s < 0 else "left", 40)
    arrow((540, 747), (540, 822), NAVY, 5, 18)
    text(540, 861, "前  ·  朝夹爪", 28, NAVY, True, "mm")
    line([(66, 910), (964, 910)])
    text(66, 973, "侧面两颗  HM3 × 6", 35, SKY)
    text(965, 973, "左右各一颗，朝机身拧", 26, DUSK, False, "rm")
    axis = lambda y, z: (168 + (y - 21.25) * 47.5, 1180 - (z - 15.6) * 47.5)
    axial_section("M6_R", axis, (21.25, 12.44, 33.6, 18.76))
    text(248, 1075, "C", 32, NAVY, True, "mm")
    text(548, 1075, "A", 30, "white", True, "mm")
    arrow((930, 1180), (785, 1180), SKY, 6, 22)
    text(514, 1360, "穿过 2 mm 侧耳，伸入橙色压臂 4 mm", 28, SKY, True, "mm")
    for x, screw, title, col in [
        (1321, "M12_LF", "左前   ·   HM3 × 12", GOLD),
        (1870, "M26_RF", "另三处   ·   M3 × 26", NAVY),
    ]:
        text(x, 267, title, 35, col, True, "mm")
        xy = lambda u, z: (x + u * 27.5, 342 + (11 - z) * 27.5)
        axial_section(screw, xy, (-5.35, -19, 5.35, 11.1))
        text(*xy(-4.35, 1.52), "A", 30, "white", True, "mm")
        text(*xy(-4.27, -5.25), "B", 30, "white", True, "mm")
        z = 3 if screw == "M12_LF" else 8
        tip = -9 if z == 3 else -18
        t = x + 184
        for edge in [z, tip]:
            u, v = xy(2.8 if edge == z else 1.25, edge)
            line([(u, v), (t + 14, v)], PAPER, 4)
            line([(u, v), (t + 14, v)], NAVY, 1.25)
        y1, y2 = xy(0, z)[1], xy(0, tip)[1]
        arrow((t, (y1 + y2) / 2 - 25), (t, y1), NAVY, 2, 12)
        arrow((t, (y1 + y2) / 2 + 25), (t, y2), NAVY, 2, 12)
        text(t, (y1 + y2) / 2, "12" if z == 3 else "26", 29, col, True, "mm")
        rows = (
            ("标有 12 的平底沉孔", "沉深 5，头下剩 3", "螺杆伸入夹脚 8.4")
            if z == 3
            else ("三个普通通孔", "螺杆伸入夹脚 17.4", "末端距夹脚底面 1.0")
        )
        for j, row in enumerate(rows):
            text(x, 1230 + j * 56, row, 30 if j == 0 else 28, col if j == 0 else DUSK, j == 0, "mm")
    foot("A 是底托，B 是夹脚，C 是压臂。夹脚上段有牙，下段留给长杆通过。请勿把 26 拧进标有 12 的沉孔。")
    finish("04-螺丝孔位与牙型剖面")


def printing():
    init(2180, 1460)
    head(5, "先试两个孔，再打五件", "0.4 mm 喷嘴   ·   0.10 mm 层高   ·   100% 原尺寸   ·   内孔不加支撑")
    line([(1068, 250), (1068, 1315)])
    text(66, 266, "试片   /   25 × 12 × 10", 36)
    text(1122, 266, "正式打印盘   /   共五件", 36)
    detail = view("trial", (200, 330, 850, 1070))
    label(detail((6, 6, 22)), [(304, 460), (254, 460)], "12 mm", GOLD, "right", 31)
    label(detail((19, 6, -8)), [(812, 985), (856, 985)], "6 mm", SKY, "left", 31)
    label(detail((10, 6, 9.8)), [(277, 591), (222, 591)], "一道槽", TEAL, "right", 29)
    label(detail((15.2, 6, 9.8)), [(742, 590), (817, 590)], "两道槽", TEAL, "left", 29)
    plate = view("plate", (1250, 335, 2000, 1063))
    label(plate((49, 164, 9)), [(1268, 419), (1231, 419)], "C-L", COPPER, "right", 28)
    label(plate((117, 166, 9)), [(1889, 405), (1937, 405)], "C-R", COPPER, "left", 28)
    label(plate((60, 59, 8)), [(1279, 978), (1205, 978)], "A", NAVY, "right", 30)
    label(plate((140, 98, 18.4)), [(2017, 685), (2046, 685)], "B", TEAL, "left", 30)
    label(plate((140, 61, 18.4)), [(2017, 904), (2046, 904)], "B", TEAL, "left", 30)
    for x, rows in [
        (
            66,
            [
                "一道槽旁的孔模拟夹脚，从有标记的上面拧入 12。",
                "两道槽旁的孔模拟压臂，从贴着打印板的一面拧入 6。",
                "手动试进，再退出。卡死、空转或掉屑都要先处理。",
            ],
        ),
        (
            1122,
            [
                "底托平放，两片夹脚勾边朝下。左右压臂分别侧躺。",
                "六个有牙的孔都要竖着打。不要镜像，也不要缩放。",
                "3MF 已排好五件。试片是单独的 STL，不在这一盘里。",
            ],
        ),
    ]:
        for i, row in enumerate(rows):
            text(x, 1137 + 66 * i, row, 30, NAVY if i < 2 else TEAL, i == 2)
    foot("试片和正式件请用同一种材料和切片设置。通过手拧试验只能说明螺纹配合合适，承载和防松还需实测。")
    finish("05-试片与打印方向")


if __name__ == "__main__":
    overview()
    lower()
    upper()
    screws()
    printing()
