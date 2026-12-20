"""M3×0.5 右旋。STEP 用 60° 梯形牙沿螺旋线扫掠，打印网格用相同牙形沿螺旋线等角离散。"""

import math
from functools import lru_cache

import cadquery as cq
import numpy as np
import trimesh as tr

PITCH = 0.50
MAJOR = 1.50
RELIEF = 0.10  # 打印内牙径向让位，单位 mm。仅作试配起点。
H = math.sqrt(3) * PITCH / 2
W = cq.Workplane


def radii(female, relief=RELIEF):
    """ISO 公制基本牙形。外螺纹根部用截平代替圆弧。返回根、顶半径和半牙底宽。"""
    hi = MAJOR + (relief if female else 0.0)
    lo = hi - H * (5 / 8 if female else 17 / 24)
    return lo, hi, (PITCH / 16 + (hi - lo) / math.sqrt(3))


def cylinder(r, a, b):
    return W("XY", origin=(0, 0, a)).circle(r).extrude(b - a)


def cone(r1, r2, a, b):
    return W("XY").newObject([cq.Solid.makeCone(r1, r2, b - a, (0, 0, a))])


@lru_cache(None)
def screw_form(female, a, b, relief=RELIEF):
    """相位以局部 +X 处 z=0 的牙顶中线为准，+Z 为螺丝头方向。"""
    lo, hi, half = radii(female, relief)
    extra = 0.035 if female else 0.021
    span = half + extra / math.sqrt(3)
    profile = [(lo - extra, -span), (hi, -PITCH / 16), (hi, PITCH / 16), (lo - extra, span)]
    assert span < PITCH / 2 and math.isclose(a / PITCH, round(a / PITCH))
    spiral = cq.Wire.makeHelix(PITCH, b - a, (lo + hi) / 2, center=(0, 0, a), lefthand=False)
    tooth = (
        W("XZ", origin=(0, 0, a))
        .polyline(profile)
        .close()
        .sweep(spiral, isFrenet=True, combine=False, clean=False)
    )
    return cylinder(lo, a - 0.5, b + 0.5).union(tooth, clean=False)


def threaded_mesh(female, a, b, segments=60, relief=RELIEF):
    """牙侧采用沿母线的三角形，避免跨牙长三角。两端封盖在工件之外，由实际孔口截断。"""
    lo, hi, half = radii(female, relief)
    assert math.isclose(a / PITCH, round(a / PITCH)) and segments % 4 == 0
    profile = [(-half, lo), (-PITCH / 16, hi), (PITCH / 16, hi), (half, lo)]
    turns = int(round((b - a) / PITCH))
    count = 4 * turns
    sequence = [(lo, a - PITCH)]
    sequence.extend((r, a + j * PITCH + z) for j in range(turns) for z, r in profile)
    sequence.append((lo, b + PITCH))
    # 每圈最后一列的牙形接到起列的后一圈。两端用独立平面圆环封口。
    count += 2
    theta = np.arange(segments) * 2 * math.pi / segments
    r, z = np.array(sequence).T
    levels = np.tile(z, (segments, 1))
    levels[:, 1:-1] += PITCH * np.arange(segments)[:, None] / segments
    v = np.stack([np.cos(theta)[:, None] * r, np.sin(theta)[:, None] * r, levels], axis=-1).reshape(-1, 3)
    low = len(v)
    v = np.vstack((v, [0, 0, a - PITCH], [0, 0, b + PITCH]))
    f = []
    for i in range(segments - 1):
        for j in range(count - 1):
            m = i * count + j
            n = m + count
            f.extend([[m, n, n + 1], [m, n + 1, m + 1]])
    # 封闭缝合面。最下面与最上面一圈在实体外，允许在那里平顺收尾。
    start = (segments - 1) * count
    for j in range(1, count - 6):
        f.extend([[start + j, j + 4, j + 5], [start + j, j + 5, start + j + 1]])
    f.append([start, 0, start + 1])
    for j in range(5):
        f.append([start + 1, j, j + 1])
    for j in range(count - 6, count - 1):
        f.append([start + j, count - 2, start + j + 1])
    f.append([start + count - 1, count - 2, count - 1])
    for i in range(segments):
        m = i * count
        n = ((i + 1) % segments) * count
        f.extend([[low, n, m], [low + 1, m + count - 1, n + count - 1]])
    obj = tr.Trimesh(v, np.array(f), process=False)
    assert obj.is_volume and obj.euler_number == 2
    return obj
