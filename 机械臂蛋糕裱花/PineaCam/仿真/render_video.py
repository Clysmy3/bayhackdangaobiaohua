import csv
import math
import os
import subprocess
import sys
import xml.etree.ElementTree as et
from pathlib import Path

import imageio_ffmpeg
import mujoco as mj
import numpy as np
from PIL import Image, ImageDraw, ImageFont

R = Path(__file__).resolve().parents[2]
P = R / "PineaCam"
S = R / "标准版"
sys.path[:0] = [str(P), str(S), str(P / "仿真")]
from bracket import bracket
from cream_face.cues import cue
from cream_face.face import cv2, draw
from send_face import SAMPLE
from 成形 import Icing
from 手法 import CENTER, EVENTS

icing = Icing(EVENTS[5])
xml = et.parse(S / "实测前仿真/工位.xml")
xml.find("compiler").set("meshdir", str((R.parent / "B601-RS/model/meshes").resolve()))
xml.find(".//quality").set("shadowsize", "1536")
xml.find(".//quality").set("offsamples", "2")
xml.find(".//map").set("znear", ".10")
arm = xml.find('.//body[@name="link4"]')


def box(x, y, z, w, h, d, c):
    return et.SubElement(
        arm,
        "geom",
        type="box",
        pos=f"{x} {y} {z}",
        size=f"{w} {h} {d}",
        rgba=c,
        contype="0",
        conaffinity="0",
        mass="0",
    )


# Match viewer.js and the printable bracket. Keep recorded motion and inertias unchanged.
for name, color, vertices, faces in bracket():
    key = "j5_mount_" + name
    et.SubElement(
        xml.find("asset"), "mesh", name=key, scale=".001 .001 .001",
        vertex=" ".join(f"{x:.5f}" for x in vertices.ravel()),
        face=" ".join(map(str, faces.ravel())),
    )
    et.SubElement(
        arm, "geom", type="mesh", name=key, mesh=key,
        pos=".087 -.103 -.03075", quat=".7071068 .7071068 0 0",
        rgba=" ".join(f"{x:.5f}" for x in color / 255) + " 1",
        contype="0", conaffinity="0", mass="0",
    )
# In link4 coordinates, the display faces +X, with -Y up and +Z right.
cx, cy, cz = 0.087, -0.103 - 0.008 - 0.02486, -0.03075
box(cx, cy, cz, 0.01055, 0.02486, 0.03312, ".14 .11 .17 1")
box(cx + 0.00658, cy, cz, 0.001, 0.02495, 0.0332, ".91 .17 .19 1")
lcd = box(cx + 0.0108, cy, cz + 0.00214, 0.0003, 0.01836, 0.02448, ".03 .03 .04 1")
lcd.set("name", "pineacam_lcd")
model = mj.MjModel.from_xml_string(et.tostring(xml.getroot(), encoding="unicode"))
data = mj.MjData(model)
rows = list(csv.DictReader(SAMPLE.open(encoding="utf-8-sig")))
end = float(rows[-1]["time_s"])
W, H = 1600, 900
rw, rh = 948, 658
cam = mj.MjvCamera()
mj.mjv_defaultCamera(cam)
cam.lookat[:] = [0.270, 0, 0.210]
cam.distance = 0.865
cam.azimuth = 143
cam.elevation = -12


def project(sc):
    c = mj.mjv_averageCamera(sc.camera[0], sc.camera[1])
    dirs = np.stack([np.cross(c.forward, c.up), -c.up, c.forward])
    # Project the actual front face in image order: TL, TR, BR, BL.
    panel = data.geom("pineacam_lcd")
    x, y, z = model.geom("pineacam_lcd").size
    rot = panel.xmat.reshape(3, 3)
    if (c.pos - panel.xpos) @ rot[:, 0] <= x:
        return None
    corners = np.array([[x, -y, -z], [x, -y, z], [x, y, z], [x, y, -z]])
    q = (corners @ rot.T + panel.xpos - c.pos) @ dirs.T
    return np.float32(
        q[:, :2] / q[:, 2:] * rh / (2 * math.tan(math.pi / 8)) + [rw / 2, rh / 2]
    )


def icing_model(scene, frame):
    mesh = icing.geometry(frame)
    if mesh is None:
        return
    for p in mesh[::3, ::5].reshape(-1, 3):
        if p[2] < 0.0003:
            continue
        if scene.ngeom >= scene.maxgeom:
            break
        mj.mjv_initGeom(
            scene.geoms[scene.ngeom],
            mj.mjtGeom.mjGEOM_SPHERE,
            np.ones(3) * 0.0021,
            CENTER + p,
            np.eye(3).flatten(),
            np.array([0.91, 0.24, 0.37, 1.0], np.float32),
        )
        scene.ngeom += 1


def font(n, b=True):
    if os.name != "nt" and "CAM_FONT_PREFIX" not in os.environ:
        weight = "Bold" if b else "Regular"
        return ImageFont.truetype(f"NotoSansCJK-{weight}.ttc", n, index=2)
    return ImageFont.truetype(
        os.environ.get("CAM_FONT_PREFIX", "C:/Windows/Fonts/msyh")
        + ("bd" if b else "")
        + ".ttc",
        n,
    )


rose = "#b33057"
dark = "#351f2d"
fine = "#7d626c"
plate = Image.new("RGB", (W, H), "#faf6ef")
d = ImageDraw.Draw(plate)


def txt(d, x, y, s, n, co=dark, b=True, a="lm"):
    d.text((x, y), s, font=font(n, b), fill=co, anchor=a)


txt(d, 52, 68, "奶油小松", 51, rose)
txt(d, 297, 71, "贝壳边裱花  /  表情联动", 36)
txt(d, 1548, 71, "B601-RS    ×    PineaCam", 31, dark, True, "rm")
d.rounded_rectangle(
    (1030, 136, 1549, 793), radius=26, fill="#fffdf9", outline="#e4d8d3", width=2
)


txt(
    d,
    52,
    851,
    "腕部立装，屏幕朝向夹爪    /    单枚贝壳轨迹    /    0.5 × 回放",
    23,
    fine,
    False,
)
txt(d, 1548, 851, "D17   莫比乌斯队     ·     离线仿真", 23, fine, False, "rm")
desc = {
    "idle": "眨眨眼，等开工",
    "look": "眼睛向下，找准落点",
    "focus": "收起笑容，专心挤花",
    "puff": "眯起眼睛，轻轻收尾",
    "smile": "弯起眼睛，抬起花嘴",
    "done": "撒出彩糖，庆祝完成",
}
img = Image.open(P / "模型资料/预览/screen.png").convert("RGB")
cam_image = np.array(img.resize((636, 509), Image.Resampling.LANCZOS))[
    19:482, 59:577
].copy()
# Four corners of the original 800 x 600 UI in the supplied orthographic product render.
dst = np.float32([[680, 187], [1675, 553], [1331, 1145], [336, 779]]) * 0.318 - [59, 19]
texture = cv2.getPerspectiveTransform(
    np.float32([[0, 0], [639, 0], [639, 479], [0, 479]]), np.float32(dst)
)


def render_lcd(face):
    result = cam_image.copy()
    cv2.warpPerspective(
        face, texture, (518, 463), dst=result, borderMode=cv2.BORDER_TRANSPARENT
    )
    return Image.fromarray(result)


def make(frame, r):
    t = frame / 24
    sec = min(end, max(0, (t - 1) * 0.5))
    row = rows[round(sec * 100)]
    phase = "待机" if t < 1 else row["phase"]
    mode = cue(phase)
    face = draw(mode, t)[:, :, ::-1].copy()
    data.qpos[:6] = [float(row[f"q_sim{k}_rad"]) for k in range(1, 7)]
    data.qpos[6:] = 0.016
    mj.mj_forward(model, data)
    r.update_scene(data, cam)
    icing_model(r.scene, float(row["source_frame"]))
    img = r.render()
    to = project(r.scene)
    if to is not None:
        # Prefilter the small, oblique wrist display to keep its eyes from flickering.
        small = cv2.resize(face, (96, 72), interpolation=cv2.INTER_AREA)
        mat = cv2.getPerspectiveTransform(
            np.float32([[0, 0], [95, 0], [95, 71], [0, 71]]), to
        )
        cv2.warpPerspective(small, mat, (rw, rh), dst=img, borderMode=cv2.BORDER_TRANSPARENT)
    im = plate.copy()
    mask = Image.new("L", (rw, rh))
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, rw - 1, rh - 1), radius=26, fill=255)
    im.paste(Image.fromarray(img), (50, 136), mask)
    top_mask = Image.new("L", (518, 463))
    ImageDraw.Draw(top_mask).rounded_rectangle((0, 0, 517, 490), radius=26, fill=255)
    im.paste(render_lcd(face), (1031, 137), top_mask)
    d = ImageDraw.Draw(im)
    txt(d, 1065, 644, phase, 38, rose)
    txt(d, 1510, 644, "松果 CAM   /   屏幕特写", 21, fine, False, "rm")
    txt(d, 1066, 696, desc[mode], 26)
    d.rounded_rectangle((1066, 752, 1510, 760), radius=4, fill="#f2e4de")
    if sec > 0:
        d.rounded_rectangle(
            (1066, 752, 1066 + 444 * sec / end, 760), radius=4, fill=rose
        )
    return im


with mj.Renderer(model, height=rh, width=rw, max_geom=1800) as r:
    if "--preview" in sys.argv:
        make(306, r).resize((1120, 630), Image.Resampling.LANCZOS).save(
            P / "演示/腕部联动预览.jpg", quality=95
        )
    else:
        out = P / "演示/腕部表情联动.mp4"
        proc = subprocess.Popen(
            [
                imageio_ffmpeg.get_ffmpeg_exe(),
                "-y",
                "-loglevel",
                "error",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-s",
                "1600x900",
                "-r",
                "24",
                "-i",
                "-",
                "-an",
                "-vcodec",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-preset",
                "fast",
                "-crf",
                "17",
                "-movflags",
                "+faststart",
                str(out),
            ],
            stdin=subprocess.PIPE,
        )
        for i in range(336):
            proc.stdin.write(make(i, r).tobytes())
        proc.stdin.close()
        assert proc.wait() == 0
