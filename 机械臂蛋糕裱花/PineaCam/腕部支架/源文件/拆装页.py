"""打包离线拆装页，复用表情仿真网页的本地依赖。"""

import base64
import gzip
import io
import os
import subprocess
import sys
from pathlib import Path

from PIL import Image

from 装配数据 import CAM, ROOT

DIR = Path(__file__).resolve().parent
WEB = CAM.parent / "标准版/网页"
MODULES = Path(os.environ.get("CAKE_MODULES", WEB / "node_modules")).resolve()


def b64(data):
    return base64.b64encode(data).decode()


def build(tmp):
    binary = MODULES / ("@esbuild/win32-x64/esbuild.exe" if os.name == "nt" else ".bin/esbuild")
    js = subprocess.check_output(
        [
            str(binary),
            str(DIR / "拆装页.js"),
            "--bundle",
            "--minify",
            "--charset=utf8",
            "--format=iife",
            "--legal-comments=none",
        ],
        env={**os.environ, "NODE_PATH": str(MODULES)},
    ).decode()
    licenses = "\n".join(
        p.read_text(encoding="utf8")
        for p in (MODULES / "three/LICENSE", CAM.parents[1] / "B601-RS/model/LICENSE")
    )
    diagram = Image.open(ROOT / "图片/01-固定原理与剖面.png")

    def image(im):
        buf = io.BytesIO()
        im.save(buf, format="WEBP", quality=95)
        return "data:image/webp;base64," + b64(buf.getvalue())

    html = (DIR / "拆装页.html").read_text(encoding="utf8")
    html = html.replace("@MESH@", b64(gzip.compress((tmp / "model.json").read_bytes(), mtime=0)))
    fasteners = Image.open(ROOT / "图片/04-螺丝孔位与牙型剖面.png")
    html = html.replace("@SECTION@", image(fasteners.crop((1120, 327, 2098, 1189))))
    html = html.replace("@FASTENERS@", image(fasteners))
    for key, name in [
        ("LOWER", "02-外夹安装"),
        ("UPPER", "03-相机锁紧与拆卸"),
        ("TRIAL", "05-试片与打印方向"),
    ]:
        html = html.replace("@" + key + "@", image(Image.open(ROOT / "图片" / (name + ".png"))))
    html = html.replace("@DIAGRAM@", image(diagram)).replace("@LICENSE@", licenses)
    html = html.replace("@FACE@", "data:image/png;base64," + b64((tmp / "face.png").read_bytes()))
    html = html.replace("@JS@", js.replace("</script", r"<\/script"))
    (ROOT / "松果CAM支架拆装.html").write_text(html, encoding="utf8")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
