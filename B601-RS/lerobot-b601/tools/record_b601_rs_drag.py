#!/usr/bin/env python3
"""Record a B601-RS arm while it is hand-guided in gravity-compensated drag mode.

This is a standalone RS-only workflow using the common B601 follower. The
normal follower/DM entrypoints remain separate, but local shared-follower
edits apply to all callers; see the workspace documentation for their scope.

The arm stays enabled in RobStride MIT mode.  Arm commands use ``kp=0``, a
small velocity damping ``kd`` and the existing URDF gravity feedforward from
the B601 follower.  The gripper is left enabled with ``kp=0`` as well, so its
position, velocity and torque are recorded while it can be moved by hand.

Run from this plugin directory after installing the B601 plugin and LeRobot::

    python3 tools/record_b601_rs_drag.py --can can0 \
        --task "pick up the red block and place it on the yellow plate"

The output is JSONL with one metadata row followed by measured samples.  This
module intentionally keeps the data schema independent from the LeRobot
teleoperation command, so a single physical B601-RS arm can be the source of
the recorded state. Ctrl+C requests the explicit safe-zero/disconnect path.
See the workspace ``docs/teleoperation/单臂拖动采集.md`` for setup, schema
and shutdown limitations.

The controller and recorder use separate Python threads. MotorBridge retains
its Rust receiver; the controller never manually polls that receive socket.
A passive SocketCAN observer provides timestamped motor frames used by both
gravity and recording. The recorder handles optional video and JSONL. Normal
shutdown requires fresh post-return joint/gripper positions within tolerance.
Python scheduling still is not a hard real-time guarantee. The follower's
startup setup temporarily disables motors while switching mode, before
collection begins.
"""

from __future__ import annotations

import argparse
import json
import math
import signal
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from threading import Event, RLock, Thread, current_thread
from typing import Any, Callable, Mapping, Sequence


PLUGIN_ROOT = Path(__file__).resolve().parents[1]
RS_URDF = PLUGIN_ROOT / "lerobot_robot_seeed_b601" / "assets" / "ReBot_Arm_RS.urdf"
if str(PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(PLUGIN_ROOT))

from tools.robstride_feedback_watch import (
    B601_RS_LIMITS, CLOCK_OFFSET_TOLERANCE_NS, FeedbackTimeout,
    RobStrideFeedbackWatch, StatusFrame, require_fresh,
)


ARM_JOINTS: tuple[str, ...] = (
    "shoulder_pan",
    "shoulder_lift",
    "elbow_flex",
    "wrist_flex",
    "wrist_yaw",
    "wrist_roll",
)
GRIPPER = "gripper"
SCHEMA = "b601_rs_drag_jsonl"
SCHEMA_VERSION = 2


def clamp01(value: float) -> float:
    """Clamp a numeric value to the normalized gripper range [0, 1]."""
    return max(0.0, min(1.0, float(value)))


def normalize_gripper(position_deg: float, reverse: bool = False) -> float:
    """Map the configured B601-RS gripper motor range (0..270 degrees) to 0..1."""
    value = clamp01(float(position_deg) / 270.0)
    return 1.0 - value if reverse else value


def _number(observation: Mapping[str, Any], key: str, default: float = 0.0) -> float:
    """Read a finite numeric observation value, falling back when unavailable."""
    value = observation.get(key, default)
    try:
        value = float(value)
    except (TypeError, ValueError):
        return float(default)
    return value if math.isfinite(value) else float(default)


def build_sample(
    observation: Mapping[str, Any],
    *,
    elapsed_s: float,
    time_unix_ns: int,
    time_monotonic_ns: int,
    gripper_reverse: bool = False,
    feedback_age_ms: float | None = None,
    feedback_frames: Mapping[str, StatusFrame] | None = None,
) -> dict[str, Any]:
    """Convert a follower observation into the standalone recording schema.

    The helper is hardware independent and is also the boundary used by the
    GUI.  B601 observations are in degrees and degrees/s; training state is
    written in radians to match the A3 recorder and common robot datasets.
    Schema v2 ``feedback_age_ms`` measures kernel receive age, with per-motor
    timestamps stored separately. Missing or non-finite fields become zero
    via ``_number``; the live session rejects missing frames before using this
    formatting helper. Those fallback values alone do not
    establish that feedback was fresh. ``action_grasp`` copies the measured
    gripper value, rather than a separately commanded action target.
    """
    arm_positions_deg = [_number(observation, f"{name}.pos") for name in ARM_JOINTS]
    arm_velocities_deg = [_number(observation, f"{name}.vel") for name in ARM_JOINTS]
    arm_torques = [_number(observation, f"{name}.torque") for name in ARM_JOINTS]
    arm_positions = [math.radians(value) for value in arm_positions_deg]
    arm_velocities = [math.radians(value) for value in arm_velocities_deg]
    gripper_position_deg = _number(observation, "gripper.pos")
    gripper_velocity_deg = _number(observation, "gripper.vel")
    gripper_grasp = normalize_gripper(gripper_position_deg, gripper_reverse)
    mono_seconds = float(time_monotonic_ns) * 1e-9

    sample = {
        "kind": "sample",
        "time_unix_ns": int(time_unix_ns),
        "time_monotonic_ns": int(time_monotonic_ns),
        "time_iso": datetime.fromtimestamp(
            time_unix_ns * 1e-9, tz=timezone.utc
        ).astimezone().isoformat(timespec="milliseconds"),
        "elapsed_s": float(elapsed_s),
        "leader": None,
        "follower": {
            "position_rad": arm_positions,
            "velocity_rad_s": arm_velocities,
            "effort_nm": arm_torques,
            "timestamp": mono_seconds,
            "feedback_age_ms": None if feedback_age_ms is None else float(feedback_age_ms),
        },
        "gripper": {
            "type": "b601_rs_gripper_motor",
            "state_angle_deg": gripper_position_deg,
            "state_velocity_deg_s": gripper_velocity_deg,
            "state_torque_nm": _number(observation, "gripper.torque"),
            "state_grasp": gripper_grasp,
            "action_grasp": gripper_grasp,
        },
        "training": {
            "state": {
                "arm_joint_position_rad": arm_positions,
                "gripper_grasp": gripper_grasp,
            },
            "action_target": None,
            "action_delta_state": None,
        },
    }
    if feedback_frames is not None:
        sample["feedback"] = {
            "source": "socketcan_kernel_receive_timestamp",
            "received_unix_ns": {name: frame.received_unix_ns for name, frame in feedback_frames.items()},
            "age_ms": {
                name: max(0.0, (time_monotonic_ns - frame.received_monotonic_ns) * 1e-6)
                for name, frame in feedback_frames.items()
            },
        }
    return sample


def build_metadata(
    *,
    task: str,
    can: str,
    sample_hz: float,
    output: Path,
    camera_video: Path | None,
    gripper_reverse: bool,
    kd: float,
    gripper_kd: float,
    control_hz: float = 200.0,
    feedback_timeout_s: float = 0.25,
    zero_tolerance_deg: float = 3.0,
    zero_confirm_timeout_s: float = 3.0,
) -> dict[str, Any]:
    """Build the metadata row written before every B601-RS episode."""
    return {
        "kind": "metadata",
        "schema": SCHEMA,
        "schema_version": SCHEMA_VERSION,
        "created_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "task": task,
        "arm_model": "seeed_b601_rs",
        "motor_family": "robstride",
        "firmware_driver": "motorbridge",
        "can_interface": "socketcan",
        "can_channel": can,
        "sample_hz": float(sample_hz),
        "control_hz": float(control_hz),
        "feedback_timeout_s": float(feedback_timeout_s),
        "joint_unit": "rad",
        "control_mode": "gravity_compensated_drag",
        "control_architecture": "python_mit_sender_motorbridge_background_rx_and_passive_status_observer",
        "feedback_age_source": "socketcan_kernel_receive_timestamp",
        "drag_control": {
            "arm_kp": 0.0,
            "arm_kd": float(kd),
            "arm_torque": "URDF gravity feedforward",
            "gripper_kp": 0.0,
            "gripper_kd": float(gripper_kd),
            "torque_disable": False,
            "stop_behavior": "safe_zero_fresh_pose_confirmation_then_disable",
            "zero_tolerance_deg": float(zero_tolerance_deg),
            "zero_confirm_timeout_s": float(zero_confirm_timeout_s),
        },
        "layout": "6 arm joints + 1 RobStride gripper",
        "joint_names": list(ARM_JOINTS),
        "gripper": {
            "angle_unit": "degrees",
            "angle_min_deg": 0.0,
            "angle_max_deg": 270.0,
            "reverse": bool(gripper_reverse),
            "state_grasp": "normalized motor angle in 0..1",
        },
        "camera_rgb": {
            "enabled": camera_video is not None,
            "backend": "opencv" if camera_video is not None else None,
            "video_path": None if camera_video is None else str(camera_video),
        },
        "collection": {
            "source_output": str(output),
            "leader_required": False,
            "note": "Single-arm measured-state drag collection; action target is omitted.",
        },
    }


class OpenCVRecorder:
    """Synchronous camera writer, imported only when --camera-index is set.

    ``read()`` runs on the recording thread and may block. Frame
    indices associate video with JSONL rows; this is not hardware clock sync.
    """

    def __init__(
        self,
        index: int,
        path: Path,
        width: int,
        height: int,
        fps: float,
        preview_path: Path | None = None,
    ) -> None:
        """Open the camera and MP4 writer without importing OpenCV at module load."""
        import cv2

        self.cv2 = cv2
        self.cap = cv2.VideoCapture(index)
        if not self.cap.isOpened():
            raise RuntimeError(f"cannot open OpenCV camera index {index}")
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self.width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or width
        self.height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or height
        self.path = path
        self.preview_path = preview_path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.writer = cv2.VideoWriter(
            str(path),
            cv2.VideoWriter_fourcc(*"mp4v"),
            fps,
            (self.width, self.height),
        )
        if not self.writer.isOpened():
            self.cap.release()
            raise RuntimeError(f"cannot open video writer {path}")
        self.index = 0

    def read(self) -> dict[str, Any] | None:
        """Capture one frame, optionally update the GUI preview, and write video."""
        ok, frame = self.cap.read()
        if not ok:
            return None
        if self.preview_path is not None:
            self.preview_path.parent.mkdir(parents=True, exist_ok=True)
            self.cv2.imwrite(str(self.preview_path), frame)
        self.writer.write(frame)
        row = {
            "video_path": str(self.path),
            "video_frame_index": self.index,
            "width": self.width,
            "height": self.height,
            "age_at_sample_ms": 0.0,
        }
        self.index += 1
        return row

    def close(self) -> None:
        """Release the camera and video writer."""
        self.writer.release()
        self.cap.release()


@dataclass
class SessionOptions:
    """Settings shared by the CLI and GUI for one RS-only episode.

    ``hz`` controls JSONL/video sampling. ``control_hz`` controls the
    dedicated feedback/MIT loop; both are requested rates, not hard real-time
    guarantees.
    ``duration`` and ``max_samples`` use zero for an unlimited session.
    ``calibrate`` is opt-in because calibration changes motor zero offsets.
    """
    can: str = "can0"
    hz: float = 20.0
    control_hz: float = 200.0
    feedback_timeout_s: float = 0.25
    zero_tolerance_deg: float = 3.0
    zero_confirm_timeout_s: float = 3.0
    duration: float = 0.0
    max_samples: int = 0
    output: Path | None = None
    task: str = "B601-RS hand-guided drag collection"
    calibration_dir: Path | None = None
    robot_id: str = "b601_rs_drag"
    calibrate: bool = False
    kd: float = 0.2
    gripper_kd: float = 0.05
    gripper_reverse: bool = False
    camera_index: int | None = None
    camera_width: int = 640
    camera_height: int = 480
    camera_fps: float = 20.0
    camera_video: Path | None = None
    camera_preview_path: Path | None = None


class ShutdownError(RuntimeError):
    """Retain an enabled/uncertain session so the GUI can retry its zero return."""

    def __init__(self, session: "B601RSDragSession", cause: BaseException) -> None:
        """Attach the live session; callers must not announce a disabled arm."""
        self.session = session
        super().__init__(f"B601-RS shutdown is incomplete; support the arm and retry: {cause}")


class B601RSDragSession:
    """RS-only enabled drag with separate control, measurement and recording.

    MotorBridge owns its Rust receive socket. This wrapper sends MIT commands
    and observes independent timestamped status copies without polling that
    socket. Gravity, commands and JSONL use the same measured snapshot.
    Normal disable is permitted only after new post-return frames confirm
    all six joints and the gripper are within the configured zero tolerance.
    """

    def __init__(self, options: SessionOptions) -> None:
        """Validate settings and prepare the follower without opening CAN."""
        for name in ("hz", "control_hz", "feedback_timeout_s", "zero_tolerance_deg", "zero_confirm_timeout_s"):
            value = getattr(options, name)
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be finite and positive")
        for name in ("kd", "gripper_kd"):
            value = getattr(options, name)
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and nonnegative")
        self.options = options
        try:
            from lerobot_robot_seeed_b601 import (
                SeeedB601RSFollower,
                SeeedB601RSFollowerConfig,
            )
        except ImportError as exc:
            raise RuntimeError(
                "B601-RS recording needs the plugin environment; install the "
                "B601 plugin requirements (lerobot, draccus, motorbridge)."
            ) from exc
        config = SeeedB601RSFollowerConfig(
            port=options.can,
            id=options.robot_id,
            calibration_dir=options.calibration_dir,
            gravity_urdf_path=str(RS_URDF),
        )
        self.follower = SeeedB601RSFollower(config)
        # The shared follower checks this flag before any disconnect side
        # effect, including a LeRobot __del__ call after a failed zero return.
        self.follower._drag_shutdown_authorized = False
        self.connected = False
        self._io_lock = RLock()
        self._control_stop = Event()
        self._control_thread: Thread | None = None
        self._control_error: BaseException | None = None
        self._feedback_watch: RobStrideFeedbackWatch | None = None
        self._latest_feedback: dict[str, StatusFrame] = {}
        self._zero_confirmed = False
        self._shutdown_error: ShutdownError | None = None

    def connect(self) -> None:
        """Listen before setup, then require fresh state and start enabled drag.

        Configuration may temporarily disable motors to switch MIT mode,
        before collection. The control loop starts before camera/file setup
        so those operations cannot leave gravity updates stopped.
        """
        try:
            self._feedback_watch = self._new_feedback_watch()
            self.follower.connect(calibrate=self.options.calibrate)
            self.connected = True
            if self.follower._gravity_pairing is None:
                raise RuntimeError("B601-RS refuses kp=0 drag without an available gravity model")
            if any(name not in self.follower.motors for name in (*ARM_JOINTS, GRIPPER)):
                raise RuntimeError("B601-RS expects six arm motors and a gripper")
            deadline = time.monotonic() + max(1.0, self.options.feedback_timeout_s)
            while True:
                try:
                    self._read_feedback()
                    break
                except FeedbackTimeout:
                    if time.monotonic() >= deadline:
                        raise
                    time.sleep(0.005)
            self.start_control()
        except BaseException:
            if self.follower.bus is not None:
                self.connected = True
            self.close()
            raise

    def _read_feedback(self) -> dict[str, StatusFrame]:
        """Drain our own socket and require recent state from every motor."""
        if self._feedback_watch is None:
            raise RuntimeError("B601-RS feedback listener is not open")
        self._feedback_watch.drain()
        frames = require_fresh(
            self._feedback_watch.snapshot(), (*ARM_JOINTS, GRIPPER),
            self.options.feedback_timeout_s, time.monotonic_ns(),
        )
        for name, frame in frames.items():
            if frame.fault_bits:
                raise RuntimeError(f"B601-RS {name} reports fault bits 0x{frame.fault_bits:02x}")
            if frame.temperature_c > self.follower.config.temp_overheat_threshold_c:
                raise RuntimeError(f"B601-RS {name} is overheated ({frame.temperature_c:.1f} C)")
        return frames

    def _new_feedback_watch(self) -> RobStrideFeedbackWatch:
        """Create a passive listener using the configured IDs and RS model bounds."""
        limits = {
            name: B601_RS_LIMITS[self.follower.motor_model_mapping[name]]
            for name in (*ARM_JOINTS, GRIPPER)
        }
        return RobStrideFeedbackWatch(self.options.can, self.follower.config.motor_can_ids, limits)

    def send_drag_command(self, frames: Mapping[str, StatusFrame]) -> None:
        """Send zero stiffness, damping and gravity using one measured snapshot.

        No enable/disable or feedback-poll command is sent here. The gripper
        stays enabled with zero kp and damping, allowing manual opening/closing.
        """
        with self._io_lock:
            if not self.connected:
                raise RuntimeError("B601-RS drag session is not connected")
            positions = {name: float(frames[name].pos) for name in ARM_JOINTS}
            gravity = self.follower._gravity_feedforward(positions_rad=positions)
            if set(gravity) != set(ARM_JOINTS) or any(not math.isfinite(value) for value in gravity.values()):
                raise RuntimeError("B601-RS gravity calculation is incomplete or non-finite")
            for name in ARM_JOINTS:
                # kp=0 removes the spring. Referencing current position avoids
                # carrying a remote position target across mode transitions.
                self.follower.motors[name].send_mit(
                    float(frames[name].pos), 0.0, 0.0, self.options.kd, gravity[name],
                )
            self.follower.motors[GRIPPER].send_mit(
                float(frames[GRIPPER].pos), 0.0, 0.0, self.options.gripper_kd, 0.0,
            )

    def _control_tick(self) -> None:
        """Validate actual received frames and send one enabled MIT update."""
        with self._io_lock:
            if not self.connected:
                raise RuntimeError("B601-RS drag session is not connected")
            frames = self._read_feedback()
            self.send_drag_command(frames)
            self._latest_feedback = frames

    def _control_loop(self) -> None:
        """Maintain MIT updates independently of camera, GUI and disk delays."""
        period = 1.0 / self.options.control_hz
        next_tick = time.monotonic()
        while not self._control_stop.is_set():
            now = time.monotonic()
            if now < next_tick:
                self._control_stop.wait(next_tick - now)
                continue
            try:
                self._control_tick()
            except BaseException as exc:
                self._control_error = exc
                self._control_stop.set()
                return
            next_tick += period
            if next_tick < time.monotonic() - period:
                next_tick = time.monotonic()

    def start_control(self) -> None:
        """Check fresh feedback, then start a single Python MIT sender thread."""
        if self._control_thread is not None and self._control_thread.is_alive():
            return
        self._control_error = None
        self._control_stop.clear()
        self._control_tick()
        self._control_thread = Thread(target=self._control_loop, name="b601-rs-control", daemon=True)
        self._control_thread.start()

    def stop_control(self) -> None:
        """Join the sender before safe_zero can send position-control commands."""
        self._control_stop.set()
        thread = self._control_thread
        if thread is current_thread():
            raise RuntimeError("a control thread cannot perform its own shutdown")
        if thread is not None:
            thread.join(timeout=max(1.0, 2.0 / self.options.control_hz))
        if thread is not None and thread.is_alive():
            raise RuntimeError("B601-RS control thread did not stop; refusing to disable motors")
        self._control_thread = None

    @property
    def control_error(self) -> BaseException | None:
        """Return the control failure that stopped periodic MIT updates."""
        return self._control_error

    @property
    def shutdown_pending(self) -> bool:
        """Report a failed shutdown that requires an explicit operator retry."""
        return self._shutdown_error is not None

    @property
    def feedback_age_s(self) -> float | None:
        """Return the oldest published motor frame's receive age, or None."""
        with self._io_lock:
            if len(self._latest_feedback) != len(ARM_JOINTS) + 1:
                return None
            now = time.monotonic_ns()
            return max(0.0, max((now - frame.received_monotonic_ns) * 1e-9 for frame in self._latest_feedback.values()))

    def recording_snapshot(self) -> tuple[dict[str, Any], dict[str, StatusFrame], int]:
        """Atomically snapshot verified motor data without touching a CAN socket."""
        with self._io_lock:
            if not self.connected:
                raise RuntimeError("B601-RS drag session is not connected")
            if self._control_error is not None:
                raise RuntimeError("B601-RS control loop stopped") from self._control_error
            now_ns = time.monotonic_ns()
            frames = require_fresh(
                self._latest_feedback, (*ARM_JOINTS, GRIPPER),
                self.options.feedback_timeout_s, now_ns,
            )
            observation: dict[str, Any] = {}
            for name, frame in frames.items():
                observation[f"{name}.pos"] = math.degrees(frame.pos)
                observation[f"{name}.vel"] = math.degrees(frame.vel)
                observation[f"{name}.torque"] = frame.torq
            return observation, frames, now_ns

    def read_cached_observation(self) -> Mapping[str, Any]:
        """Return the same timestamp-checked snapshot used by the recorder."""
        return self.recording_snapshot()[0]

    def read_and_hold(self) -> Mapping[str, Any]:
        """Run a synchronous tick only when the background sender is stopped."""
        if self._control_thread is not None and self._control_thread.is_alive():
            raise RuntimeError("read_and_hold cannot run alongside the control thread")
        self._control_tick()
        return self.read_cached_observation()

    def _confirm_zero(self) -> None:
        """Require new post-return states within tolerance before disabling.

        safe_zero's normal return only means its trajectory finished. This
        loop repeats the existing zero target while awaiting real feedback.
        A timeout, silent motor or off-target motor leaves disable unauthorized.
        """
        if self._feedback_watch is None:
            raise RuntimeError("cannot confirm zero without a receive listener")
        barrier_ns = time.monotonic_ns()
        deadline = time.monotonic() + self.options.zero_confirm_timeout_s
        errors: dict[str, float] = {}
        while time.monotonic() < deadline:
            self.follower.send_action({f"{name}.pos": 0.0 for name in (*ARM_JOINTS, GRIPPER)})
            self._feedback_watch.drain()
            try:
                frames = require_fresh(
                    self._feedback_watch.snapshot(), (*ARM_JOINTS, GRIPPER),
                    self.options.feedback_timeout_s, time.monotonic_ns(),
                    # Leave a margin for the wall/monotonic conversion bound;
                    # a packet just before the barrier must not authorize exit.
                    after_monotonic_ns=barrier_ns + CLOCK_OFFSET_TOLERANCE_NS,
                )
            except FeedbackTimeout:
                time.sleep(0.02)
                continue
            errors = {name: abs(math.degrees(frame.pos)) for name, frame in frames.items()}
            if not any(frame.fault_bits for frame in frames.values()) and max(errors.values()) <= self.options.zero_tolerance_deg:
                self._zero_confirmed = True
                return
            time.sleep(0.02)
        raise RuntimeError(f"return-to-zero not confirmed within {self.options.zero_confirm_timeout_s}s; errors_deg={errors}")

    def close(self) -> None:
        """Stop drag, run safe_zero and verify actual zero before disconnect.

        Failed shutdown is retained in ShutdownError and guarded against an
        automatic follower destructor. The inherited emergency-overtemperature
        branch can disable independently; this is reported as an abnormal exit.
        """
        retrying = self._shutdown_error is not None
        self._shutdown_error = None
        if not self.connected:
            if self._feedback_watch is not None:
                self._feedback_watch.close()
                self._feedback_watch = None
            return
        try:
            self.stop_control()
            if not self._zero_confirmed:
                if retrying and getattr(self._feedback_watch, "clock_changed", False):
                    self._feedback_watch.close()
                    self._feedback_watch = self._new_feedback_watch()
                    deadline = time.monotonic() + max(1.0, self.options.feedback_timeout_s)
                    while True:
                        try:
                            self._read_feedback()
                            break
                        except FeedbackTimeout:
                            if time.monotonic() >= deadline:
                                raise
                            time.sleep(0.005)
                # Do not home from a missing/stale pose after a bus failure.
                self._read_feedback()
                self.follower.safe_zero(exit_on_complete=False)
                if self.follower._emergency_disable_requested:
                    raise RuntimeError("safe_zero entered its inherited emergency-disable branch")
                self._confirm_zero()
            if self._feedback_watch is not None:
                self._feedback_watch.close()
                self._feedback_watch = None
            self.follower._skip_safe_zero_on_disconnect = True
            self.follower._drag_shutdown_authorized = True
            self.follower.disconnect()
            self.connected = False
        except BaseException as exc:
            self._shutdown_error = ShutdownError(self, exc)
            raise self._shutdown_error from exc


def record(
    options: SessionOptions,
    *,
    stop_event: Event | None = None,
    on_sample: Callable[[dict[str, Any]], None] | None = None,
    session: B601RSDragSession | None = None,
) -> Path:
    """Record one episode and return its JSONL path.

    Writes one metadata row followed by samples and optional video references.
    ``stop_event`` is checked between ticks; ``on_sample`` runs synchronously
    and must stay short to avoid delaying subsequent samples. An internally
    created session is safely homed and disconnected on exit; a caller-supplied
    session remains enabled so recording can start/stop independently of drag.
    These software gates are covered by mocks; real hardware is still untested.
    """
    if not options.task.strip():
        raise ValueError("task must not be empty")
    if options.duration < 0 or options.max_samples < 0:
        raise ValueError("duration and max_samples cannot be negative")

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    output = (options.output or (PLUGIN_ROOT / "recordings" / f"b601_rs_{stamp}.jsonl")).expanduser().resolve()
    video_path = None
    if options.camera_index is not None:
        video_path = (options.camera_video or output.with_suffix(".rgb.mp4")).expanduser().resolve()
    preview_path = None if options.camera_preview_path is None else options.camera_preview_path.expanduser().resolve()

    owns_session = session is None
    session = session or B601RSDragSession(options)
    camera: OpenCVRecorder | None = None
    try:
        if owns_session:
            session.connect()
        if options.camera_index is not None:
            camera = OpenCVRecorder(
                options.camera_index,
                video_path,
                options.camera_width,
                options.camera_height,
                options.camera_fps,
                preview_path,
            )
        output.parent.mkdir(parents=True, exist_ok=True)
        metadata = build_metadata(
            task=options.task,
            can=options.can,
            sample_hz=options.hz,
            output=output,
            camera_video=video_path,
            gripper_reverse=options.gripper_reverse,
            kd=options.kd,
            gripper_kd=options.gripper_kd,
            control_hz=options.control_hz,
            feedback_timeout_s=options.feedback_timeout_s,
            zero_tolerance_deg=options.zero_tolerance_deg,
            zero_confirm_timeout_s=options.zero_confirm_timeout_s,
        )
        session.start_control()
        start_ns = time.monotonic_ns()
        next_tick = time.monotonic()
        count = 0
        with output.open("w", encoding="utf-8") as file_obj:
            file_obj.write(json.dumps(metadata, ensure_ascii=False, separators=(",", ":")) + "\n")
            file_obj.flush()
            while True:
                now = time.monotonic()
                elapsed = (time.monotonic_ns() - start_ns) * 1e-9
                if options.duration and elapsed >= options.duration:
                    break
                if options.max_samples and count >= options.max_samples:
                    break
                if stop_event is not None and stop_event.is_set():
                    break
                if session.control_error is not None:
                    raise RuntimeError("B601-RS control loop stopped") from session.control_error
                if now < next_tick:
                    if stop_event is None:
                        time.sleep(next_tick - now)
                    elif stop_event.wait(next_tick - now):
                        break
                observation, feedback_frames, sample_mono_ns = session.recording_snapshot()
                sample_unix_ns = time.time_ns()
                feedback_age_ms = max(
                    (sample_mono_ns - frame.received_monotonic_ns) * 1e-6
                    for frame in feedback_frames.values()
                )
                camera_row = None if camera is None else camera.read()
                sample = build_sample(
                    observation,
                    elapsed_s=(sample_mono_ns - start_ns) * 1e-9,
                    time_unix_ns=sample_unix_ns,
                    time_monotonic_ns=sample_mono_ns,
                    gripper_reverse=options.gripper_reverse,
                    feedback_age_ms=max(0.0, feedback_age_ms),
                    feedback_frames=feedback_frames,
                )
                if camera_row is not None:
                    sample["camera_rgb"] = camera_row
                file_obj.write(json.dumps(sample, ensure_ascii=False, separators=(",", ":")) + "\n")
                file_obj.flush()
                count += 1
                if on_sample is not None:
                    on_sample(sample)
                next_tick += 1.0 / options.hz
        return output
    finally:
        # Duration, sample-limit, GUI stop and handled signals share this path.
        # SIGKILL, power loss and CAN loss cannot be covered by finally.
        try:
            # connect() may already have attempted cleanup and raised a
            # ShutdownError. Do not silently retry motor motion in finally.
            if owns_session and not session.shutdown_pending:
                session.close()
        finally:
            if camera is not None:
                try:
                    camera.close()
                except Exception as exc:
                    # Video cleanup must not mask ShutdownError and lose the
                    # live session needed to recover an unverified zero return.
                    print(f"camera cleanup failed: {exc}", file=sys.stderr)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command-line options for the standalone RS recorder."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--can", default="can0", help="SocketCAN channel")
    parser.add_argument("--hz", type=float, default=20.0)
    parser.add_argument("--control-hz", type=float, default=200.0, help="requested dedicated MIT loop rate")
    parser.add_argument(
        "--feedback-timeout", dest="feedback_timeout_s", type=float, default=0.25,
        help="maximum age of each motor's kernel-timestamped status frame in seconds",
    )
    parser.add_argument("--zero-tolerance-deg", type=float, default=3.0, help="measured motor-angle tolerance before normal disable")
    parser.add_argument("--zero-confirm-timeout", dest="zero_confirm_timeout_s", type=float, default=3.0)
    parser.add_argument("--duration", type=float, default=0.0, help="seconds; 0 means until Ctrl+C")
    parser.add_argument("--max-samples", type=int, default=0)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--task", required=True)
    parser.add_argument("--id", dest="robot_id", default="b601_rs_drag")
    parser.add_argument("--calibration-dir", type=Path)
    parser.add_argument("--calibrate", action="store_true", help="run the existing B601 calibration prompt")
    parser.add_argument("--kd", type=float, default=0.2, help="arm drag damping")
    parser.add_argument("--gripper-kd", type=float, default=0.05)
    parser.add_argument("--gripper-reverse", action="store_true")
    parser.add_argument("--camera-index", type=int)
    parser.add_argument("--camera-width", type=int, default=640)
    parser.add_argument("--camera-height", type=int, default=480)
    parser.add_argument("--camera-fps", type=float, default=20.0)
    parser.add_argument("--camera-video", type=Path)
    parser.add_argument("--camera-preview-path", type=Path)
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the recorder until duration, sample limit, or Ctrl+C."""
    args = parse_args(argv)
    options = SessionOptions(**vars(args))
    stop_event = Event()

    def stop_handler(_signum: int, _frame: Any) -> None:
        """Request normal recorder shutdown so the safe-zero path can run."""
        stop_event.set()
        print("stopping recording; follower will safe_zero then disable motors")

    signal.signal(signal.SIGINT, stop_handler)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, stop_handler)
    try:
        output = record(options, stop_event=stop_event)
    except ShutdownError as exc:
        print(str(exc), file=sys.stderr)
        retry_shutdown_interactively(exc.session)
        return 1
    except KeyboardInterrupt:
        return 130
    print(f"saved {output}")
    return 0


def retry_shutdown_interactively(session: B601RSDragSession) -> None:
    """Retain an uncertain arm and retry zero return only on operator input.

    EOF is not permission to abandon an enabled/uncertain arm. Noninteractive
    callers should use the GUI/session API to recover rather than force-exit.
    """
    while session.connected:
        try:
            input("回零验证未完成。支撑机械臂并恢复通信后，按 Enter 重试回零与退出：")
        except EOFError:
            print("输入已关闭，保留机械臂会话；需要人工恢复或硬件急停。", file=sys.stderr)
            while session.connected:
                time.sleep(1.0)
            return
        try:
            session.close()
        except ShutdownError as exc:
            print(str(exc), file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
