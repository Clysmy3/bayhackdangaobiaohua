"""B601-RS paper rehearsal. Simulated feedback only, no transport or motor API.

Lengths passed to the CLI are in mm and masses in g. Internally the trajectory
and the simulated servos use radians, seconds and metres. The load and gains
are study assumptions. Do not use simulated effort as a motor command.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys

import mujoco as mj
import numpy as np

from plan import Recipe, PlanningError, make_plan, check_contact
from 手法 import turn
from 连裱复核 import assembly, station, events, SHOULDER_MM

# Only import the vendor-independent status record and its timestamp check.
# No listener is instantiated.
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "B601-RS/lerobot-b601/tools"))
try:
    from robstride_feedback_watch import StatusFrame, require_fresh, FeedbackTimeout
finally:
    sys.path.pop(0)

NAMES = tuple(f"joint{i}" for i in range(1, 7))
PERIOD_NS = 5_000_000
ROTATION = turn(-60)[:2, :2]
# Approximate the older controller in the offline torque simulator.
KP = np.array([50., 150., 150., 50., 50., 50.])
KD = np.array([3., 10., 10., 5., 4., 4.])


@dataclass
class PaperRecipe(Recipe):
    lift_mm: float = 30.

    def at(self, frame):
        event, q, phase = super().at(frame)
        q[:2] = ROTATION @ q[:2]
        q[2] += self.lift_mm
        q[4] -= 60.
        # Leave axial roll unchanged. A sixfold die is invariant to 60 deg.
        # For the elevated pass no squeeze is ever requested.
        if self.lift_mm > 0:
            q[6] = 0.
        return event, q, phase


@dataclass(frozen=True)
class PaperSetup:
    count: int = 2
    center_xy_mm: tuple = (420., 0.)
    lift_mm: float = 30.
    length_mm: float = 43.
    outer_mm: float = 10.
    vmax: float = 20.
    payload_g: float | None = 160.
    assumed_g: float | None = 160.

    def models(self):
        xy = np.asarray(self.center_xy_mm, dtype=float)
        if (xy.shape != (2,) or not np.isfinite(xy).all()
                or abs(xy[0]-280) > 450 or abs(xy[1]) > 490 or np.linalg.norm(xy) <= 220):
            raise ValueError("检查油纸圆心与基座的位置")
        if type(self.count) is not int or not 1 <= self.count <= 5:
            raise ValueError("仅支持 1 至 5 枚连续贝壳")
        if not (0 <= self.lift_mm <= 100 and 0 < self.outer_mm <= 30
                and SHOULDER_MM <= self.length_mm <= SHOULDER_MM + 20):
            raise ValueError("检查油纸抬高量、齿尖外径及台肩到出口长度")
        center = np.r_[xy, 0.] * .001
        mount = assembly()

        def model(mass):
            return station(center, mount, self.length_mm - SHOULDER_MM,
                           paper=True, payload_g=mass)

        robot = model(self.payload_g)
        nominal = robot if self.payload_g == self.assumed_g else model(self.assumed_g)
        return center, robot, nominal

    def build(self):
        center, robot, nominal = self.models()
        recipe = PaperRecipe("shell", center, self.count, self.lift_mm)
        plan = make_plan(robot, recipe, max_velocity=self.vmax)
        return robot, nominal, plan


class Halt(RuntimeError):
    """Latch the end of a simulated trial. No homing or restart is implied."""


class Guard:
    """One trial, one monotonic clock. Thresholds are simulation test budgets."""

    def __init__(self):
        self.last = None
        self.reason = None

    def stop(self, reason):
        self.reason = self.reason or reason
        raise Halt(self.reason)

    def check(self, frames, now_ns, target, *, stop=False):
        if self.reason:
            raise Halt(self.reason)
        if stop:
            self.stop("收到停止请求")
        if self.last is not None and not 0 < now_ns - self.last <= 2 * PERIOD_NS:
            self.stop("时钟倒退或控制周期超时")
        self.last = now_ns
        if set(frames) != set(NAMES) or np.shape(target) != (6,):
            self.stop("必须只有 J1–J6")
        try:
            require_fresh(frames, NAMES, .010, now_ns)
        except FeedbackTimeout as exc:
            self.stop(str(exc))
        if not np.isfinite(target).all():
            self.stop("目标异常")
        for i, name in enumerate(NAMES):
            f = frames[name]
            if (f.fault_bits or f.mode_state != 2 or f.received_monotonic_ns > now_ns
                    or not all(map(math.isfinite, (f.pos, f.vel, f.torq, f.temperature_c)))):
                self.stop(f"{name} 反馈故障")
            if abs(f.pos - target[i]) > math.radians(.2):
                self.stop(f"{name} 跟踪偏差超出仿真预算")


def simulated_frames(data, now_ns):
    # Only kinematics come from the simulator. There is no thermal model.
    if data.qpos.shape != (6,) or data.ctrl.shape != (6,):
        raise Halt("模型必须只有六个关节和六个执行器")
    return {name: StatusFrame(data.qpos[i], data.qvel[i], data.ctrl[i], 25.,
                              0, 2, now_ns, now_ns) for i, name in enumerate(NAMES)}


def check_transfers(setup, robot, plan, start_deg, geometry):
    """Optional joint-space approach and return study. No motor commands.

    The end points of the quintic have zero first and second derivatives.
    The shell spline starts and ends at rest. Evaluate the transit separately
    so its duration can never be mistaken for the squeeze clock.
    """
    start = np.radians(start_deg)
    if (start.shape != (6,) or not np.isfinite(start).all()
            or np.any(start < robot.jnt_range[:, 0]) or np.any(start > robot.jnt_range[:, 1])):
        raise PlanningError("进退场复核需要六个在模型限位内的关节角，单位为度")
    d = mj.MjData(robot)
    tip = d.site("nozzle")
    results = {"model_start_deg": list(start_deg), "scope": "只检查独立进退场的运动学和采样几何"}
    for name, a, b in (("approach", start, plan.q[0]), ("return", plan.q[-1], start)):
        delta = float(np.max(np.abs(np.degrees(b - a))))
        # Max derivatives on [0, 1] are 15/8 and 10/sqrt(3).
        time_s = max(1.875 * delta / setup.vmax,
                     math.sqrt(10 * delta / math.sqrt(3) / plan.summary["acceleration_limit_deg_s2"]))
        steps = max(1, math.ceil(time_s * 200))
        min_gap = math.inf
        for k in range(steps + 1):
            u = k / steps
            d.qpos[:] = a + (b - a) * (u**3 * (10 - 15*u + 6*u*u))
            mj.mj_fwdPosition(robot, d)
            check_contact(robot, d, f"{name} {k/200:.3f} s")
            gap = tip.xpos[2]*1000 - .5*setup.outer_mm*math.hypot(tip.xmat[6], tip.xmat[7])
            if not math.isfinite(gap) or gap <= setup.lift_mm:
                raise PlanningError(f"{name} 齿尖间隙不足，停止复核")
            min_gap = min(min_gap, gap)
            if geometry is not None:
                geometry.check(d, k / 200)
        results[name] = dict(duration_s=steps/200, samples=steps+1, min_gap_mm=min_gap)
    return results


def simulate(setup, *, geometry=None, stop_at_ms=None, check_from_deg=None):
    """Sample the model at 1 kHz. Hold a position/velocity/effort tuple for 5 ms.
    The virtual servo recomputes the PD term at every dynamics step.
    """
    robot, nominal, plan = setup.build()
    if not np.isclose(robot.opt.timestep, .001, rtol=0, atol=1e-12):
        raise ValueError("需要 1 ms 仿真步长")
    transfers = None
    if check_from_deg is not None:
        transfers = check_transfers(setup, robot, plan, check_from_deg, geometry)
    d, estimate = mj.MjData(robot), mj.MjData(nominal)
    site = d.site("nozzle")
    times = np.arange(plan.steps+1) * .001
    q, v, acc = plan.evaluate(times)
    frames = plan.frame_at(times)
    d.qpos[:] = q[0]  # simulated hover only, never an approach from hardware
    guard = Guard()
    lo, hi = robot.actuator_ctrlrange.T
    inertial = np.zeros(6)
    metrics = np.empty((len(times), 5))
    updates = 0
    tip_xy = []
    for k, sec in enumerate(times):
        mj.mj_step1(robot, d)
        if d.ncon:
            check_contact(robot, d, f"t={sec:.3f}")
        if not (np.isfinite(d.qpos).all() and np.isfinite(d.qvel).all()):
            guard.stop("出现非有限关节状态")
        if np.any(d.qpos < robot.jnt_range[:, 0]) or np.any(d.qpos > robot.jnt_range[:, 1]):
            guard.stop("超出模型关节范围")
        tip = site.xpos * 1000
        gap = tip[2] - .5 * setup.outer_mm * math.hypot(site.xmat[6], site.xmat[7])
        _, state, _ = plan.recipe.at(frames[k])
        expected = 1000 * plan.recipe.center + state[:3]
        error = np.linalg.norm(tip - expected)
        if gap <= setup.lift_mm or error > 1.:
            guard.stop(f"t={sec:.3f} s 齿尖间隙 {gap:.3f} mm，出口偏差 {error:.3f} mm")
        if k % 5 == 0 or k == plan.steps:
            now_ns = k * 1_000_000
            guard.check(simulated_frames(d, now_ns), now_ns, q[k],
                        stop=stop_at_ms is not None and k >= stop_at_ms)
            if geometry:
                geometry.check(d, sec)
            updates += 1
            if k < plan.steps:
                # A known reference permits a two-millisecond look-ahead.
                mid = k + min(2, (plan.steps-k)//2)
                q_cmd, v_cmd = q[mid], v[mid]
                estimate.qpos[:] = d.qpos
                estimate.qvel[:] = d.qvel
                mj.mj_step1(nominal, estimate)
                mj.mj_mulM(nominal, estimate, inertial, acc[mid])
                ff = inertial + estimate.qfrc_bias - estimate.qfrc_passive
        if k < plan.steps:
            effort = ff + KP * (q_cmd-d.qpos) + KD * (v_cmd-d.qvel)
            if not np.isfinite(effort).all() or np.any(effort < lo) or np.any(effort > hi):
                guard.stop("仿真力矩超限")
            d.ctrl[:] = effort
        metrics[k] = [gap, error, np.max(np.abs(q[k]-d.qpos)),
                      np.max(np.abs(d.qvel)), np.max(abs(d.ctrl)/hi)]
        if k < plan.steps:
            mj.mj_step2(robot, d)
    if abs(d.time-plan.duration) > 1e-7:
        guard.stop("仿真时钟偏离")
    for e in plan.recipe.items:
        tip_xy.append({"index": e["k"], **{
            key: (plan.recipe.target(e[key])[0][:2] * 1000).round(3).tolist()
            for key in ("a", "b")
        }})
    result = dict(
        scope="仅离线仿真，动作时长从首姿悬停到末姿悬停，未验证真机、管路或腕屏",
        motor_ids=list(range(1, 7)), feed_enabled=False, surface_z_mm=0,
        center_xy_mm=list(setup.center_xy_mm), arc_rotation_deg=-60,
        shoulder_to_tip_mm=setup.length_mm, outer_mm=setup.outer_mm, lift_mm=setup.lift_mm,
        count=setup.count, payload_g=setup.payload_g, assumed_g=setup.assumed_g,
        duration_s=round(plan.duration, 3), steps=plan.steps, feedback_checks=updates,
        planned_vmax_deg_s=setup.vmax, joint_margin_deg=plan.summary["min_joint_margin_deg"],
        min_gap_mm=float(metrics[:, 0].min()), peak_tip_error_mm=float(metrics[:, 1].max()),
        peak_joint_error_deg=float(np.degrees(metrics[:, 2].max())),
        peak_model_speed_deg_s=float(np.degrees(metrics[:, 3].max())),
        peak_effort_fraction=float(metrics[:, 4].max()),
        xy_mm_note="a 为花头起点，b 为细尾终点，基座坐标系",
        tip_xy_mm=tip_xy, reference_timing_s=events(plan) if not setup.lift_mm else [],
        transfer_study=transfers, geometry=geometry.summary() if geometry else None,
    )
    return result


def main():
    parser = argparse.ArgumentParser(description="油纸 Z=0 六轴闭环仿真，仅本地计算，不访问硬件。")
    parser.add_argument("--count", type=int, default=2)
    parser.add_argument("--center-xy-mm", type=float, nargs=2, default=(420., 0.))
    parser.add_argument("--lift-mm", type=float, default=30., help="空走额外抬高，0 用于纸面模拟")
    parser.add_argument("--length-mm", type=float, default=43.)
    parser.add_argument("--outer-mm", type=float, default=10.)
    parser.add_argument("--vmax", type=float, default=20.)
    parser.add_argument("--payload-g", type=float, help="模拟附加载荷，默认 160 g")
    parser.add_argument("--assumed-g", type=float, help="前馈模型附加载荷，默认 160 g")
    parser.add_argument("--bare-arm", action="store_true",
                        help="仅保留 SDK 六轴惯量，仍按实测工具变换计算嘴尖")
    parser.add_argument("--out", type=Path, help="新建一个 JSON 报告，不覆盖旧结果")
    parser.add_argument("--geometry", action="store_true", help="用本机支架 STL 和 FCL 复核采样避碰")
    parser.add_argument("--check-from-deg", nargs=6, type=float,
                        help="可选，按模型坐标输入六轴起始角，单独检查进退场路径")
    args = vars(parser.parse_args())
    bare = args.pop("bare_arm")
    for key in ("payload_g", "assumed_g"):
        if bare and args[key] is not None:
            parser.error("--bare-arm 不能同时指定附加载荷")
        if not bare and args[key] is None:
            args[key] = 160.
    path = args.pop("out")
    use_geometry = args.pop("geometry")
    start = args.pop("check_from_deg")
    try:
        setup = PaperSetup(**args)
        geometry = None
        if use_geometry:
            from 油纸避碰 import Geometry
            geometry = Geometry(setup.outer_mm, setup.length_mm)
        report = simulate(setup, geometry=geometry, check_from_deg=start)
        text = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('x', encoding="utf-8") as f:
                f.write(text + "\n")
        print(text)
    except (ValueError, PlanningError, Halt, OSError, ImportError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
