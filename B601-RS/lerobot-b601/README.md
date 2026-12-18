# Seeed reBot Arm B601 Follower Integration with LeRobot

This repository provides the **Follower Arm (Robot)** integration for the **reBot Arm B601** with the [LeRobot](https://github.com/huggingface/lerobot) framework. It enables the B601 arm to be used as a follower robot in teleoperation and data collection workflows.

## Supported Hardware

*   **Robot**: Seeed reBot Arm B601 Series (6-DOF + Gripper)
*   **Motors**: Damiao (DM4340 + DM4310), RobStride
*   **Communication**: CAN bus via USB-CAN adapter, including SocketCAN-compatible adapters and Damiao's USB2CAN adapter

## Installation

1.  **Install LeRobot**:
    Follow the instructions in the [LeRobot repository](https://github.com/huggingface/lerobot) to install the base library. A very quick summary is shown below.

    ```shell
    conda create -y -n lerobot python=3.12
    conda activate lerobot
    conda install ffmpeg -c conda-forge
    git clone https://github.com/huggingface/lerobot.git
    cd lerobot
    pip install -e .
    ```

2.  **Install the `motorbridge` Python package**:

    ```shell
    pip install motorbridge
    ```

3.  **Install this package**:
    Clone this repository and install it in editable mode:

    ```bash
    git clone https://github.com/Seeed-Projects/lerobot-robot-seeed-b601.git
    cd lerobot-robot-seeed-b601
    pip install -e .
    ```

    Or install from PyPI:

    ```bash
    pip install lerobot-robot-seeed-b601
    ```

    Upon installation, two robot variants are registered:
    *   `seeed_b601_dm_follower`: B601 follower using Damiao motors - **Primary supported path**
    *   `seeed_b601_rs_follower`: B601 follower using RobStride motors - **Registered; standalone RS drag collection is provided below**

    ```shell
    # Verify that the follower configs are visible to LeRobot
    lerobot-teleoperate --help | grep SeeedB601

    # Expected output includes
    SeeedB601DMFollowerConfig ['robot']:
    SeeedB601RSFollowerConfig ['robot']:
    ```

## Configuration

Default motor mapping for the B601 follower:

*   `shoulder_pan`: master ID `0x01`, feedback ID `0x11`, motor model `dm4340p`
*   `shoulder_lift`: master ID `0x02`, feedback ID `0x12`, motor model `dm4340p`
*   `elbow_flex`: master ID `0x03`, feedback ID `0x13`, motor model `dm4340p`
*   `wrist_flex`: master ID `0x04`, feedback ID `0x14`, motor model `dm4310`
*   `wrist_yaw`: master ID `0x05`, feedback ID `0x15`, motor model `dm4310`
*   `wrist_roll`: master ID `0x06`, feedback ID `0x16`, motor model `dm4310`
*   `gripper`: master ID `0x07`, feedback ID `0x17`, motor model `dm4310`

*   **CAN adapter types**:
    *   `socketcan`: for SocketCAN-compatible adapters such as `can0`
    *   `damiao`: for Damiao serial bridge adapters such as `/dev/ttyACM0`
    *   `robstride`: registered in config, but the dedicated adapter path is not yet supported by the current `motorbridge` Python SDK integration

Make sure your actual motor names, IDs, wiring, and motor models match these defaults before running calibration or teleoperation.

## Usage

### Pair a follower with a B601 leader

```shell
lerobot-teleoperate \
    --robot.type=seeed_b601_dm_follower \
    --robot.id=follower1 \
    --robot.port=/dev/ttyACM4 \
    --robot.can_adapter=damiao \
    --teleop.type=seeed_b601_dm_leader \
    --teleop.id=leader1 \
    --teleop.port=/dev/ttyACM5 \
    --teleop.can_adapter=damiao
```

### Teleoperate with follower cameras

```shell
lerobot-teleoperate \
    --robot.type=seeed_b601_dm_follower \
    --robot.id=my_b601_follower \
    --robot.port=/dev/ttyACM4 \
    --robot.can_adapter=damiao \
    --robot.cameras="{ up: {type: opencv, index_or_path: /dev/video10, width: 640, height: 480, fps: 30}, side: {type: intelrealsense, serial_number_or_name: 233522074606, width: 640, height: 480, fps: 30}}" \
    --teleop.type=seeed_b601_dm_leader \
    --teleop.id=my_b601_leader \
    --teleop.port=/dev/ttyACM5 \
    --teleop.can_adapter=damiao \
    --display_data=true
```

### Standalone B601-RS drag teaching (single arm)

The RS variant can now be used without a 102-LD leader for hand-guided data
collection. This is a separate RS-only entrypoint; the normal follower and DM
entrypoints remain available. It keeps the RobStride motors enabled in MIT mode, sends
`kp=0`/small `kd` plus the bundled URDF gravity feedforward, and records the
six arm joints, gripper state, velocity, torque and timestamps.

Install the plugin requirements first, then run the recorder from this
directory:

```shell
python3 tools/record_b601_rs_drag.py \
  --can can0 \
  --task "pick up the red block and place it on the yellow plate"
```

The desktop interface provides the same start/stop, task, output directory,
camera and live joint-state workflow:

```shell
python3 tools/b601_rs_drag_gui.py
```

GUI 使用 A3/Nero 数据采集工作台的卡片式布局，提供采集统计、J1-J6/夹爪
角度速度力矩、CAN/反馈质量、RGB 预览、运行日志和回零重试状态；界面重做
不改变底层零力矩控制和安全退出流程。

完整的控制时序、数据字段、依赖和已知限制见工作区文档：
[`docs/teleoperation/单臂拖动采集.md`](../../../docs/teleoperation/单臂拖动采集.md)。

`--camera-index` adds an OpenCV RGB MP4 and a live preview image. The JSONL
file uses schema `b601_rs_drag_jsonl`; `leader` and `action_target` are
intentionally `null` because this is measured-state drag teaching, not a
two-arm leader/follower episode.

Safety: this mode is gravity-compensated drag control, not `disable_torque()`.
All motors remain enabled during the drag and recording loop. When recording
stops, the standalone wrapper runs the `safe_zero()` return-to-zero command
sequence, waits for new status frames from all seven motors, verifies the
configured measured-position tolerance, and only then disables the motors.
When this verification fails it retains the live session and offers a retry;
it does not silently disable at an uncertain pose. Keep a hand on the arm
during first tests and have an emergency stop available. The
`--calibrate` option is opt-in; without
it, the existing calibration file is used when available.

For more LeRobot operations, please refer to the official documentation:

https://huggingface.co/docs/lerobot/il_robots

## Notes

*   The standalone recorder defaults to `calibrate=False`. `--calibrate` opts
    into the existing interactive calibration flow, which can disable torque
    and reset motor zero offsets; prepare mechanical support first.
*   Local shared-follower edits include implausible-temperature filtering and
    the gripper's return to 0 motor degrees. These edits also affect callers of
    the shared follower; the independent recorder does not isolate them.
*   A returning `safe_zero()` is only the completed command sequence; the
    standalone wrapper adds the measured final-arrival check. Session retry,
    the shared disconnect guard, and headless GUI retry state are covered by
    mock tests. Actual window interaction, real CAN, firmware status reporting
    and mechanical behavior still need validation.
