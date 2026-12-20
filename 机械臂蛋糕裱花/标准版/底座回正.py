"""D17: only J1 to 0 from the observed, supported fold. Not a calibration.

Default checks are non-actuating. Never operate unattended. No vertical-axis
commands, zero writes, parameter changes, feeder requests or automatic retries.
"""
import argparse
import fcntl
import math
from pathlib import Path
import signal
import socket
import struct
import sys
import time

import mujoco as mj
import numpy as np

from arm_check import ARM, FRAME, POS, CheckError, read, receive, survey
from dry_run import driver, ack
from shell_path import geometry_checker
from 连裱复核 import assembly, station
from plan import check_contact

DT = .01
PEAK = 7.5
FIXTURE = np.array([47.4, -.183, .268, -.05, -.90, 0.])
WINDOW = np.array([.75, .10, .10, .20, .30, .12])


def require(ok, reason):
    if not ok:
        raise CheckError(reason)


def pose(rows):
    require(tuple(r.motor for r in rows) == ARM, "必须是 J1–J6")
    for r in rows:
        require(r.span < .06 and r.peak_iq < .08 and abs(r.speed) < .15 and
                r.mode == 0 and 45 < r.low <= r.high < 51, f"J{r.motor} 静止条件或电气状态异常")
    return np.array([r.degrees for r in rows])


def targets(start):
    # The other five joints stay mechanically supported, unpowered, at
    # their observed physical angles. Preserve the measured J2 value in FK.
    require(start.shape == (6,) and np.all(abs(start-FIXTURE) < WINDOW),
            "当前姿态与本次实测起姿不符，不执行。禁止借此写零位")
    n = math.ceil(1.875*start[0]/PEAK/DT)
    u = np.linspace(0., 1., n+1)
    path = start[0]*(1.-u**3*(10.-15.*u+6.*u*u))
    require(np.all((0. <= path) & (path <= 49.)) and path[-1] == 0.
            and np.all(np.diff(path) <= 0.) and np.max(abs(np.diff(path)))/DT <= PEAK
            and np.max(abs(np.diff(path, n=2)))/DT**2 < 3., "回正曲线异常")
    return path


def inspect_path(start):
    path = targets(start)
    model = station([.42, 0., 0.], assembly(), 10., paper=True)
    geom = geometry_checker()
    d = mj.MjData(model)
    d.qpos[:] = np.radians(start)
    gap = math.inf
    for k, angle in enumerate(np.interp(np.arange(2*len(path)-1)*.5, np.arange(len(path)), path)):
        d.qpos[0] = math.radians(angle)
        mj.mj_fwdPosition(model, d)
        check_contact(model, d, str(k))
        geom.check(d, k*DT/2)
        tip = d.site('nozzle')
        z = tip.xpos[2]*1000 - 5.5*math.hypot(*tip.xmat[6:8])
        require(z > 85., "模型齿尖高度不足")
        gap = min(gap, z)
    print(f"仅 J1 {path[0]:+.3f}° → 0°，参考峰值 {PEAK}°/s，{(len(path)-1)*DT:.2f} 秒。"
          f"核对 {geom.samples} 个姿态，齿尖最低约 {gap:.1f} mm。"
          "J2–J6 不使能，M7 不查询也不控制。模型未含软管和现场物体。", flush=True)
    return path


def decode_status(packet, expected_state):
    canid, n, b = FRAME.unpack(packet)
    require((canid & 0xff00ffff) == 0x820001fd and n == 8 and b[:3] != b'\x00\xc4\x56',
            f"非 J1 操作反馈 {canid:#010x}")
    state, faults = (canid >> 22) & 3, (canid >> 16) & 63
    require(state == expected_state and faults == 0, f"J1 模式 {state}，故障 {faults:#x}")
    p, v, t, temp = struct.unpack(">4H", b)
    q = (p/32767-1)*720
    vel = (v/32767-1)*50
    torque = (t/32767-1)*36
    require(10 <= temp < 600 and abs(vel) < .38 and abs(torque) < 3.,
            f"J1 状态异常 {temp/10:.1f}°C，{vel:.3f} rad/s，{torque:.3f} Nm")
    return q, temp/10, vel, torque


class Base:
    """MotorBridge for ID 1 only. On a separate socket require this command's
    local TX echo and exactly matched type-2 reply. Never use a cached pose.
    """
    def __init__(self, factory, sock):
        self.sock = sock
        self.controller = factory("can0")
        try:
            self.motor = self.controller.add_robstride_motor(1, 253, "rs-06")
        except BaseException:
            self.controller.close()
            raise

    def close(self):
        self.motor.close()
        self.controller.close()  # no group shutdown

    def command(self, op, angle=None):
        start = time.monotonic()
        if op == 4:
            self.motor.disable()
        elif op == 3:
            self.motor.enable()
        else:
            require(op == 1 and 0 <= angle <= 49., "错误的底座指令")
            self.motor.send_mit(math.radians(angle), 0., 50., 3., 0.)
        # Local echo and hardware reply may be delivered in either order.
        deadline = start + (.012 if op == 1 else .060)
        echo = False
        status = None
        while not echo or status is None:
            p = receive(self.sock, deadline - time.monotonic())
            require(p is not None, "J1 命令回显或反馈超时")
            c, dlc, _ = FRAME.unpack(p)
            expected = 0x817fff01 if op == 1 else 0x8000fd01 | op << 24
            if c == expected and dlc == 8 and not echo:
                echo = True
            else:
                require(status is None, "控制器冲突或多余反馈")
                status = decode_status(p, 0 if op == 4 else 2)
        require(time.monotonic() < deadline, "J1 应答延迟")
        return status


def execute(base, start, path):
    require(np.array_equal(path, targets(start)), "路径不匹配")
    q, temp, vel, _ = base.command(4)
    require(abs(q-start[0]) < .10 and abs(vel) < .05, "J1 待机位置异常")
    print(f"J1 待机已确认 {q:.3f}°，{temp:.1f}°C，启动限速回正。", flush=True)
    peak_error = 0.
    last = None
    try:
        q, _, vel, _ = base.command(3)
        require(abs(q-start[0]) < .10 and abs(vel) < .05, "使能时位置或速度异常")
        for k, angle in enumerate(np.r_[np.full(30, path[0]), path, np.zeros(80)]):
            tick = time.monotonic()
            require(last is None or 0 < tick-last < .025, "控制循环超时")
            last = tick
            q, temp, vel, tau = base.command(1, float(angle))
            error = abs(q-angle)
            peak_error = max(peak_error, error)
            require(error < 2.3 and -.8 < q < start[0]+.5, f"J1 跟踪异常，目标 {angle:.3f}°，实际 {q:.3f}°")
            if k % 2 == 0:
                i = 2 + (k//2)%5
                measured = math.degrees(read(base.sock, i, POS))
                require(abs(measured-start[i-1]) < .50, f"J{i} 支撑姿态改变")
            if k % 200 == 0:
                print(f"J1 目标 {angle:.2f}°，反馈 {q:.2f}°，{temp:.1f}°C，{tau:.2f} Nm", flush=True)
            left = tick+DT-time.monotonic()
            if left > 0:
                time.sleep(left)
        require(abs(q) < .8 and abs(vel) < .05, f"未收敛到 Home，J1 {q:.3f}°")
        print(f"到位反馈 {q:.3f}°，最大跟踪偏差 {peak_error:.3f}°", flush=True)
    finally:
        # J1 is vertical-axis yaw only. Disable it on every exit; never send
        # a group shutdown to a load-bearing joint or the feeder.
        q, temp, _, _ = base.command(4)
        print(f"J1 已回读待机，{q:.3f}°，{temp:.1f}°C，故障位 0", flush=True)


def interrupted(signum, frame):
    raise InterruptedError(f"收到信号 {signum}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--move", action="store_true", help="仅限当前支撑姿态，现场确认后只回正 J1")
    args = parser.parse_args()
    with Path(__file__).with_name("dry_run.py").open("rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        start = pose(survey(ARM))
        if abs(start[0]) < .8 and np.all(abs(start[1:]) < 1.5):
            print("当前已在折叠 Home 附近，无需运动。")
            return
        path = inspect_path(start)
        if not args.move:
            print("本次只检查，未发运动指令。")
            return
        factory = driver()
        ack("HOME", "确认底座已固定、折叠臂自行稳定支承、旋转扇区清空、空管有余量、人已离开且独立急停在手。")
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGTSTP):
            signal.signal(sig, interrupted)
        current = pose(survey(ARM, rounds=3))
        require(np.max(abs(start-current)) < .05, "位置已改变")
        with socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW) as sock:
            sock.bind(("can0",))
            base = Base(factory, sock)
            try:
                require(receive(sock, .2) is None, "发现其他控制流量")
                execute(base, start, path)
            finally:
                base.close()
        time.sleep(.5)
        final = pose(survey(ARM))
        require(abs(final[0]) < .8 and np.max(abs(final[1:]-start[1:])) < .5,
                "卸力后未保持折叠 Home 姿态，请核对软管和支撑")
        print("底座回正完成，卸力后六轴读数 (°)", final.round(3))


if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:
        print(f"停止，{exc or type(exc).__name__}。若待机未确认或现场异常，使用独立急停。", file=sys.stderr)
        sys.exit(2)
