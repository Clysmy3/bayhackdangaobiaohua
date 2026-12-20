# 逐瓣玫瑰 · 运动学与几何检查

> 自 **2026-12-20 07:00（北京时间，UTC+8）** 起，唯一现行机械结构为 **J7-Spray-P03**（B601-RS，J7 直装安佳喷射奶油罐，03 版 P 下滑块爪尖向内加长 3 mm）。 [现行结构、文件与参数](../../当前机械结构.md) **下文为历史资料**，不得据此选用旧供料机构、行程或真机指令。

[进阶方案](../README.md)　·　[看逐瓣演示](../演示/逐瓣裱花-玫瑰.mp4)　·　[离线慢放](../逐瓣裱花.html)　·　[返回标准版运动规划](../../标准版/README.md)

用扁口花瓣嘴围绕预制花托卷出花心，分三圈叠出 3、5、7 片花瓣。转台带动已完成的花瓣，机械臂在每瓣内提腕、翻转、压低和抬离。下载完整仓库后可直接用浏览器打开离线页。

[检查程序](检查.py)在 1,184 个画面姿态上检查连杆、工具、工位与已完成的花瓣。这组模型中，钢嘴最低点距蛋糕面最小约 1.105 mm，最小关节余量约 15.786°，未检出刚体相交或碰到已完成的花瓣。检查仅覆盖采样时刻的运动学与几何关系。未验证动力学、软管、实际出料和花瓣保形，不能据此设定实机安全间距。

## 在本目录复现

保留仓库内的 B601-RS 模型和标准版共用的短片合成程序。使用 Python 3.12 虚拟环境，运行到 `python 检查.py` 即可复核几何。重做网页需要 Node.js 和 npm，短片使用 Blender 5.3.1、Noto Sans CJK、Noto Serif CJK 和随附的中文旁白。请为本版本使用独立的空缓存目录。

```bash
python -m pip install -r ../../标准版/requirements-media.txt
export CAKE_TEMP="$(mktemp -d)"
python 检查.py
(cd 网页 && npm ci)
python 网页.py
export CAKE_W=1920 CAKE_SAMPLES=20
CAKE_DIR=final CAKE_FRAMES="0:1184" blender -b --factory-startup --python-exit-code 1 -P 场景.py
CAKE_VIEW=wrist CAKE_DIR=wrist CAKE_FRAMES="763:885" blender -b --factory-startup --python-exit-code 1 -P 场景.py
python 短片.py
```
