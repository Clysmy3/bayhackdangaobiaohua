"""One locked, unloaded B601-RS path. No CAN access or serialized joint targets.

All commanded positions remain inside the SDK joint range. The measured
unpowered D17 support can sit slightly below the J2 command boundary.
Use a quintic entry/exit, a raised single shell, and a separate return to the
same support. This is never a home procedure or a negative-J2 recovery routine.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
import sys

import mujoco as mj
import numpy as np

from plan import PlanningError, check_contact
from 油纸六轴 import PaperSetup

# Initial commissioning limits for this demo, not factory specifications.
HZ = 100
VMAX = 12.
AMAX = 25.
LIFT = 60.
OUTER = 11.
WEIGHT_RANGE = (30., 200.)
HERE = Path(__file__).resolve().parent
JOINTS = tuple(f"joint{i}" for i in range(1, 7))
KP = np.array([50., 150., 150., 50., 50., 50.])
KD = np.array([3., 10., 10., 5., 4., 4.])
MAX_GRAVITY = np.array([.2, 10., 8., 2., 1., .6])
# Integrate 1 - smoothstep(t) over 0.80 s. After the last acknowledged
# sample, travel at most 40 more sample intervals, come to rest, then
# retrace the same continuous joint path. No IK or planning on the bus.
BRAKE_TICKS = 80
_u = np.arange(1, BRAKE_TICKS+1, dtype=float)/BRAKE_TICKS
BRAKE = BRAKE_TICKS*(_u - _u**3 + .5*_u**4)
BRAKE.flags.writeable = False


def check(condition, message):
    if not condition:
        raise PlanningError(message)


# Lower edge of the former J2 support interval (-0.188 ± 0.040°).
# This is a feedback allowance only, never an MIT command limit.
J2_SUPPORT_MIN_DEG = -.228
# RS-06 type-2 position is encoded over ±4π with a 16-bit field.
# Allow half a feedback step for the median register reading at zero.
RS_STEP_DEG = 720. / 0x7FFF  # Same divisor as RobStrideFeedbackWatch.



def check_fold(angles, *, supported=False):
    q = np.asarray(angles, dtype=float)
    check(q.shape == (6,) and np.isfinite(q).all(), "需要六个有限的实测角度")
    # The negative J2 observation is kept separately in Study.rest.
    for i, (v, lo, hi) in enumerate(zip(q, [-15, J2_SUPPORT_MIN_DEG if supported else 0., -RS_STEP_DEG/2 if supported else 0., -3, -3, -45],
                                       [15, 3, 3, 3, 3, 45]), 1):
        check(lo <= v <= hi, f"J{i} 实测 {v:.3f}°，未进入本次受支撑起姿窗口 [{lo}, {hi}]°。"
              "未改零位，不能跳到首帧")
    target = np.radians(q)
    if supported:
        target[1:3] = np.maximum(target[1:3], 0.)
    return target


def home_reference(angles_deg):
    """Keep actual fold, including base yaw and tool roll. Never write offsets."""
    return check_fold(angles_deg, supported=True)


def transit(start, end):
    delta = np.max(np.abs(np.degrees(end-start)))
    n = max(1, math.ceil(HZ*max(1.875*delta/VMAX, math.sqrt(10*delta/(math.sqrt(3)*25)))))
    u = np.linspace(0., 1., n+1)[:, None]
    return start + (end-start)*u**3*(10.-15.*u+6.*u**2)


def retreat(k, cuts):
    """Indices AFTER the last verified tick k. A fractional index stays on
    one original line segment. During a dwell we must not advance the shell.
    Once the shell is over, finish the already planned return instead.
    """
    enter, leave, last = cuts
    check(0 <= k <= last, "返程起点异常")
    if k >= leave-HZ:
        yield from range(k+1, last+1)
        return
    if enter <= k <= enter+HZ:
        k = enter
    elif k > 0:
        for offset in BRAKE:
            yield k+offset
        # One repeated stop sample, then the mirrored ramp back to -1x.
        for offset in BRAKE[::-1]:
            yield k+offset
        yield k
    yield from range(k-1, -1, -1)


def check_brakes(path, cuts):
    """Check every possible braking splice before enabling, in small batches.
    The return is the same samples reversed, with the same absolute bounds.
    Include the incoming full-speed step and the repeated turn-around sample.
    """
    enter, leave, last = cuts
    check(BRAKE[-1] < HZ and 0 < enter < enter+2*HZ < leave < last
          and len(path) == last+1, "缺少返程减速段")
    check(np.max(abs(path[enter:enter+HZ+1]-path[enter])) < 1e-10 and
          np.max(abs(path[leave-HZ:leave+1]-path[leave])) < 1e-10, "停顿段不静止")
    offsets = np.r_[-1., 0., BRAKE, BRAKE[-1]]
    base = np.floor(offsets).astype(int)
    weight = (offsets-base)[:, None]
    peak = 0.
    for first in range(1, leave-HZ, 128):
        i = np.arange(first, min(first+128, leave-HZ))[:, None] + base
        positions = path[i]*(1.-weight) + path[i+1]*weight
        v = np.degrees(np.diff(positions, axis=1))*HZ
        peak = max(peak, float(np.max(abs(np.diff(v, axis=1)))*HZ))
        check(np.max(abs(v)) <= VMAX + 1e-6 and peak <= AMAX, "中途返程速度或加速度越界")
    return peak


def geometry_checker():
    # Local python-fcl wheels are ABI-specific. Never load another Python's build.
    local = HERE / f"simulation-output/py{sys.version_info.major}{sys.version_info.minor}"
    if local.is_dir() and str(local) not in sys.path:
        sys.path.append(str(local))
    from 油纸避碰 import Geometry
    return Geometry(OUTER, 43.)


@dataclass(frozen=True)
class Study:
    model: mj.MjModel
    angles: np.ndarray
    gravity: np.ndarray
    tips: np.ndarray
    cuts: tuple[int, int, int]
    clearance: float
    samples: int
    mass: float
    inlet: np.ndarray
    turn_deg: float
    brake_accel: float
    rest: np.ndarray
    rest_tip: np.ndarray

    def sample(self, k):
        i = int(k)
        w = k-i
        if not w:
            return self.angles[i], self.gravity[i], self.tips[i]
        return tuple(a[i]*(1.-w)+a[i+1]*w for a in (self.angles, self.gravity, self.tips))

    def describe(self):
        print("单枚高位空走，无料，无腕屏。只控制 J1–J6。")
        print("卸力支承位 (°)", np.round(np.degrees(self.rest), 3))
        if self.rest[1] < 0:
            print("实测 J2 在支撑误差范围内。J2 控制目标从 0° 起、回到 0°，"
                  "保留原始测量，不写零，不发负角目标。")
        print("支承位出口中心 XYZ (mm)", self.rest_tip.round(1))
        print("嘴尖中心坐标范围 (mm)", self.tips.min(axis=0).round(1), "至",
              self.tips.max(axis=0).round(1))
        print(f"进场 / 一枚 / 返程 (s) {self.cuts[0]/HZ:.2f} / "
              f"{(self.cuts[1]-self.cuts[0])/HZ:.2f} / {(self.cuts[2]-self.cuts[1])/HZ:.2f}。"
              f"参考限速 {VMAX:g}°/s，工具质量 {self.mass:g} g，质心取 link6 到出口中点。")
        print("管接头末端 XYZ 范围 (mm)", self.inlet.min(axis=0).round(1), "至",
              self.inlet.max(axis=0).round(1))
        travel = np.linalg.norm(self.inlet-self.inlet[0], axis=1).max()
        print(f"接头相对起点最远 {travel:.1f} mm，管轴相对起点最大转向 {self.turn_deg:.1f}°。"
              "位移不等于所需管长，需另核对绑点、松弛、弯折、缠绕和夹点。")
        print(f"模型最低齿尖间隙 {self.clearance:.1f} mm，几何 {self.samples} 个离散样本。"
              "未覆盖软管、现场物体、相邻关节和安装配合面。")
        print(f"已核对中途返程参考，减速 {BRAKE_TICKS/HZ:g} s，"
              f"峰值减速段加速度 {self.brake_accel:.1f}°/s²。", flush=True)


def _study(angles_deg, grams, *, stationary):
    start = home_reference(angles_deg)
    rest_pose = np.radians(angles_deg)
    check(WEIGHT_RANGE[0] <= grams <= WEIGHT_RANGE[1], "检查工具总质量（克）")
    setup = PaperSetup(count=1, lift_mm=LIFT, outer_mm=OUTER, vmax=VMAX,
                       payload_g=grams, assumed_g=grams)
    if stationary:
        _, model, _ = setup.models()
    else:
        model, _, plan = setup.build()
    check((model.nq, model.nu, model.nv) == (6, 6, 6)
          and tuple(model.joint(i).name for i in range(6)) == JOINTS, "六轴模型不符")
    check(np.allclose(model.opt.gravity, [0., 0., -9.81]), "模型重力方向或单位异常")
    if stationary:
        path = start[None, :]
        cuts = (0, 0, 0)
    else:
        check(plan.recipe.count == 1 and plan.recipe.lift_mm == LIFT
              and max(plan.summary["max_acceleration_deg_s2"]) <= 25., "配方或加速度不符")
        approach = transit(start, plan.q[0])
        leave = transit(plan.q[-1], start)
        samples = np.linspace(0., plan.duration, math.ceil(plan.duration*HZ)+1)
        shell = plan.evaluate(samples)[0]
        # Settle for a second at each end of the shell, always stationary at the splice.
        rest = HZ
        path = np.vstack((approach, np.repeat(approach[-1:], rest, axis=0), shell[1:],
                          np.repeat(leave[:1], rest, axis=0), leave[1:]))
        cuts = len(approach)-1, len(path)-len(leave), len(path)-1
        check(np.allclose(path[0], path[-1], atol=1e-10, rtol=0), "返程终点异常")
    lo, hi = model.jnt_range.T
    check(np.isfinite(path).all() and np.all((path >= lo) & (path <= hi)), "参考越限")
    check(np.all(np.abs(np.degrees(path[:, 0])) <= 30.), "超出当前底座扇区")
    brake_accel = 0.
    if not stationary:
        speed = np.degrees(np.diff(path, axis=0))*HZ
        check(np.max(np.abs(speed)) <= VMAX + 1e-6
              and np.max(np.abs(np.diff(speed, axis=0)))*HZ <= 25.01, "参考不连续或速度超限")
        brake_accel = check_brakes(path, cuts)
    
    geo = geometry_checker()
    d = mj.MjData(model)
    gravity = np.empty_like(path)
    tips = np.empty((len(path), 3))
    axes = np.empty_like(tips)
    lowest = math.inf
    # Inspect the measured support and the small lift-off interval. These
    # positions are used only for FK; they are never streamed as targets.
    support = np.linspace(rest_pose, start, 13) if np.any(rest_pose[1:3] < 0) else [rest_pose]
    for i, measured in enumerate(support):
        d.qpos[:] = measured
        mj.mj_fwdPosition(model, d)
        check_contact(model, d, "支承位")
        geo.check(d, 0.)
        tip = d.site("nozzle")
        gap = tip.xpos[2]*1000 - .5*OUTER*math.hypot(*tip.xmat[6:8])
        check(gap >= LIFT, "支承位间隙不足")
        lowest = min(lowest, gap)
        if i == 0:
            rest_tip = tip.xpos*1000.
            rest_axis = tip.xmat.reshape(3, 3)[:, 2].copy()
    # Verify every commanded pose and every midpoint. Gravity is computed
    # independently at rest (no velocity, acceleration, or simulated effort).
    for k in range(2*len(path)-1):
        i, mid = divmod(k, 2)
        d.qpos[:] = .5*(path[i]+path[i+1]) if mid else path[i]
        mj.mj_fwdPosition(model, d)
        check_contact(model, d, f"{k/(2*HZ):.3f} s")
        geo.check(d, k/(2*HZ))
        tip = d.site("nozzle")
        gap = 1000.*tip.xpos[2] - .5*OUTER*math.hypot(*tip.xmat[6:8])
        check(gap >= LIFT, f"规划齿尖间隙只有 {gap:.2f} mm")
        lowest = min(lowest, gap)
        if not mid:
            mj.mj_fwdVelocity(model, d)
            gravity[i] = d.qfrc_bias
            tips[i] = tip.xpos*1000.
            axes[i] = tip.xmat.reshape(3, 3)[:, 2]
    check(np.all(np.abs(gravity) <= MAX_GRAVITY) and np.isfinite(tips).all(), "静态重力项或位置异常")
    check(geo.samples == len(path)*2-1+len(support), "几何采样不完整")
    # V3.1 reuses V2/接头.py. Barb ends at old local z=80 mm, metal rim
    # at z=-10 mm. This estimates the rigid fitting only, never hose tension.
    inlet = np.vstack((rest_tip+90.*rest_axis, tips + 90.*axes))
    turn = np.degrees(np.arccos(np.clip(axes @ rest_axis, -1., 1.))).max()
    for arr in path, gravity, tips, inlet, rest_pose, rest_tip:
        arr.flags.writeable = False
    return Study(model, path, gravity, tips, cuts, lowest, geo.samples, grams,
                 inlet, float(turn), brake_accel, rest_pose, rest_tip)

def build_hold(angles_deg, grams):
    return _study(angles_deg, grams, stationary=True)


def build(angles_deg, grams):
    return _study(angles_deg, grams, stationary=False)
