# B601-RS 共享模型和仿真

D17 莫比乌斯队 · 机械臂蛋糕裱花

要做蛋糕裱花，请从[标准版 MuJoCo 运动规划与动力学跟踪](../机械臂蛋糕裱花/标准版/README.md)开始。

**第一次打开只要跑仿真。** 这份目录包含本地模型、30 个 STL、一个四秒的 MuJoCo 跟踪示例和独立的 Seeed LeRobot 控制插件源码。无需下载其他模型，无需启动 ROS、接 CAN 或连机械臂。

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
4000 steps | 30 meshes | max TCP travel 51.2 mm | peak arm error 0.116 deg
```

## 目录和适用范围

- [B601-RS.urdf](model/B601-RS.urdf) 与 [meshes](model/meshes) 一起使用。此副本将 ROS 包路径改成相对路径，网格与 Seeed 源文件一致，大小写须保留。
- [00_arm_rs_asm_v3.xml](model/00_arm_rs_asm_v3.xml) 是用 [build_mjcf.py](build_mjcf.py) 从该 URDF 派生的 MuJoCo 版本。文件已生成，重建时才需要运行 `python B601-RS/build_mjcf.py`。6 个转动关节加 2 个指爪滑动关节，两指等距联动。长度用米，角度用弧度。项目 MJCF 的六个转轴与该 URDF 的轴向相反，角度换算需变号，第四轴范围取 ±1.57 rad。请勿将仿真关节值直接写入设备。
- [sim.py](sim.py) 在 MuJoCo 里运行带偏置力补偿的 PD 跟踪。只测自由空间运动，关闭了模型碰撞响应，不表示通过负载、夹持、接触、制动或食品安全验证。该脚本不导入硬件插件。
- [lerobot-b601](lerobot-b601/) 提供 RS 控制配置、从臂驱动、重力补偿、拖动采集、示例和测试。插件依赖独立，见 [上游说明](lerobot-b601/README.md) 和 [pyproject.toml](lerobot-b601/pyproject.toml)。要开发插件请在单独环境安装 `python -m pip install -e ./B601-RS/lerobot-b601`。部分示例会操作真机，须在核准臂型、标定、急停和隔离条件后使用。这里未连接真机。

## 来源和许可

| 资产 | 上游固定版本 | 处理 |
| --- | --- | --- |
| RS 模型 | [Seeed-Projects/reBot-Isaacsim · 158f873](https://github.com/Seeed-Projects/reBot-Isaacsim/tree/158f87317fcaa35a7d1706ef364e324d3565939e/urdf/00-arm-rs_asm-v3) | 仅取 URDF 和 30 个 STL，保留 [MIT 许可](model/LICENSE) |
| 控制插件 | [Seeed-Projects/lerobot-robot-seeed-b601 · a9de6d3](https://github.com/Seeed-Projects/lerobot-robot-seeed-b601/tree/a9de6d38315cd5913c6b5dbdaf57d7bb09d3cffa) | 保留 [MIT 许可](lerobot-b601/LICENSE)，移除发布工作流和仓库元数据，整理行尾及示例目录 |
| 项目仿真 | 本目录的转换与运行脚本 | 对齐裱花演示中的六轴方向与末端坐标，演示使用的 28 个网格已与原工位逐个比对。单独保留两指的完整碰撞网格 |

可在本目录运行 `sha256sum -c SHA256SUMS` 核对模型文件。无需递归拉取子模块。
