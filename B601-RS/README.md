# B601-RS 共享模型和仿真

> 自 **2026-12-20 07:00（北京时间，UTC+8）** 起，唯一现行机械结构为 **J7-Spray-P03**（B601-RS，J7 直装安佳喷射奶油罐，03 版 P 下滑块爪尖向内加长 3 mm）。 [现行结构、文件与参数](../机械臂蛋糕裱花/当前机械结构.md)

> **严重安全警示（2026-12-20）** 裱花仿真通过后，真机多次中止，曾触发 J2 偏移保护并卸力失败，另有 J4 卸力报错和连杆接触。程序退出后电机仍可能出力。根因未查清，真机空走未验收。现场未确认独立支撑、连杆分离和驱动状态前暂停使能，禁止直接重跑。见[事件经过、模型对比表与复机条件](MODEL_AUDIT.md)。

> **真机安全警示（12 月 19–20 日）**　仿真通过后，真机曾反复中止，出现六轴使能后偏移、卸力异常和未确认下使能。禁止直接套用旧 Isaac Sim 版限位或再次反转六轴。接手前先读[事件复盘与新旧模型对比表](MODEL_AUDIT.md)。

D17 莫比乌斯队 · 机械臂蛋糕裱花

要做蛋糕裱花，请从[P03 独立工位](../机械臂蛋糕裱花/J7喷射罐仿真/README.md)开始。

**第一次打开只要跑仿真。** 这份目录包含本地模型、32 个 STL、一个四秒的 MuJoCo 跟踪示例和独立的 Seeed LeRobot 控制插件源码。无需下载其他模型，无需启动 ROS、接 CAN 或连机械臂。

## 用 Python 3.12 启动

从仓库根目录运行。需要 Python 3.12 和 pip。Linux 或 macOS 可以这样创建独立环境。

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r B601-RS/requirements.txt
python B601-RS/sim.py
```

Windows 可用 `py -3.12 -m venv .venv` 创建环境，接下来的命令用 `.venv\Scripts\python.exe` 替换 `python`。有桌面时运行 `python B601-RS/sim.py --viewer` 观察四秒往返。macOS 开窗时使用环境中的 `mjpython`。默认无窗口测试会执行 4000 步，检查限位、末端位移、跟踪误差和仿真时间。参考输出如下。

```text
4000 steps | 32 meshes | max TCP travel 51.2 mm | peak arm error 0.116 deg
```

## 目录和适用范围

- [B601-RS.urdf](model/B601-RS.urdf) 与 [meshes](model/meshes) 一起使用。此副本把 SDK 的网格引用统一为同目录下的 `meshes/` 相对路径，网格与 Seeed 源文件一致，大小写须保留。
- [00_arm_rs_asm_v3.xml](model/00_arm_rs_asm_v3.xml) 是用 [build_mjcf.py](build_mjcf.py) 从该 URDF 派生的 MuJoCo 版本。文件已生成，重建时才需要运行 `python B601-RS/build_mjcf.py`。6 个转动关节加 2 个指爪滑动关节，两指等距联动。长度用米，角度用弧度。本项目 URDF、MJCF 与 SDK 的 J1–J6 同号，三者之间不要取反。J2、J3 为 [0, 3.14] rad，J4 为 ±1.57 rad。请勿将仿真关节值直接写入设备。
- [sim.py](sim.py) 在 MuJoCo 里运行带偏置力补偿的 PD 跟踪。只测自由空间运动，关闭了模型碰撞响应，不表示通过负载、夹持、接触、制动或食品安全验证。该脚本不导入硬件插件。
- [lerobot-b601](lerobot-b601/) 提供 RS 控制配置、从臂驱动、重力补偿、拖动采集、示例和测试。插件依赖独立，见 [上游说明](lerobot-b601/README.md) 和 [pyproject.toml](lerobot-b601/pyproject.toml)。要开发插件请在单独环境安装 `python -m pip install -e ./B601-RS/lerobot-b601`。部分示例会操作真机，须在核准臂型、标定、急停和隔离条件后使用。这里未连接真机。

## 来源和许可

| 资产 | 上游固定版本 | 处理 |
| --- | --- | --- |
| RS 模型 | [Seeed-Projects/reBotArm_control_py · 76512ea](https://github.com/Seeed-Projects/reBotArm_control_py/tree/76512eab38ba54f11830e7cdfcba68e11629f902/urdf/RS) | 完整 URDF 与 32 个 STL。原 机械外观资料的 [许可](model/LICENSE) 保留，SDK 资产的再分发条款待核实。 |
| 控制插件 | [Seeed-Projects/lerobot-robot-seeed-b601 · a9de6d3](https://github.com/Seeed-Projects/lerobot-robot-seeed-b601/tree/a9de6d38315cd5913c6b5dbdaf57d7bb09d3cffa) | 保留 [MIT 许可](lerobot-b601/LICENSE)，移除发布工作流和仓库元数据，整理行尾及示例目录 |
| 项目仿真 | 本目录的转换与运行脚本 | 从完整 SDK 模型派生 MJCF 和插件动力学 URDF。直装花嘴工位单独移除夹爪。 |

[模型核查记录与复查命令](MODEL_AUDIT.md) 区分了六轴直装工具、原夹爪和 J7 喷射罐三种配置。

可在本目录运行 `sha256sum -c SHA256SUMS` 核对模型文件。无需递归拉取子模块。
