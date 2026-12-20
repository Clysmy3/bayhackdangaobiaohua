"""Six-axis subset of Seeed-Projects/reBotArm_control_py at d4f3591.

Adapted from reBotArm_control_py/actuator/rebotarm.py and the explicit
enabled_joints branch of controllers/gravity_compensation.py. Local RS
profile only, no implicit shutdown, no writes to change mode, no calibration.
Before each MIT send, stamp that joint for the independent status listener.
Do not swallow MotorBridge CallError or fall back to a cached zero.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import numpy as np
import yaml

PROFILE = Path(__file__).with_name("b601_rs.yaml")
NAMES = tuple(f"joint{i}" for i in range(1, 7))
MODELS = ("rs-06",)*3 + ("rs-00",)*3


@dataclass(frozen=True)
class JointCfg:
    name: str
    motor_id: int
    feedback_id: int
    model: str
    vendor: str
    kp: float
    kd: float


def load_cfg(path=PROFILE):
    data = yaml.safe_load(path.read_text())
    joints = tuple(JointCfg(j["name"], j["motor_id"], j["feedback_id"], j["model"],
                            j["vendor"], j["MIT"]["kp"], j["MIT"]["kd"]) for j in data["joints"])
    expected = [(name, i, 253, model, "robstride")
                for i, (name, model) in enumerate(zip(NAMES, MODELS), 1)]
    if (data["channel"] != "can0" or data["arm_control_mode"] != "mit"
            or data["groups"] != {"arm": {"joints": list(NAMES)}}
            or [(j.name, j.motor_id, j.feedback_id, j.model, j.vendor) for j in joints] != expected):
        raise ValueError("B601-RS 只允许 can0 上的 J1–J6，禁止夹爪或供料器")
    return joints


class JointGroup:
    def __init__(self, joints, motor_map):
        self._jcfgs = joints
        self._mm = motor_map
        self._mit_kp = np.array([j.kp for j in joints], dtype=np.float64)
        self._mit_kd = np.array([j.kd for j in joints], dtype=np.float64)

    @property
    def num_joints(self):
        return len(self._jcfgs)

    def send_mit(
        self,
        pos: np.ndarray,
        vel: Optional[np.ndarray] = None,
        kp: Optional[np.ndarray] = None,
        kd: Optional[np.ndarray] = None,
        tau: Optional[np.ndarray] = None,
        *, before_send,
    ) -> None:
        n = self.num_joints
        pos = np.asarray(pos, dtype=np.float64).reshape(-1)
        if vel is None:
            vel = np.zeros(n)
        if tau is None:
            tau = np.zeros(n)
        if kp is None:
            kp = self._mit_kp
        if kd is None:
            kd = self._mit_kd

        for i, jc in enumerate(self._jcfgs):
            before_send(i)
            self._mm[jc.name].send_mit(
                float(pos[i]),
                float(vel[i]),
                float(kp[i]),
                float(kd[i]),
                float(tau[i]),
            )


class RebotArm:
    """Only register the arm on MotorBridge. The caller verifies each switch."""
    def __init__(self, factory, kp, kd):
        self._channel = "can0"
        self._all_joints = load_cfg()
        self._motor_map = {}
        self._ctrl_map = {}
        self._connected = False
        self._factory = factory
        self.arm = JointGroup(self._all_joints, self._motor_map)
        if not (np.array_equal(self.arm._mit_kp, kp) and np.array_equal(self.arm._mit_kd, kd)):
            raise ValueError("MIT 增益与已核对的轨迹配置不符")

    def connect(self) -> None:
        """连接总线、注册电机。模式切换需在 connect 后调用。"""
        if self._connected:
            return
        self._setup_motors()
        self._connected = True

    def _make_controller(self, vendor):
        return self._factory(self._channel)

    def _setup_motors(self) -> None:
        for jc in self._all_joints:
            vendor = jc.vendor
            if vendor not in self._ctrl_map:
                self._ctrl_map[vendor] = self._make_controller(vendor)
            ctrl = self._ctrl_map[vendor]
            mot = ctrl.add_robstride_motor(jc.motor_id, jc.feedback_id, jc.model)
            self._motor_map[jc.name] = mot

    def switch_joint(self, name, enable):
        if not self._connected or name not in NAMES:
            raise RuntimeError("未连接或关节不属于六轴")
        if enable:
            self._motor_map[name].enable()
        else:
            self._motor_map[name].disable()

    def close(self):
        for motor in self._motor_map.values():
            motor.close()
        for ctrl in self._ctrl_map.values():
            ctrl.close()
        self._motor_map.clear()
        self._ctrl_map.clear()
        self._connected = False
