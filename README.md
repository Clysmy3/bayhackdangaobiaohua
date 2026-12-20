# 机械臂蛋糕裱花

D17 莫比乌斯队 · 生活方式主题 · 硬件赛道 · 未来智能家居

## 快速使用

以下命令按本机环境记录。真机仍暂停使能。重启 CAN 会中断通信，须先确认机械臂有独立支撑、驱动已安全停机且没有控制程序占用总线。不要用重设零位绕过保护。

### 使用 MotorBridge Studio 设置电机零位（Set Zero）

```bash
cd -- /media/lmz/ubuntu-extend/arm_robotics_workspace/rebot-b601-workspace && /home/lmz/.venvs/rebot-b601-rs/bin/motorbridge-gateway -- --bind 127.0.0.1:9002
```

上面的命令只启动网关。电机零位通过 [MotorBridge Studio](https://motorbridge.github.io/motorbridge-studio/) 中的 **Set Zero** 功能设置。

### 启动 CAN 通信并检查电机在线状态（ID 1–7）

```bash
cd /media/lmz/ubuntu-extend/arm_robotics_workspace/rebot-b601-workspace && \
source ~/anaconda3/etc/profile.d/conda.sh && \
conda activate rebot-b601-rs-sim && \
sudo ip link set can0 down && \
sudo ip link set can0 type can bitrate 1000000 && \
sudo ip link set can0 up && \
ip -details link show can0 && \
motorbridge-cli scan \
  --vendor robstride \
  --transport socketcan \
  --channel can0 \
  --start-id 1 \
  --end-id 7 \
  --timeout-ms 300
```

**一只开口星齿嘴，三种裱花手法。** 家人挑花形、留出想写字的位置。B601-RS 负责提落、倾斜和转腕，推料器配合松紧，让同一种奶油霜在蛋糕上形成星花、贝壳花边和旋花。

**[蛋糕任务管理系统](frontend/蛋糕任务管理系统.html)**　·　**[看 43 秒 Blender 演示](机械臂蛋糕裱花/演示/一嘴三花-标准版.mp4)**　·　[离线裱花练习台](机械臂蛋糕裱花/裱花练习台.html)　·　[等比例 A4 练习纸](机械臂蛋糕裱花/演示/裱花练习纸-A4.pdf)

![一只开口星齿嘴做出的星花、贝壳边与旋花，Blender 仿真画面](机械臂蛋糕裱花/演示/一嘴三花.jpg)

**松果 CAM 表情屏**　[打开腕部安装仿真](机械臂蛋糕裱花/PineaCam/松果CAM表情仿真.html)　·　[看 14 秒腕部联动](机械臂蛋糕裱花/PineaCam/演示/腕部表情联动.mp4)　·　[独立循环版](机械臂蛋糕裱花/PineaCam/应用包/cream_loop_v1.0.0.zip)　·　[使用说明](机械臂蛋糕裱花/PineaCam/README.md)

现场使用 [frontend](frontend/) 中的蛋糕任务管理系统编辑、预览和导出任务。使用神经网络描线时，通过本地 HTTP 服务打开页面，保留同目录的 `assets/`。

单独研究手法时，下载完整仓库并解压，用现代浏览器打开 `机械臂蛋糕裱花/裱花练习台.html`，即可离线切换视角、慢放或逐帧看动作。演示使用仿真画面，奶油成形和实机供料待验证。

[标准版项目方案](机械臂蛋糕裱花/README.md)　·　[MuJoCo 裱花运动规划](机械臂蛋糕裱花/标准版/README.md)　·　[贝壳边轨迹视频](机械臂蛋糕裱花/演示/MuJoCo-贝壳边运动规划.mp4)　·　[采购清单](机械臂蛋糕裱花/采购清单.md)　·　[采购分工表](机械臂蛋糕裱花/采购清单.csv)　·　[B601-RS 模型和控制插件](B601-RS/README.md)

## 团队现在做什么

| 版本 | 花嘴和手法 | 用途 |
| --- | --- | --- |
| Lite | 裱花袋剪圆孔，走直线和弧线 | 校准出料、启停与拖尾 |
| **标准版 · 当前主线** | **一只开口星齿嘴，定点挤提、斜挤压尾、绕圈收尖** | **先做出一排能辨认的贝壳边，再完成三种花形** |
| Pro Max | 扁口花瓣嘴，转台与机械臂配合，逐瓣裱出玫瑰 | 进阶研究，后续再做实物 |

**12 月 19 日实机准备**　[同高油纸工位与六轴复核](机械臂蛋糕裱花/标准版/油纸工位.md)　·　[两条演示路线与四个旧项目的代码入口](机械臂蛋糕裱花/实机演示与代码迁移.md)　·　[J6 直装花嘴复核](机械臂蛋糕裱花/标准版/连裱复核.py)　·　[M7 螺杆试料记录](机械臂蛋糕裱花/标准版/螺杆试料记录.csv)

运动组可对照[单枚贝壳与五枚连裱的原仿真](机械臂蛋糕裱花/标准版/README.md)。工程片沿用旧夹爪和活塞模型，现有 J6 直装花嘴需重算出口位置，M7 已改作供料，禁止套用原夹爪回零。另有[基础机械臂自检](B601-RS/sim.py)。[URDF](B601-RS/model/B601-RS.urdf)、30 个 STL 和 [Seeed LeRobot 控制插件](B601-RS/lerobot-b601/) 已随仓库提供。整机裱花待联调。

早期选题「同席」已停止，原材料收在 [同席](同席/) 目录。
