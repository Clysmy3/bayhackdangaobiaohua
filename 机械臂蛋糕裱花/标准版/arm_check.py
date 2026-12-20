"""D17 B601-RS, can0. Only RobStride type 17 reads. No enable, stop, zero or setpoint.

Run with /usr/bin/python3 -E arm_check.py. --tip also loads the local MJCF (FK only).
A mode register is not a drive-state report. Standstill estimates use multiple samples.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import math
import socket
import statistics
import struct
import subprocess
import sys
import time
from rs_velocity import estimate_velocity

FRAME = struct.Struct("=IB3x8s")
# Register, format. No writable operation or generic frame sender.
POS, MODE, SPEED, BUS, IQ = 0x7019, 0x7005, 0x701B, 0x701C, 0x701A
FORMATS = {POS: "<f", MODE: "<b", SPEED: "<f", BUS: "<f", IQ: "<f"}
ARM = tuple(range(1, 7))
STATIONARY_SAMPLES = 25
ALL = ARM + (7,)
LABEL = {i: f"J{i}" if i < 7 else "M7" for i in ALL}


class CheckError(RuntimeError):
    pass


def interface():
    proc = subprocess.run(["/usr/bin/ip", "-j", "-d", "-s", "link", "show", "can0"],
                          timeout=2, text=True, capture_output=True)
    if proc.returncode:
        raise CheckError("未找到 can0，检查 PCAN-USB 和驱动。未更改网络配置")
    dev = json.loads(proc.stdout)[0]
    link = dev["linkinfo"]
    data = link["info_data"]
    errors = data.get("berr_counter", {})
    speed = data.get("bittiming", {}).get("bitrate")
    if (link["info_kind"] != "can" or dev["operstate"] != "UP"
            or not {"UP", "LOWER_UP"}.issubset(dev["flags"])
            or dev["mtu"] != 16 or speed != 1000000
            or data["state"] != "ERROR-ACTIVE" or errors.get("tx") != 0
            or errors.get("rx") != 0 or "LOOPBACK" in data.get("ctrlmode", [])):
        raise CheckError(f"can0 未就绪，{dev['operstate']} / {data['state']} / {speed} bps / {errors}")
    return dev


def counters(dev):
    return tuple(dev["stats64"][key][what] for key in ("rx", "tx")
                 for what in ("errors", "dropped")) + (dev["linkinfo"]["info_xstats"]["bus_off"],)


def read_request(motor, reg):
    if type(motor) is not int or motor not in ALL or reg not in FORMATS:
        raise ValueError("仅允许查询 ID 1–7 的诊断寄存器")
    return FRAME.pack(0x80000000 | (17 << 24) | (0xFD << 8) | motor,
                      8, struct.pack("<H6x", reg))


def value_from_reply(packet, motor, reg):
    if len(packet) != FRAME.size:
        raise CheckError("CAN 帧长度异常")
    canid, n, data = FRAME.unpack(packet)
    if (canid & 0xFF00FFFF != 0x910000FD | (motor << 8)
            or n != 8 or struct.unpack_from("<H", data)[0] != reg):
        raise CheckError(f"检测到其他流量或错误应答 {canid:#010x}，停止查询")
    status = (canid >> 16) & 0xFF
    if status != 0:
        raise CheckError(f"{LABEL[motor]} 参数 {reg:#06x} 返回错误 {status}")
    value = struct.unpack_from(FORMATS[reg], data, 4)[0]
    if not math.isfinite(value):
        raise CheckError(f"{LABEL[motor]} 读数无效")
    return value


def standby_report(packet):
    """Only type 24, standby, no faults, a configured device and master FD.

    A type 2 reply may indicate another controller. Never mask it, control
    traffic, a report-enable command, or faulted/running reports as idle.
    """
    if len(packet) != FRAME.size:
        return None
    cid, n, data = FRAME.unpack(packet)
    i = (cid >> 8) & 255
    if n != 8 or i not in ALL or cid != (0x980000FD | i << 8):
        return None
    p, v, torque, temp = struct.unpack(">4H", data)
    if not 10 <= temp < 600:
        raise CheckError(f"{LABEL[i]} 主动上报温度异常 {temp / 10:.1f}°C")
    return i, (p / 32767 - 1)*720., temp / 10


def receive(sock, timeout, reports=None):
    """Wait for non-telemetry traffic with a single absolute deadline."""
    deadline = time.monotonic() + timeout
    while (remaining := deadline - time.monotonic()) > 0:
        sock.settimeout(remaining)
        try:
            packet = sock.recv(FRAME.size)
        except socket.timeout:
            break
        report = standby_report(packet)
        if report is None:
            return packet
        if reports is not None:
            i, pos, temp = report
            reports.setdefault(i, []).append((pos, temp))
    return None


def read(sock, motor, reg, reports=None):
    sock.settimeout(.100)
    try:
        if sock.send(read_request(motor, reg)) != FRAME.size:
            raise CheckError("CAN 查询未完整发出")
        packet = receive(sock, .1, reports)
        if packet is None:
            raise socket.timeout()
        return value_from_reply(packet, motor, reg)
    except socket.timeout as exc:
        raise CheckError(f"{LABEL[motor]} 参数 {reg:#06x} 超时") from exc


@dataclass(frozen=True)
class Result:
    motor: int
    degrees: float
    span: float
    mode: int
    speed: float
    low: float
    high: float
    peak_iq: float
    peak_speed: float = 0.
    median_abs_speed: float = 0.
    position_speed_peak: float | None = None


def survey(ids=ALL, rounds=5, *, verbose=True):
    detailed = ids == ARM and rounds == STATIONARY_SAMPLES
    if ids not in (ARM, ALL) or not (3 <= rounds <= 10 or detailed):
        raise ValueError("检查范围异常")
    before = interface()
    if verbose:
        print("can0  UP / LOWER_UP   1 Mbit/s   ERROR-ACTIVE   TX/RX 错误计数 0/0", flush=True)
    samples = {i: [] for i in ids}
    positions = {i: [] for i in ids}
    reports = {}
    with socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW) as sock:
        sock.bind(("can0",))
        if receive(sock, .45, reports) is not None:
            raise CheckError("can0 上已有流量或非待机上报，本次未发查询。检查是否有控制程序或故障")
        for k in range(rounds):
            if k:
                time.sleep(.020 if detailed else .1)
            for i in ids:
                pos = read(sock, i, POS, reports)
                positions[i].append((time.monotonic_ns(), pos))
                samples[i].append((pos, *(read(sock, i, reg, reports) for reg in FORMATS if reg != POS)))
    after = interface()
    if before["ifindex"] != after["ifindex"] or counters(before) != counters(after):
        raise CheckError("查询期间接口重置、错误或丢帧计数变化")
    rows = []
    for i, values in samples.items():
        pos, mode, speed, volts, iq = zip(*values)
        if len(set(mode)) != 1:
            raise CheckError(f"{LABEL[i]} 查询过程中控制模式变化")
        peak = None
        if detailed:
            trace = positions[i]
            velocity = peak = 0.
            for (t0, q0), (t1, q1) in zip(trace, trace[1:]):
                try:
                    velocity = estimate_velocity(velocity, q0, q1, (t1-t0)*1e-9)
                except ValueError as exc:
                    raise CheckError(f"J{i} {exc}") from exc
                peak = max(peak, abs(velocity))
        rows.append(Result(i, math.degrees(statistics.median(pos)), math.degrees(max(pos)-min(pos)),
                           mode[0], statistics.median(speed), min(volts), max(volts),
                           max(map(abs, iq)), max(map(abs, speed)), statistics.median(map(abs, speed)), peak))
    if verbose:
        print(f"在线 {len(rows)}/{len(ids)}，{rounds} 轮共 {len(rows)*rounds*len(FORMATS)} 个有效应答。"
              " 仅读参数，未发使能、运动、写零位或停机命令。")
        print("ID    位置(°)  极差(°)  mechVel中位(参考)  VBUS(V)     |Iq|峰值(A)  模式")
        for s in rows:
            mode = "MIT" if s.mode == 0 else str(s.mode)
            print(f"{LABEL[s.motor]:2}  {s.degrees:8.3f}  {s.span:7.3f}   {s.speed:10.4f}    "
                  f"{s.low:5.2f}–{s.high:5.2f}     {s.peak_iq:6.3f}     {mode}")
    for i, data in sorted(reports.items()):
        pos, temps = zip(*data)
        med = statistics.median(pos)
        if verbose:
            print(f"{LABEL[i]} 主动上报 {len(data)} 帧，位置中位 {med:+.3f}°，"
                  f"待机，故障位 0，末次 {temps[-1]:.1f}°C")
        if max(pos)-min(pos) > .15 or (i in ids and abs(med-rows[i-1].degrees) > .15):
            raise CheckError(f"{LABEL[i]} 上报位置变化或与查询结果不符")
    if verbose:
        print("MIT 只表示控制模式。未主动上报的电机仍无法核实温度、故障位与使能状态。")
    return rows


def compare_tips(degrees, j6_ref=None):
    """Compare the stock flange mount and a candidate tool clocking, without writing either."""
    import mujoco as mj
    import numpy as np
    from 连裱复核 import assembly, station, SHOULDER_MM

    deg = np.asarray(degrees, dtype=float)
    if deg.shape != (6,) or not np.isfinite(deg).all():
        raise ValueError("需要六个有限关节角")
    if j6_ref is not None and not -180. <= j6_ref <= 180.:
        raise ValueError("J6 候选基准角须在 ±180° 内")
    model = station(np.array([.420, 0., 0.]), assembly(), 43.-SHOULDER_MM, paper=True)
    data = mj.MjData(model)
    result = []
    issues = []
    for i, (raw, (lo, hi)) in enumerate(zip(deg, np.degrees(model.jnt_range)), 1):
        if not lo <= raw <= hi:
            issues.append(f"J{i} {raw:.3f}° 超出模型 [{lo:.2f}°, {hi:.2f}°]")
    for ref in ([0.] if j6_ref is None else [0., j6_ref]):
        # Mount angle affects only the nozzle FK. Keep physical limits in unmodified
        # encoder coordinates. A changed flange angle must never be silently saved.
        data.qpos[:] = np.radians(deg)
        data.qpos[5] -= math.radians(ref)
        mj.mj_fwdPosition(model, data)
        tip = data.site("nozzle")
        xyz_mm = tip.xpos.copy()*1000.
        rim_mm = xyz_mm[2] - 5.*math.hypot(*tip.xmat[6:8])
        result.append((deg[5]-ref, xyz_mm, rim_mm))
        if data.ncon and "模型存在接触" not in issues:
            issues.append("模型存在接触")
    return result, issues


def show_pose(rows, j6_ref=None, *, verbose=True):
    import numpy as np
    if tuple(r.motor for r in rows[:6]) != ARM:
        raise CheckError("六轴读数顺序不符")
    results, issues = compare_tips([row.degrees for row in rows[:6]], j6_ref)
    if not verbose:
        return issues
    print("V3.1，台肩到齿尖 43 mm，外径按 10 mm，桌面 Z=0。以下为模型估算。")
    for k, (angle, xyz, rim) in enumerate(results):
        title = "原安装方向" if not k else f"仅计算时减去 J6 基准 {j6_ref:+.3f}°"
        print(f"{title}，工具角 {angle:+.3f}°，出口中心 XYZ (mm) {xyz.round(1)}，"
              f"中心高 {xyz[2]/10:.2f} cm，最低齿尖高 {rim/10:.2f} cm")
    if j6_ref is not None:
        lateral = np.linalg.norm(results[0][1][:2] - results[1][1][:2])
        print(f"两种假设的落点相差 {lateral:.1f} mm。仅供核对，未写入电机或应用到运动。")
    return issues


def main():
    ap = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    ap.add_argument("--tip", action="store_true", help="同时按 43 mm 花嘴估算出口，检查模型关节范围")
    ap.add_argument("--j6-ref-deg", type=float,
                    help="以指定的原始 J6 角作为工具摆正的假设，仅作高度比较，无写入")
    args = ap.parse_args()
    if args.j6_ref_deg is not None and not -180. <= args.j6_ref_deg <= 180.:
        ap.error("J6 基准角须在 ±180° 内")
    try:
        rows = survey()
        issues = [f"{LABEL[r.motor]} 位置变化超过 0.10°、有电流或模式异常"
                  for r in rows[:6] if r.span > .10 or r.peak_iq > .1 or r.mode != 0]
        if args.tip or args.j6_ref_deg is not None:
            issues.extend(show_pose(rows, args.j6_ref_deg))
        if issues:
            print("暂停进场，请核对 ", "，".join(issues), "。不要直接回零或跳到首帧。", sep="")
            return 2
        print("只读检查完成，未验证带载运动及急停。")
        return 0
    except (CheckError, OSError, subprocess.SubprocessError, KeyError, IndexError, ValueError, ImportError) as exc:
        print(f"检查中止，{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
