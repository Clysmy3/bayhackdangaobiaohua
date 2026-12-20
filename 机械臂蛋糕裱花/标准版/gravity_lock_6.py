"""Six-axis example 10. Default is offline. Only --live can open CAN.

The SDK sees an in-memory arm only. Never call its start/end/safe_home:
the original hardware profile includes a gripper. Manual guidance is not
force sensing. Use an independent restraint and a physical stop.
"""
import argparse
import fcntl
import math
from pathlib import Path
import runpy
import signal
import sys
import time
from types import SimpleNamespace

import mujoco as mj
import numpy as np

import dry_run as live
from hold_probe import SDK
from shell_path import (build_hold, check, geometry_checker, HZ, JOINTS,
                        KP, KD, MAX_GRAVITY)

EXAMPLE = SDK / "example/10_gravity_compensation_lock.py"
NEAR = math.radians(1.)
PERIOD = 1 / HZ


class Computation:
    """Run the original velocity lock callback against a six-value memory buffer."""
    num_joints = 6
    _mit_kp = KP
    _mit_kd = KD

    def __init__(self, q):
        old_path = sys.path[:]
        handler = signal.getsignal(signal.SIGINT)
        try:
            cls = runpy.run_path(str(EXAMPLE))["VelocityLockGravityCompensation"]
        finally:
            signal.signal(signal.SIGINT, handler)
            sys.path[:] = old_path
        pkg = sys.modules["reBotArm_control_py"]
        check(Path(pkg.__file__).resolve().parent == SDK / "reBotArm_control_py", "SDK 来源异常")
        self.robot = SimpleNamespace(arm=self, has_gripper=False)
        self.ctrl = cls(self.robot)
        self.ctrl._resolve_params(6)
        check(tuple(self.ctrl._gc_model.names)[1:] == JOINTS+("gripper_joint1","gripper_joint2"),
              "原厂动力学模型不匹配")
        self.ctrl._log_every = 0
        self.ctrl._transition_q_hold = q.copy()
        self.command = None
        self.limited = np.zeros(6, dtype=bool)
        # Keep a 0.1% margin on J4 only, where the old gripper model
        # predicts 2.00065 Nm at neutral. Never raise the 2 Nm output cap.
        self.ctrl._tau_scale[3] *= .999
        self.gravity(q)
        self.ctrl._end_effector_speed(q, np.zeros(6))

    def get_positions(self):
        return self.q.copy()

    def send_mit(self, *, pos, vel, kp, kd, tau):
        check(np.all(vel == 0), "原厂速度目标发生变化")
        # Keep actuator limits even when the SDK model predicts more gravity.
        # Reject entry if the initial static support already requires saturation.
        check(np.isfinite(tau).all(), "无效的原厂重力反馈")
        bounded = np.clip(tau, -MAX_GRAVITY, MAX_GRAVITY)
        limited = bounded != tau
        if np.any(limited & ~self.limited):
            print("前馈限幅，保持支撑并回到起点。关节", np.where(limited)[0]+1, flush=True)
        self.limited |= limited
        self.ctrl._integral[limited] = 0.
        self.command = tuple(a.copy() for a in (pos, bounded, kp, kd))

    def gravity(self, q):
        tau = self.ctrl._gravity_comp_torque(q)
        check(np.all(abs(tau) <= MAX_GRAVITY), f"原厂前馈超出六轴限制 {tau}")
        return tau

    def step(self, q):
        self.q = q
        if self.ctrl._transition_started_at is None:
            self.ctrl._transition_started_at = time.perf_counter()
            self.ctrl._transition_q_hold = q.copy()
        self.command = None
        self.ctrl._loop_cb(self.robot, PERIOD)
        check(self.command is not None, "原厂回调未生成目标")
        return self.ctrl._lock_status, self.command


def smooth(n):
    u = np.linspace(0., 1., n+1)
    return u**3*(10.-15.*u+6.*u**2)


class Loop:
    def __init__(self, study, drive, algorithm):
        self.study, self.drive, self.algorithm = study, drive, algorithm
        self.home = study.angles[0]
        self.q = study.rest.copy()
        self.watch = live.Watchdog(study)
        self.geo = geometry_checker()
        self.data = mj.MjData(study.model)
        self.previous = None
        self.tip(self.home)

    def tip(self, q):
        self.data.qpos[:] = q
        mj.mj_fwdPosition(self.study.model, self.data)
        self.geo.check(self.data, 0.)
        tip = self.data.site("nozzle")
        xyz = tip.xpos*1000.
        check(not self.data.ncon and xyz[2]-5.5*math.hypot(*tip.xmat[6:8]) > 45.,
              "目标存在接触或嘴尖间隙不足")
        return xyz

    def tick(self, command, *, startup=False, release=False, unloaded=False):
        now = time.monotonic_ns()
        check(self.previous is None or 0 < now-self.previous <= live.MAX_NS, "控制周期超时")
        self.previous = now
        pos, tau, kp, kd = command
        pos = pos.copy()
        if self.study.rest[1] < 0 and self.study.rest[1]-math.radians(.06) <= pos[1] < 0:
            pos[1] = 0.
        for i in (1, 2):
            if (abs(self.study.rest[i]) <= math.radians(live.RS_STEP_DEG)
                    and -math.radians(live.RS_STEP_DEG) <= pos[i] < 0):
                pos[i] = 0.
        check(np.all((pos >= live.LOWER) & (pos <= live.UPPER)), "目标超限")
        ref = self.tip(pos)
        self.drive.send_control(pos, tau, kp, kd)
        left = (now+live.PERIOD_NS-time.monotonic_ns())/1e9
        if left > 0:
            time.sleep(left)
        frames = self.drive.feedback()
        self.watch.inspect(pos, ref, frames, supported=startup or unloaded, settled=unloaded, unloaded=unloaded)
        self.q = self.watch.d.qpos.copy()
        self.geo.check(self.watch.d, 0.)
        if release:
            check(np.max(abs(self.q-self.study.rest)) <= NEAR, "卸力时偏离支承区")
        check(time.monotonic_ns()-now <= live.MAX_NS, "反馈周期超时")

    def run(self, stop, gate=live.human_gate):
        if stop.requested:
            return
        self.drive.switch(self.study.rest, True)
        print("[ENABLE] J1–J6 运行态已回读。托稳末端，等待 LOCKED。", flush=True)
        # Establish compensation with stiff gains before the SDK compliant fade.
        low, high = np.minimum(self.study.rest, self.home), np.maximum(self.study.rest, self.home)
        displaced = np.zeros(6, dtype=int)
        for a in smooth(HZ):
            kp = KP.copy()
            if self.study.rest[1] < 0:
                kp[1] *= a
            tau = a*self.algorithm.ctrl._gravity_comp_torque(self.q)
            if np.any(abs(tau) > MAX_GRAVITY):
                print("升力阶段达到前馈限制，取消拖拽。", flush=True)
                stop.request()
                tau = np.clip(tau, -MAX_GRAVITY, MAX_GRAVITY)
            self.tick((self.home, tau, kp, KD), startup=True)
            offset = np.maximum(low-self.q, self.q-high)
            displaced = np.where(offset > math.radians(.15), displaced+1, 0)
            if np.any(displaced >= 3):
                i = int(np.argmax(displaced))
                print(f"J{i+1} 持续偏移 {math.degrees(offset[i]):.3f}°，"
                      f"停止增加补偿 ({a:.1%})，取消拖拽。", flush=True)
                stop.request()
            if stop.requested:
                break
        command = (self.home, tau, kp, KD)
        status = None
        quiet = 0
        announced = False
        while not stop.requested or quiet < live.STILL_TICKS:
            if stop.requested and status is None:
                break
            if stop.requested and not announced:
                print("已请求退出。请缓慢引导到起始支撑附近，各轴偏差须在 1° 内，静止后平滑回 Home。", flush=True)
                announced = True
            state, command = self.algorithm.step(self.q)
            self.tick(command)
            if self.algorithm.limited.any():
                stop.request()
            if state != status:
                print(f"[{state}] 关节角 °", np.degrees(self.q).round(2), flush=True)
                status = state
            near = (np.max(abs(self.q-self.study.rest)) <= NEAR
                    and np.max(abs(command[0]-self.home)) <= NEAR)
            slow = np.max(abs(self.algorithm.ctrl._qd_filtered)) < live.REST_SPEED
            quiet = quiet+1 if state == "LOCKED" and near and slow else 0

        # Only a local, supported return. No blind traversal from an arbitrary pose.
        start, tau0, k0, d0 = command
        check(np.max(abs(start-self.home)) <= NEAR, "回程目标距离过远")
        if status is not None:
            for b in smooth(HZ):
                self.tick((start+b*(self.home-start), tau0, k0+b*(kp-k0), d0+b*(KD-d0)), release=True)

        def maintain():
            self.tick((self.home, tau0, kp, KD), release=True)
            return False

        check(gate("REST", "请确认独立机械支撑已承受整臂重量。", maintain) is True,
              "支撑未确认，不卸力")
        for b in smooth(2*HZ)[::-1]:
            gain = kp.copy()
            if self.study.rest[1] < 0:
                gain[1] *= b
            self.tick((self.home, b*tau0, gain, KD), release=True)
        # Require fresh stillness after the transfer, not while load is moving.
        for _ in range(HZ//2):
            self.tick((self.home, np.zeros(6), gain, KD), release=True)
        for _ in range(live.STILL_TICKS):
            self.tick((self.home, np.zeros(6), gain, KD), release=True, unloaded=True)
        self.watch.still.require_full()
        self.drive.switch(self.study.rest, False)
        print("六轴待机已回读。", flush=True)


def session():
    live.check_terminal()
    factory = live.driver()
    deg = live.inspect_start(live.survey(live.ARM))
    study = build_hold(deg, live.DRY_ESTIMATE_G)
    algo = Computation(study.rest)
    print("J4 原厂重力项 ×0.999，前馈上限仍为 2 Nm。")
    print("本轮 Home °", deg.round(3), "原厂重力 Nm", algo.gravity(study.rest).round(4))
    live.ack("1", "原厂模型含旧夹爪，仅驱动 J1–J6。确认已重新上电、工具方向正确、软管松弛、"
             "独立支撑可承全重、防坠和急停就绪、托稳末端。Ctrl+C 请求退出，回到起点附近后 REST 确认卸力。")
    live.reread(deg)
    drive = live.Drives(factory)
    try:
        drive.switch(study.rest, False)
    finally:
        drive.close()
    live.reread(deg)
    live.check_terminal()
    drive = live.Drives(factory)
    try:
        loop = Loop(study, drive, algo)
        stop = live.StopRequest()
        with live.controlled_signals(stop):
            loop.run(stop)
    finally:
        if drive.energized:
            print("警告：未确认六轴待机，仍可能出力！按现场急停及防坠规程处理，禁止直接重跑。",
                  file=sys.stderr, flush=True)
        drive.close()
    time.sleep(.4)
    final = live.start_angles(live.survey(live.ARM))
    check(max(abs(final-deg)) < .3, "卸力后支撑姿态已变化")
    print("已卸力并复核支承位 °", final.round(3))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--live", action="store_true", help="六轴真机，默认只做离线自检")
    args = ap.parse_args()
    if not args.live:
        q = np.radians([-7.129,.164,.266,.690,-2.232,-11.353])
        algo = Computation(q)
        print("离线自检，无 CAN，姿态为历史样本。", algo.step(q)[0], algo.gravity(q))
        return
    with Path(live.__file__).open("rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        session()


if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:
        sys.exit(f"中止，{exc or type(exc).__name__}")
