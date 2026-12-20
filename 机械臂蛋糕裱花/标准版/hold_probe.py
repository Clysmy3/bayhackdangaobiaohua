"""Supported bench tests. No motion paths or gripper motor registration."""
from dataclasses import replace
from pathlib import Path
import sys
import time

import numpy as np

from arm_check import IQ, POS
from shell_path import JOINTS, KP, KD, MAX_GRAVITY, check

SDK = Path("/media/lmz/ubuntu-extend/arm_robotics_workspace/rebot-b601-workspace/drivers/rebot-control-python")
LABELS = {
    "enable": "短时纯使能并读取位置和电流，不发送 MIT 目标",
    "zero": "MIT 原位保持，前馈力矩全程为零，位置环仍会出力",
    "sdk": "MIT 原位保持，使用例程 10 的原夹爪重力模型（与实物不同）",
}


def sdk_gravity(q):
    """Call the original gravity helper without opening its seven-motor driver."""
    sys.path.insert(0, str(SDK))
    try:
        import reBotArm_control_py as pkg
        from reBotArm_control_py.actuator import load_gravity_compensation_config
        from reBotArm_control_py.controllers import GravityCompensation
    finally:
        sys.path.pop(0)
    check(Path(pkg.__file__).resolve().parent == SDK/'reBotArm_control_py', "原厂 SDK 来源异常")
    profile = load_gravity_compensation_config("velocity_lock")
    # Provide explicit gains so model initialization needs no live robot.
    model = GravityCompensation(None, tau_scale=profile["tau_scale"], hold_kp=KP, hold_kd=KD)
    model._resolve_params(6)
    check(tuple(model._gc_model.names)[1:] == JOINTS+("gripper_joint1", "gripper_joint2"),
          "原厂关节模型不匹配")
    return model._gravity_comp_torque(q)


def select_hold(study, kind):
    check(kind in ("zero", "sdk") and study.angles.shape == (1, 6)
          and study.cuts == (0, 0, 0), "对照试验仅限单帧原位保持")
    tau = sdk_gravity(study.rest) if kind == "sdk" else np.zeros(6)
    check(tau.shape == (6,) and np.all(np.abs(tau) <= MAX_GRAVITY),
          f"对照力矩超出上限，未使能 {tau}")
    print(f"[{kind}] 固定支承位前馈 (Nm)", tau.round(5), flush=True)
    tau.flags.writeable = False
    return replace(study, gravity=tau[None, :])


def enable_only(drive, rest, stop):
    """Short pulse on an independently supported arm. No MIT write, even on exit."""
    check(len(drive.motors) == 6, "只允许六轴")
    if stop.requested:
        return
    peak = np.zeros(6)
    shift = np.zeros(6)
    rounds = 0
    try:
        drive.switch(rest, True)
        end = time.monotonic() + .20
        while not stop.requested and rounds < 8 and time.monotonic() < end:
            for i, motor in enumerate(drive.motors):
                if stop.requested:
                    break
                pos = motor.robstride_get_param_f32_host_id(POS, 253, 20)
                iq = motor.robstride_get_param_f32_host_id(IQ, 253, 20)
                check(np.isfinite(pos) and np.isfinite(iq), "无效反馈")
                peak[i] = max(peak[i], abs(iq))
                shift[i] = max(shift[i], abs(np.degrees(pos-rest[i])))
                check(shift[i] < .15 and peak[i] < .10,
                      f"J{i+1} 纯使能出现偏移或电流，提前结束")
                check(time.monotonic() < end+.04, "纯使能读取超时")
            drive.replies()
            if not stop.requested:
                rounds += 1
                time.sleep(.01)
    finally:
        # Only this test requires independent full mechanical support even
        # on loss of torque. Verify standby and attempt every axis on error.
        try:
            drive.switch(rest, False)
        except BaseException:
            for m in drive.motors:
                try:
                    m.disable()
                except Exception as exc:
                    print("无法确认下使能", exc, file=sys.stderr)
            raise
        finally:
            print(f"[ENABLE ONLY] 完整采样 {rounds} 轮，|Iq|峰值 A", peak.round(4),
                  "最大偏移 °", shift.round(4), flush=True)
    print("纯使能结束，六轴待机已回读。未发送 MIT 目标。")
    check(rounds > 0 and not stop.requested, "采样未完成")
    return True
