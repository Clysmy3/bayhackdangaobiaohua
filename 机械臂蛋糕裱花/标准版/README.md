# 标准版 · B601-RS 裱花运动规划

> 自 **2026-12-20 07:00（北京时间，UTC+8）** 起，唯一现行机械结构为 **J7-Spray-P03**（B601-RS，J7 直装安佳喷射奶油罐，03 版 P 下滑块爪尖向内加长 3 mm）。 [现行结构、文件与参数](../当前机械结构.md) **下文为历史资料**，不得据此选用旧供料机构、行程或真机指令。

> **严重安全警示（2026-12-20）** 裱花仿真通过后，真机多次中止，曾触发 J2 偏移保护并卸力失败，另有 J4 卸力报错和连杆接触。程序退出后电机仍可能出力。根因未查清，真机空走未验收。现场未确认独立支撑、连杆分离和驱动状态前暂停使能，禁止直接重跑。见[事件经过、模型对比表与复机条件](../../B601-RS/MODEL_AUDIT.md)。

> **真机安全警示（12 月 19–20 日）**　仿真通过后，真机曾反复中止，出现六轴使能后偏移、卸力异常和未确认下使能。禁止直接套用旧 Isaac Sim 版限位或再次反转六轴。接手前先读[事件复盘与新旧模型对比表](../../B601-RS/MODEL_AUDIT.md)。

[看五枚贝壳的 MuJoCo 工程片](../演示/MuJoCo-贝壳边运动规划.mp4)　·　[全程结果](实测前仿真/全程.json)　·　[单枚轨迹 CSV](实测前仿真/单枚贝壳轨迹.csv)　·　[项目方案](../README.md)

**先跑一枚贝壳。** 同一只六齿开星嘴斜着起挤，在原处附近堆出花头，抬高，随后压低、向前、减压，最后空移。五枚连续时，下一枚压住上一枚的细尾。星花和旋花只换手法，底托始终固定。青点表示规划的出口轨迹，红线表示动力学仿真中出料时的出口轨迹。它们都在蛋糕上方。要看奶油实际能否保形，仍需台架试料。

![五枚贝壳的 MuJoCo 轨迹、全臂姿态、花嘴高度与挤压曲线](../演示/MuJoCo-贝壳边.jpg)

**六轴高位无料**　[真机命令与 Ctrl+C 返程](现场检查.md#六轴高位无料空走)　·　[真机空走](dry_run.py)　·　[六轴驱动](b601_rs.py)　·　[单枚进退场](shell_path.py)

**实机记录**　[七台电机、J6 校零及 J1 回正](现场检查.md)　·　[只读查询](arm_check.py)　·　[限定折叠起姿的底座回正](底座回正.py)

**现场用油纸**　[落点与节拍](油纸工位.md)　·　[同高油纸六轴闭环仿真](油纸六轴.py)　·　[双枚高位无料复核](实测前仿真/油纸/双枚抬高30mm.json)

**77 mm 蛋糕工位对照**　可看[实机演示与代码迁移](../实机演示与代码迁移.md)和[双枚运动学报告](实测前仿真/J6双枚排练/运动学复核.json)。[连裱复核.py](连裱复核.py)按台肩到花嘴齿尖的实测长度重算六轴。下文 `simulate.py` 用于复现旧夹爪工程片，两套工具的关节角不可混用。

挤压曲线和 CSV 中的 `squeeze_0_1` 表示动作节奏。任务编辑、预览与导出使用[蛋糕任务管理系统](../../frontend/蛋糕任务管理系统.html)。[蛋糕工位双枚节拍表](实测前仿真/J6双枚排练/表情与节拍.csv)只对应 77 mm 顶面。M7 螺杆按[输出轴转量和克数](螺杆试料记录.csv)标定。原[活塞方案](供料与标定.md)保留作参考。

## 第一次运行

下载**完整仓库**，保留同级的 [B601-RS](../../B601-RS/README.md)。只跑运动规划需要 Python 3.12、MuJoCo、NumPy 和 SciPy。在仓库根目录运行以下命令，无需接 CAN、启动 ROS、安装 Blender 或控制插件。

```bash
python3.12 -m venv .venv
. .venv/bin/activate
cd 机械臂蛋糕裱花/标准版
python -m pip install -r requirements.txt
python simulate.py --task shell --count 1 --out simulation-output/one
python simulate.py --task shell --viewer --close
```

Windows 使用 `py -3.12 -m venv .venv` 和 `.venv\Scripts\activate`。macOS 打开窗口时用 `mjpython`。没有显示器时去掉 `--viewer --close`，仍然会跑完动力学并输出结果。窗口展示已算出的刚体轨迹，空格暂停，左右键各跳 0.1 秒，C 在全臂与花嘴视角间切换，T 显隐轨迹，R 从头播放，Esc 退出。

| 想检查什么 | 在本目录执行 |
| --- | --- |
| 一排五枚能否连续搭接 | `python simulate.py --task shell --out simulation-output/shell` |
| 星花定点、停压离开 | `python simulate.py --task star --count 1 --viewer --close` |
| 同一只嘴围绕中心转动并收尖 | `python simulate.py --task swirl --viewer --close` |
| 三种动作和两次大换位 | `python simulate.py --out simulation-output/all` |
| 蛋糕中心移动、顶面升高后重新规划 | `python simulate.py --task shell --center-mm 444 5 78` |
| 降低关节速度、加速度预算 | `python simulate.py --task shell --count 1 --vmax 28 --amax 145` |
| 让末端比控制器预估多 20 克 | `python simulate.py --task shell --count 1 --mass-g 180 --assumed-g 160` |
| 回归测试，包括不可达、超差和导出再读 | `python -m unittest -v test_simulation` |

若要检查导入前的原始 STL、非相邻连杆、夹具和已形成的花形，还需安装 `python -m pip install -r requirements-geometry.txt`，再运行 `python simulate.py --geometry --out simulation-output/all`。这一步使用 python-fcl。普通动力学测试本身不依赖 FCL。

## 每次运行重新规划什么

1. [手法.py](手法.py) 描述三种动作。输入为相对蛋糕顶面中心的 XYZ、倾角、倾斜方向、绕嘴轴的转角和 0 至 1 的相对挤压。星花保持 XY，贝壳边让出料与移动错峰，旋花向内收圈。单项练习从起点上方额外 40 mm 处静止接近，停压后抬离。全程另有入场、换位和退场。
2. [workcell.py](workcell.py) 在共享模型上新增固定底托、蛋糕、推料器和带夹套的花嘴。保留夹爪的 `tcp`，新增出口中心 `nozzle`。工位按米建模，默认蛋糕顶面中心在基座坐标系 (441, 0, 77) mm，半径 75 mm，底托高 17 mm。花嘴出口对角约 12.5 mm，接头偏转 24°，工具总质量暂取 160 g。夹套刚性固定，惯量用等效圆柱估算。尺寸与质量均需实测。
3. [plan.py](plan.py) 每个动画帧取三个目标姿态，调用 MuJoCo 的 `mj_jacSite`，从前一姿态做带阻尼的六轴逆解。用两端速度为零的三次样条连接，检查每段内的位置、速度和加速度极值。按速度与加速度约束延长总时间，挤压时钟一起变化。默认预算为 75°/s 和 420°/s²，`--speed` 只是请求倍率。程序遇到超限、不可达或碰撞会中止，尚不具备自行绕障和从任意真机初始姿态进场的能力。
4. [tracking.py](tracking.py) 只在起点设置一次关节位置，之后用惯量前馈、重力与偏置补偿和 PD 反馈计算力矩，以 1 ms 执行一次 `mj_step1`、`mj_step2`。比较动力学算出的出口位姿与解析手法，逐步检查工位接触、关节限位和力矩饱和。另将所有钢嘴顶点变到世界系，取最低点到顶面平面的垂直距离。误差超过 1 mm 或 1°、关节余量低于 1°、接触或饱和时判定本次仿真失败。这些是模型回归阈值，不能作为真机安全标准。
5. [检查.py](检查.py) 可在积分结果上额外采样。用 FCL 检查非相邻连杆、工位包围体、工具与已完成的花形。保留设计中的相邻贝壳搭接，其他花形相交则报错。[成形.py](成形.py) 用几何截面近似奶油展开、贴面和收尾。没有计算奶油流变、摩擦夹持、软管牵扯和供料压力。

## 这组参数跑出的结果

| 测试 | 动力学步数 | 出口峰值位置误差 | 钢嘴最低间隙 |
| --- | ---: | ---: | ---: |
| [一枚贝壳，模型与控制器都用 160 g](实测前仿真/单枚贝壳.json) | 5,167 | 0.0137 mm | 2.181 mm |
| [同一枚，模型 180 g、控制器仍按 160 g](实测前仿真/单枚贝壳-多载20克.json) | 5,167 | 0.6481 mm | 1.634 mm |
| [五颗星花、五枚贝壳、一朵旋花](实测前仿真/全程.json) | 43,125 | 0.0213 mm | 2.167 mm |

**先称重再标定。** 在这套理想化模型里，单是多 20 克，峰值误差就增加约 0.63 mm。将 `--mass-g` 改为 200 并保留 `--assumed-g 160`，单枚测试会因超过 1 mm 中止。这个例子用于复验模型对负载的敏感性，无法推断实际臂的误差、承载上限或安全间距。

全程规划最小关节余量 5.326°，动力学跟踪最小余量 5.328°，峰值关节速度约 67.86°/s，未记录工位接触或饱和。3,106 个姿态的额外网格检查中，四处相邻贝壳搭接，未检出刚体相交或工具碰触已完成的花形。该检查按离散时刻采样，不包含正在出料的奶油。真机须另做负载、限位、急停、隔离、防坠、断联停料和无料试走验证。当前 MJCF 与仓内 SDK 版 URDF 的六轴同号，无需取反。不可直接发送仿真轨迹。见[模型核查记录](../../B601-RS/MODEL_AUDIT.md)。

## 输出给队友

加 `--out 目录` 会写入以下文件，同目录重跑会更新同名文件。跟踪失败时以终端的非零返回值为准。

- [工位.xml](实测前仿真/工位.xml) 是全程场景示例。生成文件名为 `station.xml`，其网格目录相对文件位置生成。用 `ready` 关键帧查看抬高的起点。通用机械臂示例的原始 home 姿态装上该工具后只有约 0.19 mm 余量，本场景不使用它。直接加载 XML 只能看模型，运行 `simulate.py` 才有规划与跟踪。
- `summary.json` 包含设定和统计。`trace.csv` 是 100 Hz 采样加末时刻，单位写在表头，目标与仿真 XYZ 均在基座坐标系。最后一行无下一步力矩，置零。查看[单枚样例](实测前仿真/单枚贝壳轨迹.csv)。
- `trace.npz` 保存 1 kHz 全量数组。时间 `t` 用秒，`qref/q/v` 前六列用 rad、rad/s，最后两列为指爪的 m、m/s。`torque` 前六列为 N·m，后两列为 N。`target/xyz` 用米，`rot` 为出口坐标系在世界系的旋转矩阵。`state` 七列顺序与上文手法一致，位置用 mm，角度用度，最后一列为归一化挤压。`frame` 为手法时间轴，单项练习只截取对应区间。

重做工程片可安装 `requirements-media.txt` 后运行 `python motion_video.py`。Linux 无桌面渲染需可用的 EGL，命令前加 `MUJOCO_GL=egl`。画字默认使用 Linux 的 Noto Sans CJK，其他平台可设置 `CAKE_FONTS` 指向含对应 TTC 的目录。工程片是无声双视角回放。

## 重做主片、练习台与练习纸

直接观看可下载[主片](../演示/一嘴三花-标准版.mp4)或打开[离线练习台](../裱花练习台.html)。重做时在本目录使用上面的 Python 环境。网页打包需 Node.js 和 npm，视频使用 Blender 5.3.1 和 Noto Sans CJK、Noto Serif CJK，练习纸使用 Droid Sans Fallback 和 Noto Sans。下列命令按 Linux 字体路径编写。每次修改动作后换一个空缓存目录，以免跳过已有帧。

```bash
python -m pip install -r requirements-media.txt
export CAKE_TEMP="$(mktemp -d)"
python 检查.py
(cd 网页 && npm ci)
python 网页.py
python 练习纸.py
export CAKE_W=1920 CAKE_SAMPLES=21
CAKE_DIR=final CAKE_FRAMES="0:1036" blender -b --factory-startup --python-exit-code 1 -P 场景.py
CAKE_W=1152 CAKE_VIEW=opening CAKE_DIR=opening-final CAKE_FRAMES="0:55" blender -b --factory-startup --python-exit-code 1 -P 场景.py
CAKE_W=1152 CAKE_VIEW=wrist CAKE_DIR=wrist CAKE_FRAMES="510:646" blender -b --factory-startup --python-exit-code 1 -P 场景.py
python 短片.py
```

主片和练习台按同一套手法做运动学回放，奶油由几何模型生成。动力学结果见上面的 MuJoCo 工程片。合成短片会使用[配音目录](配音/)中随附的 WAV 和时间表。需要重录旁白时，可另装 sherpa-onnx 和 soundfile，将 `KOKORO_MODEL` 指向 [Kokoro 中文模型](https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh)的本地 ONNX 版本，参考[合成脚本](配音/合成.py)。模型权重未打包。
