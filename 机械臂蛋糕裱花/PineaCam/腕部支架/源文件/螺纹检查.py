"""读取成品的实际轮廓，核对螺距、旋向和与螺丝的配合。可选读取已切片的外壁路径。"""

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

import numpy as np
import trimesh as tr

from 导出 import PLATE, PRINT
from 支架 import ROOT, fasteners
from 螺纹 import PITCH, RELIEF, radii

FILE = ROOT / "打印"
# 各个文件的起点位于打印姿态包围盒左下角。避开孔口和下段退让区。
HOLES = {
    "B_R": [("B1", 13.9, 18.95, 10.4, 17.6), ("B2", 50.9, 18.95, 10.4, 17.6)],
    "C_L": [("C-L", 5.0, 48.92, 1.0, 9.0)],
    "C_R": [("C-R", 5.0, 10.0, 1.0, 9.0)],
    "试片": [("一道槽", 6.0, 6.0, 2.0, 9.0), ("两道槽", 19.0, 6.0, 1.0, 9.0)],
}


def plates():
    plate = tr.load(FILE / PLATE, force="scene")
    for name in ("B_R", "C_L", "C_R"):
        part = plate.geometry[PRINT[name]]
        single = tr.load_mesh(FILE / (PRINT[name] + ".stl"))
        # 分别核对每个三角形，避免 3MF 丢失螺纹或切换左右文件。
        assert part.is_volume and single.is_volume
        assert np.allclose(part.triangles, single.triangles, atol=2e-6, rtol=0), name
        yield name, part
    yield "试片", tr.load_mesh(FILE / "00-先试-M3双孔试片.stl")


def measure(xy):
    r = np.linalg.norm(xy, axis=1)
    pts = xy[(r > 1.23) & (r < 2.05)]
    r = np.linalg.norm(pts, axis=1)
    assert len(pts) > 10, len(pts)
    unit = pts / r[:, None]
    model = np.column_stack((np.ones(len(r)), unit))
    _, a, b = np.linalg.lstsq(model, r, rcond=None)[0]
    return np.arctan2(b, a), np.hypot(a, b), r.min(), r.max()


def analyze(values, tol):
    z, theta, amp, low, high = np.array(values).T
    assert len(z) >= 30 and np.allclose(np.diff(z), 0.1)
    theta = np.unwrap(theta)
    slope, intercept = np.polyfit(z, theta, 1)
    pitch = 2 * np.pi / slope
    err = np.abs(np.degrees(theta - (slope * z + intercept)))
    assert abs(pitch - PITCH) < tol and amp.min() > 0.07 and err.max() < 15.0, (pitch, amp.min(), err.max())
    return {
        "截面数": len(z),
        "右旋螺距_mm": round(float(pitch), 6),
        "平均每层转角_deg": round(float(np.degrees(slope) * 0.1), 3),
        "最小径向基波幅值_mm": round(float(amp.min()), 4),
        "相位最大拟合误差_deg": round(float(err.max()), 2),
    }


def geometry():
    out = {}
    for name, m in plates():
        for label, x, y, start, end in HOLES[name]:
            values = []
            for h in np.arange(start, end + 0.01, 0.1):
                z = h + 0.0037
                seg = tr.intersections.mesh_plane(m, plane_normal=[0, 0, 1], plane_origin=[0, 0, z])
                pt = seg.reshape(-1, 3)[:, :2] - (x, y)
                result = measure(pt)
                assert np.allclose(result[2:], radii(True)[:2], atol=0.004), result
                values.append((z, *result))
            out[label] = analyze(values, 0.0002)
    return out


def step_radii():
    """从 STEP 回读曲面，沿每对内外牙取径向射线，核对螺距、60° 牙形和起始相位。"""
    import cadquery as cq
    from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector

    solids = cq.importers.importStep(str(ROOT / "J5-外抱支架装配.step")).solids().vals()
    with np.load(ROOT / "源文件/装配网格.npz") as data:
        names = [n[:-2] for n in data if n.endswith("_v")]
    by_name = dict(zip(names, solids, strict=True))
    assert len(by_name) == 13 and all(x.isValid() for x in solids)
    results = {}
    for name, length, p, rot in fasteners():
        lateral = length == 6
        mate = ("C_" if lateral else "B_") + name.split("_")[1][0]
        basis = tr.transformations.euler_matrix(*np.deg2rad(rot))[:3, :3]
        tools = []
        for k in (name, mate):
            tool = IntCurvesFace_ShapeIntersector()
            tool.Load(by_name[k].wrapped, 1e-7)
            tools.append(tool)
        z0, z1 = (-5.48, -2.65) if lateral else (max(-length + 0.5, -8.74 - p[2]), -1.25 - p[2])
        errors = []
        gaps = []
        # 在有效牙长分散采样，各次绕轴旋转不同角度，避开布尔接缝和孔口倒角。
        for i, z in enumerate(np.linspace(z0, z1, 48)):
            theta = 0.257 + i * np.pi * (3.0 - np.sqrt(5))
            org = np.array(p) + basis[:, 2] * z
            direction = basis @ np.array([np.cos(theta), np.sin(theta), 0])
            ray = gp_Lin(gp_Pnt(*org), gp_Dir(*direction))
            f = abs((z - PITCH * theta / (2 * np.pi) + PITCH / 2) % PITCH - PITCH / 2)
            row = []
            for female, tool in zip((False, True), tools):
                tool.Perform(ray, 1.09, 1.78)
                assert tool.IsDone() and tool.NbPnt() == 1, (name, mate, z, i, tool.NbPnt())
                actual = tool.WParameter(1)
                lo, hi, _ = radii(female)
                ideal = max(lo, hi - np.sqrt(3) * max(0.0, f - PITCH / 16))
                row.append(actual)
                errors.append(abs(actual - ideal))
            gaps.append(row[1] - row[0])
        assert max(errors) < 0.002 and min(gaps) > RELIEF - 0.004, (name, max(errors), min(gaps))
        results[name] = {
            "径向射线数": len(gaps),
            "最大半径偏差_mm": round(float(max(errors)), 6),
            "最小径向间隔_mm": round(float(min(gaps)), 6),
        }
        print("STEP", name, results[name], flush=True)
    return results


def screw_test():
    z = np.load(ROOT / "源文件/装配网格.npz")
    parts = {k[:-2]: tr.Trimesh(z[k], z[k[:-2] + "_f"]) for k in z if k.endswith("_v")}
    out = {}
    for name, length, p, rot in fasteners():
        lateral = length == 6
        normal = np.array([0, -rot[0] / 90, 0]) if lateral else np.array([0, 0, 1])
        mate = ("C_" if lateral else "B_") + name.split("_")[1][0]
        reach = length - (2.0 if lateral else p[2] + 0.6)
        fixed = tr.collision.CollisionManager()
        mobile = tr.collision.CollisionManager()
        fixed.add_object(mate, parts[mate])
        mobile.add_object(name, parts[name])

        def pose(d, angle_error=0):
            tf = tr.transformations.rotation_matrix(2 * np.pi * d / PITCH + angle_error, normal, p)
            tf[:3, 3] += normal * d
            mobile.set_transform(name, tf)

        # 错相半圈必须相撞，排除螺钉只是在无牙的过大光孔中穿过。
        pose(0, np.pi)
        assert fixed.in_collision_other(mobile)
        pose(0)
        gap = fixed.min_distance_other(mobile)
        assert 0.02 < gap < 0.09, (name, gap)
        # 由就位到完全退出，每转 8 个离散位置。螺距相同，回放顺序可逆。
        samples = np.arange(0, reach + 0.5, PITCH / 8.0)
        for delta in samples:
            pose(delta)
            assert not fixed.in_collision_other(mobile), (name, mate, delta)
        out[name] = {
            "配合件": mate,
            "旋合采样数": len(samples),
            "伸入实体_mm": round(reach, 2),
            "就位最近牙面间距_mm": round(float(gap), 5),
            "错相半圈发生干涉": True,
        }
        print(name, out[name], flush=True)
    return out


def contours(path, locations):
    """只读，按 Z 和外壁注释识别无圆弧拟合的 0.10 层高路径。"""
    z = None
    outer = False
    layers = defaultdict(list)
    x = y = 0.0
    rx = re.compile(r"([XY])([-+.0-9]+)")
    for line in path.open(encoding="utf8", errors="ignore"):
        if line.startswith((";Z:", "; Z_HEIGHT:")):
            z = round(float(line.split(":")[1]), 3)
            outer = False
        elif line.startswith((";TYPE:", "; FEATURE:")):
            outer = line.strip() in (";TYPE:External perimeter", "; FEATURE: Outer wall")
        elif outer and z is not None and line.startswith("G1 ") and (" X" in line or " Y" in line):
            pt = dict(rx.findall(line))
            x = float(pt.get("X", x))
            y = float(pt.get("Y", y))
            if " E" in line:
                layers[z].append((x, y))
    result = {}
    for label, xc, yc, start, end in locations:
        measurements = []
        for h in np.arange(start, end + 0.01, 0.1):
            z = round(float(h), 2)
            measurements.append((z, *measure(np.asarray(layers[z]) - (xc, yc))))
        result[label] = analyze(measurements, 0.002)
    return result


def shifted(name, dx, dy, number=""):
    return [(k + number, x + dx, y + dy, a, b) for k, x, y, a, b in HOLES[name]]


def sliced(program, sample, full):
    if program == "PrusaSlicer":
        coupon = (97.5, 104.0)
        dx, dy = 2.6, -7.96
    else:
        coupon = (108, 113)
        dx, dy = 0, 0
    items = shifted("B_R", 106 + dx, 44 + dy, "-1") + shifted("B_R", 106 + dx, 81 + dy, "-2")
    items += shifted("C_L", 44 + dx, 133 + dy) + shifted("C_R", 112 + dx, 133 + dy)
    return {"试片": contours(sample, shifted("试片", *coupon)), "五件": contours(full, items)}


def write(name, report):
    (ROOT / "验证").mkdir(exist_ok=True)
    (ROOT / "验证" / name).write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prusa", nargs=2, type=Path, metavar=("SAMPLE", "FULL"))
    parser.add_argument("--bambu", nargs=2, type=Path, metavar=("SAMPLE", "FULL"))
    parser.add_argument("--paths-only", action="store_true")
    args = parser.parse_args()
    if not args.paths_only:
        report = {
            "建模径向让位_mm": RELIEF,
            "STL与3MF同三角面_孔壁截面": geometry(),
            "六颗螺钉": screw_test(),
            "STEP内外牙径向采样": step_radii(),
            "边界": "由 STEP 和打印网格测量几何，不含材料、层纹、公差、软化、磨损与受力变形。螺旋试配离散采样，仅检查每颗螺丝与对应内螺纹件。",
        }
        write("螺纹检查.json", report)
    result = {}
    for title, paths in [("PrusaSlicer", args.prusa), ("Bambu Studio", args.bambu)]:
        if paths:
            result[title] = sliced(title, *paths)
    if result:
        result["边界"] = (
            "测量切片外壁挤出中心线极径一阶谐波的相位随层高的变化，不代表打印实物牙型或配合质量。"
        )
        write("切片孔壁.json", result)
        print("切片螺距与旋向通过", flush=True)
