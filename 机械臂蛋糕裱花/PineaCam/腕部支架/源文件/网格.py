"""从实体毛坯和等角离散螺纹生成打印网格。与 STEP 的螺旋扫掠使用相同牙型、起始相位及公差。"""

from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import trimesh as tr

from 支架 import (
    EAR_FACE,
    PIN_X,
    PIN_Z,
    X,
    Y,
    across,
    base,
    cone,
    cyl,
    fasteners,
    head,
    keeper_blank,
    pad_at,
    shoe_blank,
    slab,
    stem_limit,
)
from 螺纹 import RELIEF, threaded_mesh


def mesh(obj):
    with TemporaryDirectory() as folder:
        path = Path(folder) / "blank.stl"
        assert obj.val().exportStl(str(path), tolerance=0.008, angularTolerance=0.13, relative=False)
        g = tr.load_mesh(path)
        assert g.is_volume
        return g


def place(m, position, angles=(0, 0, 0)):
    t = tr.transformations.euler_matrix(*np.deg2rad(angles))
    t[:3, 3] = position
    return m.copy().apply_transform(t)


def cut(block, *tools):
    return tr.boolean.difference([block, *tools], engine="manifold")


def axial(inner=RELIEF):
    return threaded_mesh(True, -11.0, 0.5, relief=inner)


def b_mesh(inner=RELIEF):
    tool = axial(inner)
    return cut(mesh(shoe_blank()), *[place(tool, (x, Y, 0)) for x in (X, -X)])


def c_mesh(sign, inner=RELIEF):
    c = keeper_blank()
    return cut(
        mesh(c if sign == 1 else across(c)),
        place(axial(inner), (PIN_X, sign * EAR_FACE, PIN_Z), (-90 * sign, 0, 0)),
    )


@lru_cache(None)
def shaft(length):
    external = threaded_mesh(False, -length - 1.0, 1.0)
    # 先合并圆柱与头部，再按头下长度、尖端倒角截取牙形。
    h = mesh(head())
    seg = tr.boolean.intersection([mesh(stem_limit(length)), external], engine="manifold")
    return tr.boolean.union([h, seg], engine="manifold")


def printable_meshes():
    yield "A", mesh(base())
    b = b_mesh()
    for sign, side in ((1, "R"), (-1, "L")):
        yield "B_" + side, b.copy() if sign == 1 else place(b, (0, 0, 0), (0, 0, 180))
        yield "C_" + side, c_mesh(sign)
        yield "Pad_" + side, mesh(pad_at(sign))
    for name, length, p, r in fasteners():
        yield name, place(shaft(length), p, r)


def coupon(relief=RELIEF):
    """同盘方向用的双孔样片。B 孔从顶面试，C 孔从贴床面试。"""
    plate = slab(0, 25, 0, 12, 0, 10, 1.7)
    plate = plate.cut(cone(1.25, 2.05, 9.45, 10.25).translate((6, 6, 0)))
    plate = plate.cut(cyl(1.85, -1, 1.1).translate((6, 6, 0)))
    plate = plate.cut(cone(1.85, 1.25, 1.1, 1.7).translate((6, 6, 0)))
    for inlet in (cone(1.25, 1.95, -0.5, 0.2), cone(1.95, 1.25, -10.20, -9.50)):
        plate = plate.cut(inlet.rotate((0, 0, 0), (1, 0, 0), 180).translate((19, 6, 0)))
    # B 附近一道槽，C 两道槽。平打并保持两个孔都竖直。
    for x in [10.0, 13.75, 15.2]:
        plate = plate.cut(slab(x - 0.38, x + 0.38, 4.0, 8.0, 9.45, 11))
    b = place(axial(relief), (6, 6, 10))
    c = place(axial(relief), (19, 6, 0), (180, 0, 0))
    return cut(mesh(plate), b, c)


if __name__ == "__main__":
    for k, m in [("coupon", coupon()), *printable_meshes()]:
        print(k, m.is_volume, m.body_count, len(m.vertices), len(m.faces), round(m.volume, 3), flush=True)
