"""Commissioning only. Default reads J1–J6. --preview never opens CAN.

Only for the mechanically supported, verified, unloaded D17 B601-RS. The
operator must have independent protective stop and fall protection. Neither
process exit nor silence on CAN is a stop command. Never use shutdown() or
MotorBridge's context manager here: those can cut torque without support.
"""
from __future__ import annotations

import argparse
from collections import deque
from contextlib import contextmanager
import fcntl
import math
import os
from pathlib import Path
import select
import signal
from statistics import median
import sys
import termios
import time

import mujoco as mj
import numpy as np

from arm_check import ARM, STATIONARY_SAMPLES, survey, show_pose
from b601_rs import MODELS, NAMES, RebotArm
from rs_velocity import estimate_velocity
from hold_probe import LABELS, enable_only, select_hold
from shell_path import (RS_STEP_DEG, build, build_hold, home_reference, check, retreat,
                  JOINTS, HZ, KP, KD, MAX_GRAVITY)
from 油纸六轴 import ROOT, require_fresh, StatusFrame

sys.path.insert(0, str(ROOT / "B601-RS/lerobot-b601/tools"))
try:
    from robstride_feedback_watch import RobStrideFeedbackWatch, B601_RS_LIMITS
finally:
    sys.path.pop(0)

PERIOD_NS = 1_000_000_000 // HZ
MAX_NS = 2*PERIOD_NS
TOL_DEG = 1.8
MAX_TORQUE = (4., 12., 10., 4., 3., 3.)
DRY_ESTIMATE_G = 120.
REST_SPEED = .05       # rad/s, low-pass d(position)/dt, per axis
# Single-sample trip points only. RS-06 can report isolated ~0.21 rad/s
# even with a fixed encoder position. Never use these to certify arrival.
REST_PEAK = (.25, .25, .25, .15, .15, .15)
REST_SPAN = .06        # degrees, peak to peak in a stationary window
STILL_TICKS = HZ//4
LOWER = np.array([-2.8, 0., 0., -1.57, -1.57, -3.14])
UPPER = np.array([2.8, 3.14, 3.14, 1.57, 1.57, 3.14])


def driver():
    # Add only the known local 3.12 environment as a fallback for MotorBridge.
    location = Path.home()/".venvs/rebot-b601-rs/lib/python3.12/site-packages"
    if sys.version_info[:2] == (3, 12) and location.is_dir() and str(location) not in sys.path:
        sys.path.append(str(location))
    check(not os.getenv("MOTORBRIDGE_LIB"), "请取消自定义 MOTORBRIDGE_LIB")
    import motorbridge
    check(motorbridge.__version__ == motorbridge.abi_version() == "0.5.6",
          "本入口只核对了 MotorBridge 0.5.6")
    return motorbridge.Controller


def start_angles(rows):
    check(tuple(r.motor for r in rows) == ARM, "只接受 J1–J6，顺序不能改变")
    issues = []
    for r in rows:
        if r.mode != 0:
            issues.append(f"J{r.motor} 控制模式 {r.mode}，要求 MIT (0)")
        if not 45. <= r.low <= r.high <= 51.:
            issues.append(f"J{r.motor} 母线 {r.low:.2f}–{r.high:.2f} V，要求 45–51 V")
        if not 0 <= r.peak_iq < .10:
            issues.append(f"J{r.motor} |Iq|峰值 {r.peak_iq:.4f} A，要求 <0.10 A")
        # The SDK's example 10 specifically avoids mechVel as a velocity
        # estimate. 0x701B is retained for diagnostics only.
        if not 0 <= r.span <= REST_SPAN:
            issues.append(f"J{r.motor} 起姿不稳，位置极差 {r.span:.3f}°")
    check(not issues, "未确认卸力静止状态。请先确认防坠和机械支撑，勿直接重跑。\n"
          + "\n".join(issues))
    result = np.asarray([r.degrees for r in rows])
    home_reference(result)
    return result


def inspect_start(rows, *, brief=False):
    issues = show_pose(rows, verbose=not brief)
    deg = start_angles(rows)
    if deg[1] < 0:
        if not brief:
            print(f"折叠区内，实测 J2 {deg[1]:+.3f}°。"
                  "只在支承附近接受小负反馈。J2 首末控制目标为 0°，不更改零位。")
        # The generic FK diagnostic still reports the raw URDF discrepancy.
        # Contact or a different out-of-range joint is never excused here.
        issues = [issue for issue in issues if not issue.startswith("J2 ")]
    if -RS_STEP_DEG/2 <= deg[2] < 0:
        issues = [issue for issue in issues if not issue.startswith("J3 ")]
    check(not issues, "，".join(issues))
    return deg


def reread(expected, *, brief=False):
    # Check position, actual per-joint sample time, current and bus voltage.
    rows = survey(ARM, rounds=STATIONARY_SAMPLES, verbose=not brief)
    current = start_angles(rows)
    for r in rows:
        check(r.position_speed_peak is not None and 0 <= r.position_speed_peak < REST_SPEED,
              f"J{r.motor} 支承位位置差分速度峰值 {r.position_speed_peak} rad/s，"
              f"位置极差 {r.span:.3f}°，未确认静止")
    check(np.max(np.abs(expected - current)) < .05, "现场起姿已改变，停止。须重新检查路径")


def verify_one(status, i, state, target, tolerance):
    check(status.mode_state == state and not status.fault_bits,
          f"J{i+1} 状态 {status.mode_state} 故障位 {status.fault_bits:#x}")
    check(all(map(math.isfinite, (status.temperature_c, status.vel, status.pos, status.torq)))
          and 1 <= status.temperature_c < 60, f"J{i+1} 温度或反馈异常")
    check(abs(status.vel) < .55 and abs(status.torq) < MAX_TORQUE[i],
          f"J{i+1} 速度 {status.vel:+.4f} rad/s 或力矩 {status.torq:+.3f} Nm 异常")
    check(abs(status.pos-target) < math.radians(tolerance),
          f"J{i+1} 跟踪偏差 {math.degrees(status.pos-target):+.3f}°，限值 {tolerance:g}°")


def check_rest_sample(i, status, stage):
    limit = REST_PEAK[i]
    check(abs(status.vel) < limit, f"J{i+1} {stage}速度 {status.vel:+.4f} rad/s，"
          f"单帧限值 {limit:g} rad/s，位置 {math.degrees(status.pos):+.3f}°，禁止继续")


class SupportStillness:
    """One window per fixed support phase, with six independent time series."""
    def __init__(self):
        self.history = deque(maxlen=STILL_TICKS)
        self.reset()

    def reset(self):
        self.history.clear()
        self.filtered = [0.] * 6
        self.transferring = False
        self.confirmed = False

    def add(self, frames, *, transferring_j2=False):
        self.confirmed = False
        check(len(frames) == 6, "支承位反馈不完整")
        if self.history:
            for i, (prev, cur) in enumerate(zip(self.history[-1], frames), 1):
                dt_ns = cur.received_monotonic_ns - prev.received_monotonic_ns
                check(0 < dt_ns <= 2*MAX_NS, f"J{i} 支承位反馈时间未更新或间隔异常，禁止继续")
                v = estimate_velocity(self.filtered[i-1], prev.pos, cur.pos, dt_ns*1e-9)
                check(abs(v) < REST_SPEED, f"J{i} 支承位位置差分速度 {v:+.4f} rad/s，禁止继续")
                self.filtered[i-1] = v
        if self.transferring and not transferring_j2:
            # A new stationary window must never reuse a transfer sample.
            self.history.clear()
        self.transferring = transferring_j2
        self.history.append(tuple(frames))
        if len(self.history) < STILL_TICKS:
            return
        for i, group in enumerate(zip(*self.history), 1):
            positions = [f.pos for f in group]
            span = math.degrees(max(positions)-min(positions))
            # J2 intentionally settles from its nominal 0° command onto
            # the measured negative support as stiffness is removed. Its
            # transition is guarded separately and cannot count as rest.
            check(span <= REST_SPAN or (i == 2 and transferring_j2),
                  f"J{i} 支承位 {STILL_TICKS} 帧位置极差 {span:.3f}°，未确认静止，禁止继续")
        self.confirmed = not transferring_j2

    def require_full(self):
        check(self.confirmed, "支承位连续反馈不足或未通过检查，禁止继续")


class Drives:
    """Exactly six registered drives. Non-actuating close, including on faults."""
    def __init__(self, factory, watch_factory=RobStrideFeedbackWatch):
        ids = dict(zip(JOINTS, ((i, 253) for i in ARM)))
        scales = dict(zip(JOINTS, (B601_RS_LIMITS[m] for m in MODELS)))
        check(JOINTS == NAMES, "关节次序与 SDK 不符")
        self.robot = RebotArm(factory, KP, KD)
        self.watch = watch_factory("can0", ids, scales)
        self.energized = False
        self.enable_attempts = 0
        self.enabled_acks = 0
        self.mit_cycles = 0
        self.after = None
        self.issued = [0]*6
        try:
            self.robot.connect()
            self.motors = [self.robot._motor_map[name] for name in JOINTS]
        except BaseException:
            self.close()
            raise

    def close(self):
        try:
            self.robot.close()   # free only, never shutdown/disable_all
        finally:
            self.watch.close()

    def replies(self):
        self.watch.drain()
        if self.watch.first_fault is not None:
            name, status = self.watch.first_fault
            raise RuntimeError(f"{name} 报告故障 {status.fault_bits:#x}")
        return self.watch.reply_snapshot()

    def switch(self, q, enable):
        # Both operations take place only at a supported rest, on operator request.
        temps = []
        for i, name in enumerate(JOINTS):
            issued = time.monotonic_ns()
            if enable:
                self.energized = True
                self.enable_attempts += 1
            self.robot.switch_joint(name, enable)
            # MotorBridge can return on a type-24 report. Wait only for the
            # *same* command's type-2 reply, never reissue a motor command.
            while True:
                frames = self.replies()
                now = time.monotonic_ns()
                if name in frames and frames[name].received_monotonic_ns > issued:
                    break
                check(now-issued < 40_000_000, f"J{i+1} 缺少本轮类型 2 应答")
                time.sleep(.0002)
            require_fresh(frames, (name,), .04, now, after_monotonic_ns=issued)
            st = frames[name]
            check(issued < st.received_monotonic_ns <= now and now-issued < 40_000_000,
                  f"{name} 应答时间异常")
            verify_one(st, i, 2 if enable else 0, q[i], .25)
            # A single switch reply cannot establish stillness. Require the
            # preceding rest checks and a tight position match on any spike.
            check_rest_sample(i, st, "使能时" if enable else "待机时")
            if abs(st.vel) >= REST_SPEED:
                delta = math.degrees(st.pos-q[i])
                check(abs(delta) <= REST_SPAN, f"J{i+1} 支承位速度 {st.vel:+.4f} rad/s，"
                      f"位置变化 {delta:+.3f}°，禁止继续")
            if enable:
                self.enabled_acks += 1
            temps.append(round(st.temperature_c, 1))
        self.energized = enable
        return temps

    def setpoint(self, q, tau, *, j2_gain=1.):
        check(self.energized and len(self.motors) == 6
              and q.shape == tau.shape == (6,) and np.isfinite(q).all()
              and np.all((q >= LOWER) & (q <= UPPER)) and 0. <= j2_gain <= 1.
              and np.all(np.abs(tau) <= MAX_GRAVITY), "控制请求异常")
        kp = KP.copy()
        kp[1] *= j2_gain
        self.send_control(q, tau, kp, KD)

    def send_control(self, q, tau, kp, kd):
        check(self.energized and len(self.motors) == 6
              and all(x.shape == (6,) and np.isfinite(x).all() for x in (q, tau, kp, kd))
              and np.all((q >= LOWER) & (q <= UPPER)) and np.all(np.abs(tau) <= MAX_GRAVITY)
              and np.all((kp >= 0) & (kp <= KP)) and np.all((kd >= 0) & (kd <= KD)),
              "六轴 MIT 目标、前馈或增益越界")
        self.after = time.monotonic_ns()
        self.robot.arm.send_mit(pos=q, kp=kp, kd=kd, tau=tau, before_send=self._stamp)
        self.mit_cycles += 1

    def _stamp(self, i):
        self.issued[i] = time.monotonic_ns()
        check(self.issued[i]-self.after < PERIOD_NS, "单组发送超时")

    def feedback(self):
        snapshot = self.replies()
        now = time.monotonic_ns()
        check(self.after is not None and 0 < now-self.after <= MAX_NS, "应答超时")
        check(set(snapshot) == set(JOINTS), "六轴反馈不完整")
        require_fresh(snapshot, JOINTS, MAX_NS/1e9, now, after_monotonic_ns=self.after)
        for i, name in enumerate(JOINTS):
            stamp = snapshot[name].received_monotonic_ns
            check(self.after <= self.issued[i] < stamp <= now, f"{name} 非本轮控制反馈")
        # Also fail if newer telemetry indicates a mode change or overheat.
        reports = self.watch.snapshot()
        for i, name in enumerate(JOINTS):
            latest = reports.get(name)
            if latest and latest.received_monotonic_ns > snapshot[name].received_monotonic_ns:
                check(latest.received_monotonic_ns <= now, f"{name} 主动上报时钟异常")
                verify_one(latest, i, 2, snapshot[name].pos, TOL_DEG)
        return [snapshot[name] for name in JOINTS]


class Watchdog:
    """Absolute FK and tracking checks on the fresh measurement for the last command."""
    def __init__(self, study):
        self.s = study
        self.d = mj.MjData(study.model)
        self.max_error = 0.
        self.min_gap = math.inf
        self.still = SupportStillness()

    def inspect(self, target, tip_ref, frames, *, supported=False, settled=False,
                unloaded=False, transferring=False):
        check(len(frames) == 6, "反馈数量异常")
        returning_j2 = transferring and self.s.rest[1] < 0
        for i, f in enumerate(frames):
            verify_one(f, i, 2, target[i], .35 if supported else TOL_DEG)
            if settled:
                check_rest_sample(i, f, "支承位")
                check(abs(f.pos-target[i]) < math.radians(.25),
                      f"J{i+1} 未稳定到达支承位，禁止卸力")
            if returning_j2 and i == 1:
                check(self.s.rest[1]-math.radians(REST_SPAN) <= f.pos <= math.radians(REST_SPAN),
                      f"J2 卸力过渡位置 {math.degrees(f.pos):+.3f}° 偏离支撑区间，禁止继续")
            if unloaded:
                check(abs(f.pos-self.s.rest[i]) < math.radians(.15),
                      f"J{i+1} 未回到本次卸力支承位置，禁止下使能")
            self.d.qpos[i] = f.pos
        if settled:
            self.still.add(frames, transferring_j2=returning_j2)
        else:
            self.still.reset()
        lo, hi = self.s.model.jnt_range.T
        valid = (self.d.qpos >= lo) & (self.d.qpos <= hi)
        # The encoder can rest just below zero on the rubber support. Limit
        # that measurement to this identified fold and the first/last 0.5°.
        # Keep the actual value for FK. No change to MJCF or command limits.
        if (self.s.rest[1] < 0 and math.radians(-.25) <= self.d.qpos[1] < 0
                and 0 <= target[1] <= math.radians(.5)
                and np.max(abs(self.d.qpos-self.s.rest)) < math.radians(1.)):
            valid[1] = True
        # At a calibrated zero, a type-2 reading can be one count negative.
        # Only feedback gets this allowance. Keep raw positions for FK.
        for i in (1, 2):
            if (abs(self.s.rest[i]) <= math.radians(RS_STEP_DEG)
                    and 0 <= target[i] <= math.radians(RS_STEP_DEG)
                    and -math.radians(RS_STEP_DEG) <= self.d.qpos[i] < 0):
                valid[i] = True
        check(np.all(valid), "反馈超出关节限位")
        mj.mj_fwdPosition(self.s.model, self.d)
        tip = self.d.site("nozzle")
        xyz = tip.xpos*1000.
        error = np.linalg.norm(xyz-tip_ref)
        gap = xyz[2]-5.5*math.hypot(*tip.xmat[6:8])
        check(not self.d.ncon and gap > 45. and error < 15., "估算间隙、接触或出口偏差异常")
        self.max_error = max(self.max_error, error)
        self.min_gap = min(self.min_gap, gap)


def check_terminal():
    check(sys.stdin.isatty() and sys.stdout.isatty()
          and os.tcgetpgrp(sys.stdin.fileno()) == os.getpgrp(), "只能在现场前台交互终端运行")
    flags = termios.tcgetattr(sys.stdin.fileno())[3]
    check(flags & termios.ICANON and flags & termios.ISIG, "需要正常终端行输入和信号")


def ack(word, reason):
    check_terminal()
    check(input(reason + f" 输入 {word} 并回车，其他输入取消。\n> ").strip() == word, "已取消")


class StopRequest:
    """Signals can arrive inside a six-axis write. Only latch a request."""
    def __init__(self):
        self.requested = False

    def request(self, signum=None, frame=None):
        self.requested = True


@contextmanager
def controlled_signals(stop):
    saved = {}
    try:
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGTSTP):
            saved[sig] = signal.signal(sig, stop.request)
        yield
    finally:
        for sig, handler in saved.items():
            signal.signal(sig, handler)


def human_gate(word, message, hold):
    """Require a new line typed after this prompt. Continue measuring at rest."""
    check_terminal()
    fd = sys.stdin.fileno()
    termios.tcflush(fd, termios.TCIFLUSH)
    go = word == "GO"
    prompt = ("15 秒内输入 GO 回车，其余输入或 Ctrl+C 取消进场。" if go else
              "确认支撑承重后输入 REST 回车。等待期间持续监测，不超时卸力。")
    print(message, prompt, flush=True)
    deadline = time.monotonic()+15.
    while True:
        if hold() and go:
            return False
        if go and time.monotonic() >= deadline:
            return False
        if select.select([fd], [], [], 0)[0]:
            line = os.read(fd, 4096)
            if line == word.encode("ascii")+b"\n":
                return True
            if go:
                return False
            print("尚未确认支撑，继续保持。", prompt, flush=True)


def execute(drive, study, gate=human_gate, stop=None, *, automatic=False, hold_only=False):
    """Ctrl+C requests a measured return. A fault never starts a return."""
    stop = stop or StopRequest()
    watch = Watchdog(study)
    zero_feed = hold_only and not np.any(study.gravity)
    peak_offset = np.zeros(6)
    peak_torque = np.zeros(6)
    enter, leave, last = study.cuts
    previous = None
    ramp = np.linspace(0., 1., HZ+1)
    ramp = ramp**2*(3.-2.*ramp)

    ceiling = 1.
    startup_abort = None
    trace = deque(maxlen=130)

    def tick(k, factor=1., supported=False, settled=False, unloaded=False, releasing=False):
        nonlocal previous
        now = time.monotonic_ns()
        check(previous is None or 0 < now-previous <= MAX_NS, "控制周期超时")
        previous = now
        target, tau, tip = study.sample(k)
        # At the recorded J2 rest there is a small static offset from the
        # 0° reference. Ramp stiffness with gravity; never step the spring.
        drive.setpoint(target, tau*factor, j2_gain=factor if study.rest[1] < 0 else 1.)
        left = (now+PERIOD_NS-time.monotonic_ns()) / 1e9
        if left > 0:
            time.sleep(left)
        frames = drive.feedback()
        if k == 0 and len(trace) < trace.maxlen and len(frames) == 6:
            trace.append((factor, frames[1].pos, frames[2].pos, frames[1].torq, frames[2].torq))
        watch.inspect(target, tip, frames, supported=supported,
                      settled=settled, unloaded=unloaded,
                      transferring=releasing and factor < 1.)
        if hold_only:
            np.maximum(peak_offset, np.abs(np.degrees(watch.d.qpos-study.rest)), out=peak_offset)
            np.maximum(peak_torque, [abs(f.torq) for f in frames], out=peak_torque)
        check(time.monotonic_ns()-now <= MAX_NS, "控制周期超时")
        return stop.requested

    def report_ramp():
        print("[RAMP] 补偿比例 J2° J3° J2反馈Nm J3反馈Nm", file=sys.stderr)
        for index, (gain, q2, q3, t2, t3) in enumerate(trace):
            if index % 10 == 0 or index == len(trace)-1:
                print(f"{gain:.3f} {math.degrees(q2):+.3f} {math.degrees(q3):+.3f} "
                      f"{t2:+.3f} {t3:+.3f}", file=sys.stderr)

    def hold():
        return tick(0, ceiling, supported=True, settled=True)

    if stop.requested:
        print("已取消，未使能。")
        return
    if automatic:
        check(np.allclose(home_reference(np.degrees(study.rest)), study.angles[0])
              and study.mass == DRY_ESTIMATE_G,
              "自动模式需要本机空管配置和原支承位")
    print("[ENABLE] 本轮 Home 实测角度 (°)", np.degrees(study.rest).round(3),
          "即将请求 J1–J6 使能。", flush=True)
    drive.switch(study.rest, True)
    print("[ENABLE] 6/6 已回读运行态 mode=2，故障位 0。开始 MIT 保持。", flush=True)
    # Detect displacement away from the entire measured-to-command interval.
    # Never advance the shell or increase compensation after a sustained shift.
    lo = np.minimum(study.rest, study.angles[0])
    hi = np.maximum(study.rest, study.angles[0])
    consecutive = np.zeros(6, dtype=int)
    try:
        for a in ramp:
            tick(0, a, supported=True)
            offset = np.maximum(lo-watch.d.qpos, watch.d.qpos-hi)
            consecutive = np.where(offset > math.radians(.15), consecutive+1, 0)
            if np.any(consecutive >= 3):
                i = int(np.argmax(consecutive))
                ceiling = float(a)
                startup_abort = (f"J{i+1} 连续偏离支承区间，偏移 {math.degrees(offset[i]):.3f}°，"
                                 f"停止增加补偿 ({ceiling:.1%})，取消进场")
                print(startup_abort, flush=True)
                stop.request()
                break
        for _ in range(STILL_TICKS):
            hold()
        watch.still.require_full()
    except BaseException:
        report_ramp()
        raise
    # From new type-2 MIT replies only, not the target, cache or enable ACKs.
    measured = [median(row[i].torq for row in watch.still.history) for i in (1, 2)]
    print(f"[MIT] 六轴连续 {STILL_TICKS} 轮反馈通过。J2/J3 反馈力矩中位 "
          f"{measured[0]:+.3f} / {measured[1]:+.3f} Nm，"
          f"重力前馈 {ceiling*study.gravity[0,1]:+.3f} / {ceiling*study.gravity[0,2]:+.3f} Nm。", flush=True)
    # If neither load-bearing joint shows any response, stay on the support.
    # Torque telemetry is diagnostic, never a measurement of support forces.
    no_response = not zero_feed and not any(measured)
    if no_response:
        print("J2、J3 均无力矩反馈，取消进场。", flush=True)
        stop.request()
    if hold_only and not stop.requested:
        print("[HOLD] 原支承位保持 2 秒，不启动裱花轨迹。", flush=True)
        for _ in range(2*HZ):
            if hold():
                break
    if not hold_only and not stop.requested and not automatic:
        if gate("GO", "已使能。仅在起姿稳定、全程清场且独立急停就绪时进场。", hold) is not True:
            stop.request()

    k = 0
    if hold_only or stop.requested:
        print("未进场，复核原支撑位。", flush=True)
    else:
        print("开始进场。Ctrl+C 请求受控返程，危险时使用独立急停。", flush=True)
        while k < last and not stop.requested:
            k += 1
            tick(k)
            if k == enter:
                print("高位单枚，无料。", flush=True)
            elif k == leave:
                print("返程，回到本轮起始支承位。", flush=True)
        if k < last:
            print("收到返程请求。" + ("继续既定返程。" if k >= leave-HZ else
                  "沿已检查的轨迹减速并原路返回。") + "请保持清场。", flush=True)
            for index in retreat(k, study.cuts):
                tick(index)

    # The last planned sample alone does not authorize torque release.
    # Both modes require fresh settled feedback before and during unloading.
    for _ in range(HZ//2):
        tick(0, ceiling, supported=bool(startup_abort))
    for _ in range(HZ//2):
        hold()
    watch.still.require_full()
    if automatic:
        print("Home 稳定，逐渐撤去重力补偿并核对原支承位。", flush=True)
    else:
        check(gate("REST", "已回到本轮 Home。目视确认原有机械支撑已承重。", hold) is True,
              "没有收到支撑确认，不卸力")
    for _ in range(STILL_TICKS):
        hold()
    for a in ramp[::-1]:
        tick(0, a*ceiling, supported=True, settled=True, releasing=True)
    # Verify the unpowered-equivalent rest with an entirely new window.
    watch.still.reset()
    for _ in range(STILL_TICKS):
        tick(0, 0., supported=True, settled=True, unloaded=True)
    watch.still.require_full()
    temps = drive.switch(study.rest, False)
    print("六轴待机已回读。温度 (°C)", temps)
    if hold_only:
        print("[HOLD] 相对起点最大偏移 °", peak_offset.round(3),
              "反馈力矩绝对峰值 Nm", peak_torque.round(3))
    print(f"本轮反馈正解最大位置偏差 {watch.max_error:.1f} mm，最低估算间隙 {watch.min_gap:.1f} mm。")
    if startup_abort:
        report_ramp()
        return startup_abort
    return not no_response


def stop_signal(signum, frame):
    raise InterruptedError(f"收到信号 {signum}")


class Preview:
    """Ideal response for rehearsing operator input only. No motor interface."""
    def switch(self, q, enable):
        print("【纯离线】模拟" + ("使能" if enable else "下使能"), flush=True)
        return [25.]*6

    def setpoint(self, q, tau, *, j2_gain=1.):
        self.q = q.copy()
        self.tau = tau.copy()
        self.q[1] += (1.-j2_gain)*math.radians(-.188)

    def feedback(self):
        now = time.monotonic_ns()
        return [StatusFrame(x, 0., t, 25., 0, 2, now, now) for x, t in zip(self.q, self.tau)]


def preview():
    check_terminal()
    print("【纯离线】不打开 CAN。仅排练终端交互，理想反馈，未模拟实物负载、故障或支撑。"
          "采用上一次支承角度、假设负载 120 g。不要把示例当成实时测量。", flush=True)
    study = build([.176, -.188, .266, -.057, -.896, -.007], DRY_ESTIMATE_G)
    study.describe()
    stop = StopRequest()
    with controlled_signals(stop):
        execute(Preview(), study, stop=stop)
    print("【纯离线】交互排练结束。未访问 CAN。")


def choose_run():
    """A deliberate choice on the foreground terminal, never a default on EOF."""
    print("D17 六轴高位空走 · 单枚贝壳 · M7 不动 · Ctrl+C 请求返程")
    print("确认 J6 零位与花嘴安装方向、出口坐标和模型一致，本轮 Home 已承重、空管松弛、全程清场且独立急停和防坠就绪。")
    print("1  自动执行。检查通过即使能、运动，回 Home 稳定后自动卸力。")
    print("0  逐步提示。分别确认待机、使能、进场和卸力。")
    choice = input("立即执行请按 1，按提示操作请按 0，然后回车。其他输入取消。\n> ").strip()
    check(choice in ("0", "1"), "已取消，未控制电机")
    return choice == "1"


def prepare(deg, automatic, *, hold_only=False):
    home_reference(deg)
    if automatic:
        grams = DRY_ESTIMATE_G
        print(f"六轴起姿通过。V3.1、43 mm 金属嘴、空管，工具按 {grams:g} g 估算。正在检查模型…", flush=True)
    else:
        value = input("随腕工具克数，当前空管配置回车或输入 DRY 使用 120 g 估算。\n> ").strip()
        if value in ("", "DRY"):
            grams = DRY_ESTIMATE_G
        else:
            grams = float(value)
    study = (build_hold if hold_only else build)(deg, grams)
    if automatic:
        action = "仅原位保持" if hold_only else f"空走约 {study.cuts[-1]/HZ:.0f} 秒"
        print(f"模型嘴尖 XYZ {study.rest_tip.round(1)} mm，最低预计间隙 {study.clearance:.1f} mm，"
              f"{action}。", flush=True)
    else:
        study.describe()
        value = input("可选实测出口 X Y Z（mm，空格分隔）。已核实工具安装与模型一致时回车。\n> ").strip()
        if value:
            xyz = np.array([float(v) for v in value.split()])
            check(xyz.shape == (3,) and np.linalg.norm(xyz-study.rest_tip) < 10., "实物姿态偏离模型")

    return study


def session(*, hold_only=False, probe=None):
    check_terminal()
    if probe:
        check(probe in LABELS and hold_only, "对照试验禁止进场")
        ack("1", LABELS[probe] + "。确认已重新上电、无残留控制、独立支撑可承受全重，"
            "J6 工具已核实，空管松弛且急停、防坠就绪。仅 J1–J6。")
        automatic = True
    elif hold_only:
        ack("1", "确认当前折叠位已承重、J6 与工具安装方向已核实，空管松弛，清场、急停和防坠就绪。"
            "使能六轴并原位保持，稳定后自动卸力。不会展开或驱动 M7。")
        automatic = True
    else:
        automatic = choose_run()
    print("[CHECK] 只读起姿检查，尚未发使能。", flush=True)
    controller = driver()
    deg = inspect_start(survey(ARM, verbose=not automatic), brief=automatic)
    s = prepare(deg, automatic, hold_only=hold_only)
    if probe in ("zero", "sdk"):
        s = select_hold(s, probe)
    if not automatic:
        ack("STANDBY", "确认空管无牵绊、机械支撑已承重且已卸力，允许请求六轴待机。")
    reread(deg, brief=automatic)
    check_terminal()
    print("[STANDBY] 即将请求六轴待机，尚未发使能。", flush=True)
    drive = Drives(controller)
    try:
        temps = drive.switch(s.rest, False)
        print("[STANDBY] 6/6 已回读待机 mode=0，尚未发使能。温度 (°C)", temps, flush=True)
    finally:
        drive.close()
    if not automatic:
        ack("ARM", "允许在支撑上使能 J1–J6 并建立重力补偿。后续还需 GO 才会进场。")
    reread(deg, brief=automatic)
    check_terminal()
    # Open a clean listener for enable after the second rest measurement.
    drive = Drives(controller)
    try:
        stop = StopRequest()
        with controlled_signals(stop):
            if probe == "enable":
                responded = enable_only(drive, s.rest, stop)
            else:
                responded = execute(drive, s, stop=stop, automatic=automatic, hold_only=hold_only)
    finally:
        if drive.energized:
            print(f"[ENABLE] 尝试 {drive.enable_attempts}/6，核验通过 {drive.enabled_acks}/6，"
                  f"完整发送 MIT {drive.mit_cycles} 轮。", file=sys.stderr, flush=True)
            print("\a中断，电机可能仍使能！立即按现场规程操作独立急停和防坠。"
                  "程序不会自动回零、重试或卸力。", file=sys.stderr, flush=True)
        drive.close()
    # Verify the unpowered rest separately. This is strictly read-only,
    # with no retry, zeroing, or re-enable if the pose has changed.
    time.sleep(.4)
    final = start_angles(survey(ARM, rounds=3, verbose=not automatic))
    check(np.max(abs(final-deg)) < .3, "卸力后起姿有变化，请检查支撑。不会再次使能")
    print("已卸力并复核支承位。六轴角度 (°)", final.round(3))
    if isinstance(responded, str):
        check(False, responded)
    check(responded is not False, "J2、J3 力矩反馈均为零，未执行轨迹")


def main():
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    group = ap.add_mutually_exclusive_group()
    group.add_argument("--probe", choices=tuple(LABELS), help="独立支撑下的单项测试：纯使能、零前馈、原厂重力")
    group.add_argument("--run", action="store_true", help="实机高位空走，1 自动执行，0 逐步确认")
    group.add_argument("--hold", action="store_true", help="仅原支承位六轴上力测试，保持后卸力，不展开")
    group.add_argument("--check-path", action="store_true", help="只读六轴并验算本轮完整空走，不使能")
    group.add_argument("--preview", action="store_true", help="纯离线练习 GO、Ctrl+C 和 REST，不打开 CAN")
    args = ap.parse_args()
    try:
        if args.preview:
            preview()
            return 0
        with Path(__file__).open("rb") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                print("已有空走或回正程序占用。若旧程序仍在等待输入 XYZ，请在原终端按 Ctrl+C 退出。", file=sys.stderr)
                return 2
            if args.run or args.hold or args.probe:
                signal.signal(signal.SIGHUP, stop_signal)
                session(hold_only=args.hold or bool(args.probe), probe=args.probe)
            else:
                print("只读六轴起姿检查，未授权运动。")
                deg = inspect_start(survey(ARM))
                if args.check_path:
                    build(deg, DRY_ESTIMATE_G).describe()
                reread(deg, brief=True)
                print(f"六轴 {STATIONARY_SAMPLES} 轮位置差分静止检查通过。")
                print("进入起姿窗口。未使能，仍需核准设备、支承、负载和急停。")
    except (Exception, KeyboardInterrupt) as exc:
        print(f"中止，{exc or type(exc).__name__}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
