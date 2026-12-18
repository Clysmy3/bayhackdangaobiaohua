#!/usr/bin/env python3
"""Read-only B601-RS temperature monitor for a separate terminal.

This process only requests feedback; it never changes motor mode, torque, zero,
or target position. Values above 180°C are treated as invalid protocol/decode
results. That filter does not prove a motor is cool or replace hardware
protection. This script uses 125°C as its configured overheat threshold.
"""

import argparse
import math
import time

from motorbridge import Controller


MOTORS = {
    1: ("shoulder_pan", "rs-06"),
    2: ("shoulder_lift", "rs-06"),
    3: ("elbow_flex", "rs-06"),
    4: ("wrist_flex", "rs-00"),
    5: ("wrist_yaw", "rs-00"),
    6: ("wrist_roll", "rs-00"),
    7: ("gripper", "rs-00"),
}

ALARM_C = 115.0
OVERHEAT_C = 125.0
PLAUSIBLE_MAX_C = 180.0


def format_temperature(value: float) -> str:
    """Label unavailable/implausible feedback separately from configured alarms."""
    if not math.isfinite(value) or value < -20.0 or value > PLAUSIBLE_MAX_C:
        return f"INVALID(raw={value:.1f}°C)"
    if value >= OVERHEAT_C:
        return f"{value:.1f}°C OVERHEAT"
    if value >= ALARM_C:
        return f"{value:.1f}°C HIGH"
    return f"{value:.1f}°C"


def main() -> None:
    """Request CAN feedback until Ctrl+C, then close this monitor's controller."""
    parser = argparse.ArgumentParser(description="Read B601-RS motor temperatures")
    parser.add_argument("--channel", default="can0")
    parser.add_argument("--hz", type=float, default=1.0)
    args = parser.parse_args()
    if args.hz <= 0.0:
        parser.error("--hz must be greater than 0")

    controller = Controller(channel=args.channel)
    motors = {
        motor_id: controller.add_robstride_motor(motor_id, 0xFD, model)
        for motor_id, (_, model) in MOTORS.items()
    }

    print(
        f"只读监视 {args.channel}，频率 {args.hz:g} Hz；"
        f"告警 {ALARM_C:g}°C，超温 {OVERHEAT_C:g}°C，>180°C 显示为无效反馈。"
    )
    print("按 Ctrl+C 结束。")
    interval = 1.0 / args.hz

    try:
        while True:
            started = time.monotonic()
            for motor in motors.values():
                motor.request_feedback()
            controller.poll_feedback_once()

            fields = []
            for motor_id, motor in motors.items():
                state = motor.get_state()
                name = MOTORS[motor_id][0]
                value = "NO_DATA" if state is None else format_temperature(float(state.t_mos))
                fields.append(f"ID{motor_id} {name}={value}")
            print(time.strftime("%H:%M:%S"), " | ".join(fields), flush=True)

            remaining = interval - (time.monotonic() - started)
            if remaining > 0.0:
                time.sleep(remaining)
    except KeyboardInterrupt:
        print("\n温度监视已停止。")
    finally:
        controller.close()


if __name__ == "__main__":
    main()
