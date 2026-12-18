# B601-RS 拖动采集 GUI 启动指南

本文说明 `b601_rs_drag_gui.py` 的启动前检查、操作方式和安全退出步骤。

## GUI 做什么

这是 B601-RS 单臂重力补偿拖动示教与数据采集工具。采集时记录 6 个机械臂关节和夹爪的实测位置、速度、力矩及时间戳，默认写入 JSONL；可选相机编号以录制视频和预览。

**仅启动窗口不会连接、检测 CAN 或使能电机。** 点击“开启拖拽”后，程序才连接 `can0`、切换电机控制模式并等待 7 路电机的新鲜反馈；成功后 7 个电机保持使能，并运行 `kp=0`、阻尼和 URDF 重力补偿，使机械臂可手动拖动。缺少接口、反馈超时或电机配置不匹配时，不应进入拖动状态。

“开启拖拽（使能）”和“停止拖拽并回零”是两个固定位置、互相独立的按钮；开启按钮只负责使能和进入拖拽，停止按钮只负责回零确认后下使能，不会复用同一个按钮。 “开始录制/停止录制”只控制 JSONL 和可选视频文件，不控制电机使能。录制按钮只有拖拽成功开启后才显示。停止拖拽会停止控制发送，运行 `safe_zero()` 返回程序定义的零位，并等待新的零位反馈确认；确认后才下使能。停止录制不会使机械臂回零。

## 每次启动前检查

在终端执行：

```bash
ip -details link show can0
```

确认接口存在、状态为 `UP`，且 `bitrate 1000000`（1 Mbps）。本机 PCAN-USB 使用 Linux SocketCAN 的 `can0`。若接口显示 `DOWN`，可按以下方式配置；需要管理员权限：

```bash
sudo modprobe peak_usb
sudo ip link set can0 down 2>/dev/null || true
sudo ip link set can0 type can bitrate 1000000 restart-ms 100
sudo ip link set can0 up
ip -details link show can0
```

如果提示设备不存在，先检查 PCAN-USB、驱动和连接。PCAN 换 USB 口或重新插拔后，Linux 可能仍显示 `can0`、但接口会变成 `DOWN`，且需要重新设置 1 Mbps；每次移动/重插后都重新检查并按需执行上面的配置命令。不要在程序运行时重新配置或关闭 CAN。

首次接线、改动 USB 口或重插之后，优先使用下方 MotorBridge Studio 的 `rebot-arm-robstride` 预设扫描，确认 7 个电机 ID 为 1–7。也可使用命令行辅助诊断；扫描前必须确认 `can0` 为 `UP`、波特率为 1 Mbps。

```bash
motorbridge-cli scan --vendor robstride --channel can0 --model rs-00 \
  --transport socketcan --feedback-ids 0xFD \
  --start-id 0x1 --end-id 0x7 --timeout-ms 3000 --param-timeout-ms 1000
```

此扫描只探测设备，不写 ID 或零点。正常应显示 `7 motor(s) found`，ID 为 `0x01` 至 `0x07`。代码默认将 ID 1–6 对应机械臂关节、ID 7 对应夹爪；不要在未核对配置前更改电机 ID。若显示 `can0` 未就绪或全离线，先检查接口是否因换 USB 口/重插而变为 `DOWN`，重新设置 1 Mbps 并拉起接口后再扫；不要重复校零或重写 ID。

确保没有其他程序正在控制同一 CAN 总线（例如 MotorBridge Gateway/Studio、其他 LeRobot 控制进程）。不要同时运行多个控制端。需要用 Studio 调试时，先在 GUI 中停止录制、停止拖拽并确认下使能，再退出 GUI；Studio 调试完成后关闭 Gateway，再启动拖拽 GUI。

## 启动

在桌面图形会话的终端运行：

```bash
cd B601-RS/lerobot-b601
./tools/b601_rs_drag_gui.sh
```

这个脚本会自动加载 Miniforge 的 Conda 初始化脚本并进入 `rebot-b601-rs-sim` 环境；也可以手动执行原来的三条命令：

```bash
conda activate rebot-b601-rs-sim
cd B601-RS/lerobot-b601
python tools/b601_rs_drag_gui.py
```

需在有图形桌面且 Tkinter 可连接显示器的终端启动；纯 SSH/无 `DISPLAY` 会话不能显示窗口。若命令提示找不到 `conda`，先初始化 shell 中的 Conda。

终端运行 GUI 时按 `Ctrl+C` 会进入安全退出流程：先停止并保存录制，再停止拖拽、回零、等待新的零位反馈确认，最后下使能。终端会依次打印退出进度，只有看到 `退出完成。` 才表示窗口和退出流程已经完成。若零位确认失败，程序会保留窗口和机械臂会话，不会强行关闭；请支撑机械臂后在 GUI 中点击“重试回零并下使能”。

## 手动拖拽与录制

1. 确认机械臂已经按硬件教程完成 ID 和零位设置，供电、急停和 CAN 连接正常。
2. 确认机械臂被牢固安装，周围无人、无障碍物；操作者能立即切断电机电源。首次测试先让机械臂处于安全、可支撑的姿态，并从小幅度、慢速拖动开始。
3. 确认界面 CAN 接口为 `can0`、采样频率和保存目录正确。相机编号留空表示不使用相机。
4. 点击“开启拖拽”。先观察状态区出现 CAN 正常、7 路反馈新鲜、MIT 拖动中，再轻柔测试手动拖动。此时可以拖动，不会自动写录制文件。
5. 需要采集数据时，再编辑任务描述，设置时长（`0` 表示不限时），点击“开始录制”。点击“停止录制”只保存并结束当前录制，机械臂仍保持拖拽使能。
6. 不需要继续拖动时，确认已停止录制，再点击“停止拖拽并回零”。等待零位确认及下使能完成。若状态异常、反馈缺失、出现异响/过热或动作不受控，立即停止；必要时使用硬件急停/断电。

采集文件默认为插件目录下的 `recordings/b601_rs_时间戳.jsonl`。每条样本包含状态数据；设置相机后还会生成对应视频和预览文件。启动窗口本身不会创建采集数据。

## 停止与退出

- 先点击“停止录制”保存当前数据；之后可继续手动拖动而不录制。
- 点击“停止拖拽并回零”后，程序执行 `safe_zero()`，等待所有 7 路电机回零后的新反馈确认，再下使能。
- 停止录制后，等待界面显示文件已保存；停止拖拽后，等待界面显示回零确认并下使能完成。两种操作相互独立。
- 只有显示“已回零并下使能”后，才关闭窗口或断开设备。
- 若显示退出未确认/回零失败，机械臂可能仍保持使能：支撑机械臂、保持通信并使用“重试回零并下使能”；不要强行关闭窗口或启动新会话。
- 不要用 `kill -9` 结束程序。突然断电、拔 CAN、进程被强杀时，Python 无法保证完成回零或安全下使能。

## 常见问题

- **`can0` 不存在或 DOWN：** 重新插接并检查 PCAN 驱动，再配置 SocketCAN（见上文）。
- **开启拖拽后反馈超时：** 核对电机电源、CAN_H/CAN_L、波特率 1 Mbps、ID 1–7，以及是否有其他程序占用 CAN。不要通过盲目重写 ID 或零点来尝试修复。
- **Studio 已连接但扫描全离线：** WebSocket 连接只证明网页连上 Gateway，不代表 CAN 接口已启动。先运行 `ip -details link show can0`；若显示 `DOWN`，按上文设置 bitrate `1000000` 并 `UP`，然后在 Studio 选择 `rebot-arm-robstride`，扫描 ID 1–7。不要重复校零或重写 ID。
- **窗口中文乱码：** 确认系统安装了中文字体并重启 GUI；Tk 进程启动后不会自动重新载入字体列表。
- **窗口无法启动：** 从桌面终端启动，检查 `DISPLAY` 和 Python 环境中的 Tkinter。

## MotorBridge Studio 网页调试

Studio 网页地址：<https://motorbridge.github.io/motorbridge-studio/>。它是 WebSocket 客户端；网页本身不直接连 PCAN，需要本机运行 MotorBridge WebSocket Gateway。确保 CAN 已启动，且拖拽 GUI 和其他 CAN 控制程序已退出。

在一个单独终端启动 Gateway（仅监听本机，默认端口 `9002`）：

```bash
conda activate rebot-b601-rs-sim
motorbridge-gateway -- --bind 127.0.0.1:9002
```

看到 `ws_gateway listening on ws://127.0.0.1:9002` 后，保持 Gateway 终端运行，打开 Studio 网页并连接 `ws://127.0.0.1:9002`。按照 Seeed 初始化教程操作：

1. 在“机械臂型号”中选择 **`rebot-arm-robstride`**，不要只选通用 RobStride 电机型号。
2. 扫描并确认 ID `1` 到 `7` 全部在线。机械臂预设用于整臂配置；通用单电机型号页面不等同于整臂初始化流程。
3. 按教程完成机械臂校零；已经完成校零就不要重复校零。
4. 首次参数初始化时点击“套用默认模板”，等待写入后回读校验完成。此步骤写入电机控制参数，并非扫描在线所必需；已初始化过则不必重复写入。

确认网页已连到本机 Gateway；不要把 Gateway 绑定到 `0.0.0.0` 暴露到网络。

停止 Gateway：在其终端按 `Ctrl+C`。Studio 调试时网页操作可以直接驱动电机；先支撑好机械臂并确保急停可及。Studio 与拖拽 GUI 不要并行运行；使用完 Studio 后按 `Ctrl+C` 关闭 Gateway，再启动拖拽 GUI。

## 快速命令

```bash
# 检查 CAN
ip -details link show can0

# （按需）只读扫描电机 ID
motorbridge-cli scan --vendor robstride --channel can0 --model rs-00 \
  --transport socketcan --feedback-ids 0xFD \
  --start-id 0x1 --end-id 0x7 --timeout-ms 3000 --param-timeout-ms 1000

# 启动拖拽/采集 GUI（自动进入 Conda 环境）
cd B601-RS/lerobot-b601
./tools/b601_rs_drag_gui.sh

# 或者单独启动 MotorBridge Gateway 供 Studio 网页连接
conda activate rebot-b601-rs-sim
motorbridge-gateway -- --bind 127.0.0.1:9002
```
