"""实体、装入路径、工具和线口检查。以毫米计，命令行参数为原件.py 的输出目录。"""

import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import trimesh as tr

from 原件 import ARM, CAM
from 支架 import (
    BARREL_R,
    BASE,
    BODY_R,
    EAR_FACE,
    HOOK_GAP,
    LID_R,
    LIP_R,
    LONG,
    PIN_X,
    PIN_Z,
    REAR,
    ROOT,
    SEAT_Y,
    SHORT,
    SHORT_Z,
    THREAD_END,
    X,
    Y,
    parts,
)


def block(lo, hi):
    a, b = np.array(lo), np.array(hi)
    return tr.creation.box(extents=b - a).apply_translation((a + b) / 2)


def group(meshes):
    collision = tr.collision.CollisionManager()
    collision.add_object("body", tr.util.concatenate(meshes))
    return collision


def distance(a, b):
    return max(0.0, float(group(a).min_distance_other(group(b))))


def path(moving, occupied, start, stop):
    # 两刚体间距对平移的变化量不大于平移量。按当前距离的 0.88 倍选取下一步，
    # 到位前 0.01 mm 停止，最终贴合位另外做相交体积检查。
    a, b = group(moving), group(occupied)
    u, v = np.array(start), np.array(stop)
    length = np.linalg.norm(u - v)
    direction = (v - u) / length
    travel = 0.0
    for i in range(10000):
        a.set_transform("body", tr.transformations.translation_matrix(u + travel * direction))
        d = a.min_distance_other(b)
        assert d > 1e-5, (start, stop, travel, d)
        if length - travel < d * 0.88 + 0.01:
            return i + 1
        travel += 0.88 * d
    raise ValueError((start, stop))


def solid_checks(kit):
    # 实体对逐一核对，边界接触不算穿插。无交叠的包围盒跳过昂贵的求交。
    p = {n: item.val() for n, item in parts()}
    assert set(kit) == set(p)
    for k, v in p.items():
        assert kit[k].is_volume and abs(kit[k].volume / v.Volume(1e-6) - 1) < 0.005
    tested = 0
    for i, j in combinations(kit, 2):
        a, b = kit[i].bounds, kit[j].bounds
        if np.any(np.minimum(a[1], b[1]) - np.maximum(a[0], b[0]) <= 1e-5):
            continue
        if distance([kit[i]], [kit[j]]) > 0.001:
            continue
        overlap = tr.boolean.intersection([kit[i], kit[j]], engine="manifold").volume
        assert abs(overlap) < 0.0001, (i, j, overlap)
        tested += 1
    return {
        "实体数": len(kit),
        "两两组合": len(kit) * (len(kit) - 1) // 2,
        "表面贴合且包围盒重叠的求交次数": tested,
    }


def check(directory):
    store = np.load(ROOT / "源文件/装配网格.npz")
    kit = {k[:-2]: tr.Trimesh(store[k], store[k[:-2] + "_f"]) for k in store if k.endswith("_v")}
    report = {"单位": "mm", "装配": solid_checks(kit)}
    print(report, flush=True)

    def refs(prefix, ids):
        return {i: tr.load_mesh(directory / f"{prefix}{i}.stl") for i in ids}

    arm, cam = refs("A", ARM), refs("C", CAM)
    body = tr.creation.cylinder(BODY_R, 52, sections=360).apply_translation([0, 0, -29])
    motor = [body, *arm.values()]
    lid = arm[302]
    board = list(cam.values())
    top = [kit["A"]]
    shoes = [kit["B_R"], kit["B_L"]]
    clips = [kit["C_R"], kit["C_L"]]
    add = list(kit.values())
    pads = [kit["Pad_L"], kit["Pad_R"]]
    vertical = [v for k, v in kit.items() if k.startswith(("M26", "M12"))]
    # 对有意贴合的面采用交叠体积检查，避免把网格的接触当成干涉。
    pairs = []
    for name, part in kit.items():
        for n, other in (
            [(f"A{i}", g) for i, g in arm.items()]
            + [(f"C{i}", g) for i, g in cam.items()]
            + [("motor", body)]
        ):
            if (part.bounds[1] < other.bounds[0] - 0.001).any() or (
                part.bounds[0] > other.bounds[1] + 0.001
            ).any():
                continue
            if distance([part], [other]) < 0.0001:
                assert other.is_volume, (name, n)
                overlap = abs(tr.boolean.intersection([part, other], engine="manifold").volume)
                assert overlap < 0.002, (name, n, overlap)
                pairs.append([name, n, round(float(overlap), 7)])
    report["参考件接触对及三角网格交叠量_mm3"] = pairs
    # 同时用插头的整长外接盒做保守检查。另设 USB-C 包胶、顶按键、卡口和发光区域的留空体。
    check_groups = {
        "夹脚到电机圆筒": (shoes, [body], 0.67),
        "到前插头": (add, [arm[297]], 2.9),
        "到后插头": (add, [arm[299]], 2.9),
        "到前后插头包围盒": (add, [block(*arm[n].bounds) for n in (297, 299)], 2.0),
        "压臂到机壳含后盖": (clips, [cam[639], cam[641]], 0.41),
        "到前玻璃": (add, [cam[643]], 0.54),
        "到镜头实体": (add, [cam[1], cam[3]], 6.0),
        "到镜头后方宽24留空盒": (add, [block([-90, -12, 39], [-10.5, 12, 56.6])], 4.0),
        "到屏幕发光域正前方": (add, [block([10.47, -22.34, 14.5], [95, 26.62, 51.22])], 2.2),
        "到USB直插头包络10x14": (add, [block([-10.6, 33.13, 15.34], [-0.6, 80, 29.34])], 0.5),
        "到侧键沿按压方向": (add, [block([-7.03, -70, 40.73], [5.68, -33.1, 48.95])], 3.0),
        "到顶键正上方": (add, [block([-8.0, 9.28, 57.7], [-2.8, 18.28, 80])], 1.0),
        "到顶部卡口正上方": (add, [block([-2.57, -23.84, 57.7], [-0.57, -9.84, 80])], 0.3),
        "到底槽下方至盖面": (add, [block([-3.62, -25.46, 0.01], [-0.915, -12.17, 8.01])], 0.7),
    }
    gaps = {}
    for k, (a, b, low) in check_groups.items():
        d = distance(a, b)
        print(k, round(d, 4), flush=True)
        assert d > low, (k, d)
        gaps[k] = round(d, 3)
    report["参考网格最短间距"] = gaps
    report["名义尺寸"] = {
        "盖外壁径向让位": round(BARREL_R - LID_R, 3),
        "下唇平面搭接": round(LID_R - 0.3 - LIP_R, 3),
        "夹脚至底托轴向余量": HOOK_GAP,
        "三颗长螺丝伸进夹脚": round(LONG - BASE - HOOK_GAP, 2),
        "长螺丝距夹脚底端": round(19 + BASE - LONG, 2),
        "左前短螺丝伸进夹脚": round(SHORT - SHORT_Z - HOOK_GAP, 2),
        "夹脚入口至退让段": round(-HOOK_GAP - THREAD_END, 2),
        "压臂侧耳壁厚": SEAT_Y - EAR_FACE,
        "两颗侧螺丝伸进压臂": REAR - (SEAT_Y - EAR_FACE),
    }
    # 先忽略摩擦并固定中心，验证凸台是否能够机械限转。此处故意偏转到干涉态。
    rot = {}
    for sign in (-1, 1):
        for yaw in (1.0, 1.05):
            tf = tr.transformations.rotation_matrix(np.radians(sign * yaw), [0, 0, 1])
            displaced = shoes[0].copy().apply_transform(tf)
            overlap = tr.boolean.intersection([lid, displaced], engine="manifold")
            if yaw == 1.0:
                assert abs(overlap.volume) < 0.001
            else:
                assert overlap.volume > 0.05 and np.abs(overlap.vertices[:, 0]).min() > 28
                assert np.abs(overlap.vertices[:, 1]).max() <= 14.51
            rot[str(sign * yaw)] = round(float(overlap.volume), 4)
    report["保持同心时夹脚偏转角度与凸台干涉体积_mm3"] = rot
    # 螺丝与自身螺孔按旋合单独检查。此处查进入通孔的路径及周围空间。
    paths = {}

    def move(label, moving, obstacles, start, stop=(0, 0, 0)):
        print("检查", label, flush=True)
        paths[label] = path(moving, obstacles, start, stop)

    move("软垫装入避让槽", pads, clips, [0, 0, -8])
    move("A从正上方落下", top, motor, [0, 0, 45])
    for side, sgn in (("R", 1), ("L", -1)):
        pieces = [kit["B_" + side]]
        move("B_" + side + "径向推入", pieces, motor + top, [0, sgn * 37, -0.35], [0, 0, -0.35])
        move("B_" + side + "向上收紧", pieces, motor + top, [0, 0, -0.35])
    move("四颗竖螺丝通过底托", vertical, motor + top, [0, 0, 42])
    lower = motor + top + shoes + vertical
    move("相机落入底托", board, lower, [0, 0, 70])
    for side, sign in (("R", 1), ("L", -1)):
        part = [kit["C_" + side], kit["Pad_" + side]]
        adjust = [0, -sign * 0.16, 0.16]
        move("C_" + side + "带软垫沿背面下插", part, lower + board, [0, -sign * 0.16, 65], adjust)
        move("C_" + side + "贴到侧耳", part, lower + board, adjust)
        move("M6_" + side + "从外侧穿过耳片", [kit["M6_" + side]], lower + board, [0, sign * 27.0, 0])
    report["装入路径自适应检查次数"] = paths
    tools = []
    for x in (X, -X):
        for y in (Y, -Y):
            z = (SHORT_Z if x == X and y == -Y else BASE) + 3.0
            tools.append(tr.creation.cylinder(2, 90, segment=np.array([[x, y, z], [x, y, z + 90]])))
    side_tools = [
        tr.creation.cylinder(
            2,
            90,
            segment=np.array([[PIN_X, sign * (SEAT_Y + 3), PIN_Z], [PIN_X, sign * (SEAT_Y + 93), PIN_Z]]),
        )
        for sign in [-1, 1]
    ]
    reach = {
        "从上方拧四角": distance(tools, motor + top + shoes),
        "从左右拧压臂": distance(side_tools, lower + board + clips + pads),
    }
    assert min(reach.values()) > 1.0, reach
    report["直工具杆外表面到周边净距"] = {k: round(d, 3) for k, d in reach.items()}
    report["边界"] = "几何试配。未计打印误差、软垫力学、实际线缆、散热、摩擦、冲击、寿命与原盖承载。"
    (ROOT / "验证").mkdir(exist_ok=True)
    (ROOT / "验证/装配检查.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print("完成", paths, reach)


if __name__ == "__main__":
    check(Path(sys.argv[1]))
