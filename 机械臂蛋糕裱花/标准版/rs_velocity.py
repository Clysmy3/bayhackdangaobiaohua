"""Per-axis adaptation of Seeed's example/10_gravity_compensation_lock.py
_estimate_joint_velocity (reBotArm_control_py d4f3591, RS velocity_lock).
Use actual position sample timestamps. Reject timing gaps in a safety check
instead of reporting zero velocity when the filter needs reinitialization.
"""
import math


def estimate_velocity(filtered, previous_rad, position_rad, dt):
    if not (0.0 < dt <= 0.1 and math.isfinite(position_rad) and math.isfinite(previous_rad)):
        raise ValueError(f"位置采样间隔或角度无效，dt={dt:.5f} s")
    qd_raw = (position_rad - previous_rad) / dt
    alpha = 1.0 - math.exp(-dt / 0.03)
    return filtered + alpha * (qd_raw - filtered)
