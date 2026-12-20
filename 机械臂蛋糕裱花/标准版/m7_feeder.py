"""B601-RS M7 only. Unloaded direction test, no automatic reverse or homing."""
import argparse
import math
from pathlib import Path
import signal
import socket
import sys
import time
from contextlib import closing

import arm_check as can

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "B601-RS/lerobot-b601/tools"))
from robstride_feedback_watch import RobStrideFeedbackWatch

ID, HOST = 7, 0xFD
LIMITS = (4 * math.pi, 33., 14.)  # RS-00
DEG = math.pi / 180


def inspect():
    can.interface()
    with socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW) as bus:
        bus.bind(("can0",))
        mode = can.read(bus, ID, can.MODE)
        voltage = can.read(bus, ID, can.BUS)
        pos = []
        for _ in range(6):
            pos.append(can.read(bus, ID, can.POS))
            time.sleep(.025)
    print(f"M7 在线  {voltage:.1f} V  {pos[-1]/DEG:+.2f}°  模式寄存器 {mode}")
    return mode, pos


def offset(t, rpm, seconds):
    """Integrate a trapezoid with 0.5 s acceleration and deceleration."""
    t = min(max(0., t), seconds)
    ramp = .5
    if t < ramp:
        area = t*t/(2*ramp)
    elif t > seconds-ramp:
        area = seconds-ramp-(seconds-t)**2/(2*ramp)
    else:
        area = t-ramp/2
    return 6 * DEG * rpm * area


def reply(watch, send, state):
    stamp = time.monotonic_ns()
    send()
    while time.monotonic_ns()-stamp < 80_000_000:
        watch.drain()
        frame = watch.reply_snapshot().get("M7")
        if frame and frame.received_monotonic_ns >= stamp:
            if frame.mode_state != state or frame.fault_bits or (state and watch.first_fault):
                raise RuntimeError(f"M7 状态 {frame.mode_state}，故障位 {frame.fault_bits:#x}")
            return frame
        time.sleep(.001)
    raise RuntimeError("M7 状态反馈超时")


def stop(motor, watch):
    for _ in range(3):
        try:
            reply(watch, motor.disable, 0)
        except Exception as exc:
            print(f"失能应答异常 {exc}", file=sys.stderr)
        else:
            print("M7 已确认待机")
            return
    raise RuntimeError("未确认失能，请立即使用硬件急停或切断驱动电源")


def jog(motor, watch, start, rpm, seconds):
    try:
        rest = reply(watch, motor.disable, 0)
        if abs(rest.pos-start) > DEG or not 0 < rest.temperature_c < 60:
            raise RuntimeError("待机位置或温度异常")
        start = rest.pos
        reply(watch, motor.enable, 2)
        begin = previous = time.monotonic()
        while True:
            now = time.monotonic()
            t = now-begin
            if now-previous > .10 or t > seconds+.5:
                raise RuntimeError("控制循环超时")
            previous = now
            target = start + offset(t, rpm, seconds)
            # Move a finite position target. Never latch a nonzero velocity.
            frame = reply(watch, lambda: motor.send_mit(target, 0., 6., .4, 0.), 2)
            if (abs(frame.pos-target) > 3*DEG or abs(frame.torq) > .6
                    or not 0 < frame.temperature_c < 60):
                raise RuntimeError("跟踪误差、力矩或温度异常，检查是否卡滞")
            if t >= seconds+.15:
                print(f"M7 实测增量 {(frame.pos-start)/DEG:+.2f}°")
                if abs(frame.pos-target) > DEG:
                    raise RuntimeError("未达到目标转量")
                break
            time.sleep(.01)
    finally:
        stop(motor, watch)


def interrupt(*_):
    raise KeyboardInterrupt


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--run", action="store_true", help="只点动 M7，默认只读")
    p.add_argument("--rpm", type=float, default=1., help="带符号的峰值转速，0.5–3 rpm")
    p.add_argument("--seconds", type=float, default=3., help="含起停斜坡，2–15 秒")
    args = p.parse_args()
    if not .5 <= abs(args.rpm) <= 3 or not 2 <= args.seconds <= 15:
        p.error("转速绝对值 0.5–3 rpm，时间 2–15 秒")
    delta = offset(args.seconds, args.rpm, args.seconds)
    if abs(delta) > 90*DEG:
        p.error("空载测试单次最多 90°，请缩短时间")
    if not args.run:
        inspect()
        return
    print(f"仅 M7，空载，峰值 {args.rpm:+g} rpm，{args.seconds:g} 秒，目标增量 {delta/DEG:+.1f}°")
    if input("确认防护、急停及 M7 独占后输入 M7 开始 > ").strip() != "M7":
        return
    from motorbridge import Controller
    mode, pos = inspect()
    if mode != 0 or max(pos)-min(pos) > .25*DEG:
        raise RuntimeError("要求 M7 处于 MIT 模式且静止，不自动切换模式")
    if max(abs(pos[-1]), abs(pos[-1]+delta)) >= LIMITS[0]-.1:
        raise RuntimeError("接近 MIT 位置量程，停止，不自动回零")
    signal.signal(signal.SIGTERM, interrupt)
    signal.signal(signal.SIGHUP, interrupt)
    with closing(RobStrideFeedbackWatch("can0", {"M7": (ID, HOST)}, {"M7": LIMITS})) as watch:
        with Controller("can0") as ctrl:
            motor = ctrl.add_robstride_motor(ID, HOST, "rs-00")
            jog(motor, watch, pos[-1], args.rpm, args.seconds)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("已中断")
    except Exception as exc:
        sys.exit(f"停止，{exc}")
