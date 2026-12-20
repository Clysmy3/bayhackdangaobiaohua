"""Offline J6 shell rehearsal. No devices, no hardware targets, no network.

The old TCP is the datum of the V3 assembly. Positive extension is along the
negative local nozzle Z axis. Compare former and replanned paths at equal
source frames. Kinematic checks only, not clearance certification.
"""
import argparse
import csv
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

import mujoco as mj
import numpy as np

from plan import PlanningError, Recipe, make_plan, SUB
from workcell import fmt, model_for_station, quat, xml_for_station
from 手法 import FPS, PHASES

V3 = Path(__file__).resolve().parents[1] / "六轴直装试装/V3/参考"
SHOULDER_MM = 33.0


def assembly():
    """The V3 shoulder is +33 mm from the reference exit. Rebuild the datum
    from the tracked MJCF and cross-check local mechanical files if available.
    """
    model = model_for_station()
    d = mj.MjData(model)
    mj.mj_forward(model, d)

    def world(frame):
        out = np.eye(4)
        out[:3, :3] = frame.xmat.reshape(3, 3)
        out[:3, 3] = frame.xpos
        return out

    mount = np.linalg.inv(world(d.body("link6"))) @ world(d.site("nozzle"))
    config = V3 / "尺寸.json"
    if config.is_file():
        local = json.loads(config.read_text(encoding="utf-8"))
        if not np.allclose(mount, local["T"], atol=1e-7, rtol=0):
            raise ValueError("J6 基准变更，请重新确认台肩与花嘴出口")
    return mount


def station(center, mount, extension, *, paper=False, payload_g=None):
    if paper and center[2] != 0:
        raise ValueError("油纸工位须与底座安装平面同高")
    root = ET.fromstring(xml_for_station() if paper else xml_for_station(center))
    wrist = root.find(".//body[@name='link6']")
    wrist.remove(wrist.find("body[@name='gripper_end']"))
    root.remove(root.find("equality"))
    act = root.find("actuator")
    for motor in list(act):
        if motor.get("joint") in ("gripper_joint1", "gripper_joint2"):
            act.remove(motor)
    # The old upright plunger is absent. Do not assume an auger location.
    world = root.find("worldbody")
    for g in world.findall("geom"):
        name = g.get("name", "")
        if name.startswith("pump") or (paper and name in ("tray", "trim", "cake")):
            world.remove(g)
    pos = mount[:3, 3] - extension * .001 * mount[:3, 2]
    ET.SubElement(wrist, "site", name="nozzle", pos=fmt(pos), quat=quat(mount[:3, :3]))
    if payload_g is not None:
        # Equivalent load for sensitivity studies. Neither mass nor centre
        # of mass has been measured on the assembled wrist.
        if not math.isfinite(payload_g) or not 0 < payload_g <= 1000:
            raise ValueError("检查仿真负载质量，单位 g")
        load = ET.SubElement(wrist, "body", name="j6_payload", pos=fmt(.5 * pos))
        mass = payload_g * .001
        inertia = mass * .002
        ET.SubElement(load, "inertial", pos="0 0 0", mass=fmt(mass),
                      diaginertia=fmt([inertia] * 3))
    model = mj.MjModel.from_xml_string(ET.tostring(root, encoding="unicode"))
    if model.nq != 6:
        raise ValueError("需要六轴模型")
    return model


def gap(model, plan, outer_diameter, extra_mm=0., bias_deg=None):
    """Check all IK knots, optionally perturbing the model's joint positions."""
    data = mj.MjData(model)
    site = data.site("nozzle")
    minimum = math.inf
    samples = plan.q if bias_deg is None else plan.q + np.deg2rad(bias_deg)
    for q in samples:
        data.qpos[:] = q
        mj.mj_fwdPosition(model, data)
        z = site.xmat.reshape(3, 3)[2]
        distance = (site.xpos[2] - plan.recipe.center[2]) * 1000
        # Lowest point of a full circular envelope at the tip plane.
        # Independent of which of the six teeth happens to be lowest.
        edge = .5 * outer_diameter * math.hypot(z[0], z[1])
        minimum = min(minimum, distance - edge - extra_mm * z[2])
    return float(minimum)


def events(plan):
    result = []
    for e in plan.recipe.items:
        def time_at(u):
            return (e["a"] - plan.recipe.start + u * (e["b"] - e["a"])) * plan.dilation / FPS
        result.append(dict(index=e["k"], start_s=time_at(0), ease_off_s=time_at(.35), end_s=time_at(1)))
    return result


def review(count, length_mm, center_mm, vmax, outer_mm=10.):
    extension = length_mm - SHOULDER_MM
    center = np.asarray(center_mm, dtype=float) * .001
    if type(count) is not int or not 1 <= count <= 5:
        raise ValueError("贝壳数量必须在 1 到 5 之间")
    if not math.isfinite(extension) or not 0 <= extension <= 20:
        raise ValueError("只支持相对基准向外 0 至 20 mm 的几何对比")
    if (center.shape != (3,) or not np.isfinite(center).all() or not .027 <= center[2] <= .180
            or abs(center[0] - .28) > .45 or abs(center[1]) > .49
            or np.linalg.norm(center[:2]) <= .22):
        raise ValueError("检查工位中心坐标")
    if not math.isfinite(outer_mm) or not 0 < outer_mm <= 30:
        raise ValueError("请提供金属齿尖外接直径，单位 mm")
    mount = assembly()
    recipe = Recipe("shell", center, count)
    old = station(center, mount, 0)
    new = station(center, mount, extension)
    try:
        reference = make_plan(old, recipe, max_velocity=vmax)
        comparison = {"reuse_old_angles_gap_mm": gap(old, reference, outer_mm, extension)}
    except PlanningError as error:
        comparison = {"reference_error": str(error)}
    try:
        current = make_plan(new, recipe, max_velocity=vmax)
    except PlanningError as error:
        raise PlanningError(f"新工位未通过规划，不能排练。{error} 原姿态对比 {comparison}") from error
    result = {
        "scope": "仅检查六轴运动学和齿尖平面外接圆到理想顶面的距离，非整机避碰，不含硬件指令",
        "center_top_mm": (center * 1000).tolist(), "extension_mm": extension,
        "shoulder_to_tip_mm": length_mm, "tip_outer_circle_mm": outer_mm,
        "tcp_in_link6_mm": (mount[:3, 3] * 1000 - extension * mount[:3, 2]).tolist(),
        "count": count, "vmax_deg_s": vmax, "duration_s": current.duration,
        "ik_samples": len(current.q), "frame_subsamples": SUB,
        "peak_deg_s": max(current.summary["max_velocity_deg_s"]),
        "joint_margin_deg": current.summary["min_joint_margin_deg"],
        "replanned_tip_gap_mm": gap(new, current, outer_mm),
        "sensitivity_note": "在模型中分别人为加入固定关节偏差，仅用于比较最低间隙，非实测误差或补偿值",
        "gap_if_j2_plus_0.5_deg_mm": gap(new, current, outer_mm, bias_deg=[0, .5, 0, 0, 0, 0]),
        "gap_if_j3_minus_0.5_deg_mm": gap(new, current, outer_mm, bias_deg=[0, 0, -.5, 0, 0, 0]),
        "timing": events(current),
    }
    result.update(comparison)
    if result["replanned_tip_gap_mm"] <= 0:
        raise ValueError("参考花嘴与理想顶面相交，停止排练")
    return current, result


def cues(plan):
    # Display/voice rehearsal only. Carry forward no joint or motor targets.
    for ms in range(0, round(plan.duration * 1000), 10):
        sec = ms / 1000
        e, state, phase = plan.recipe.at(float(plan.frame_at(sec)))
        yield [f"{sec:.3f}", e["k"], e["name"], PHASES[phase], f"{state[6]:.5f}"]
    yield [f"{plan.duration:.3f}", plan.recipe.items[-1]["k"], "贝壳边", "完成", "0.00000"]


def main():
    p = argparse.ArgumentParser(description="J6-V3.1 连裱运动学复核，只输出报告和节拍，不连机械臂或松果屏。")
    p.add_argument("--length-mm", type=float, required=True, help="从同一螺纹台肩到齿尖平面的总长，现场粗测 43 mm")
    p.add_argument("--outer-mm", type=float, required=True, help="金属齿尖平面外接直径，若只量到内孔需计入壁厚")
    p.add_argument("--count", type=int, choices=range(1, 6), default=5)
    p.add_argument("--center-mm", type=float, nargs=3, required=True, metavar=("X", "Y", "TOP_Z"))
    p.add_argument("--vmax", type=float, default=75., help="仅供仿真对照的关节速度预算，度/秒")
    p.add_argument("--out", type=Path, help="可选，新建一个结果目录")
    args = p.parse_args()
    try:
        plan, report = review(args.count, args.length_mm, args.center_mm, args.vmax, args.outer_mm)
    except (ValueError, PlanningError) as error:
        p.error(str(error))
    text = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    print(text)
    if args.out:
        try:
            args.out.mkdir(parents=True, exist_ok=False)
        except FileExistsError:
            p.error(f"输出目录已存在，请使用新目录以保留之前的结果 {args.out}")
        (args.out / "运动学复核.json").write_text(text + "\n", encoding="utf-8")
        with (args.out / "表情与节拍.csv").open("w", encoding="utf-8-sig", newline="") as fp:
            out = csv.writer(fp, lineterminator="\n")
            out.writerow(["time_s", "index", "motif", "phase", "squeeze_0_1"])
            out.writerows(cues(plan))


if __name__ == "__main__":
    main()
