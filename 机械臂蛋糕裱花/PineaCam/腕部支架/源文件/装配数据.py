"""给装配图和离线拆装页准备轻量的显示网格。原机采用仓库内的 motor_5.STL。"""

import gzip
import io
import json
import re
import sys
from base64 import b64decode, b64encode
from pathlib import Path

import numpy as np
import trimesh as tr
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
CAM = ROOT.parent


def display_data(out):
    out.mkdir(exist_ok=True, parents=True)
    html = (CAM / "松果CAM表情仿真.html").read_text(encoding="utf8")
    data = json.loads(gzip.decompress(b64decode(re.search('id="payload">(.+?)</script>', html)[1])))
    img = Image.open(io.BytesIO(b64decode(data["sheets"]["idle"])))
    face = img.crop((5 * 640, 0, 6 * 640, 480)).convert("RGB")
    face.save(out / "face.png")
    items = []

    def push(name, color, p, f):
        assert np.abs(p).max() < 327 and len(p) < 65536
        items.append(
            [
                name,
                int(color, 16),
                b64encode(np.rint(p * 100).astype("<i2")).decode(),
                b64encode(np.array(f, dtype="<u2")).decode(),
            ]
        )

    mesh = tr.load_mesh(CAM.parents[1] / "B601-RS/model/meshes/motor_5.STL")
    mesh.apply_transform([[1000, 0, 0, -87], [0, 0, 1000, 30.75], [0, -1000, 0, -103], [0, 0, 0, 1]])
    base = {}
    for m in mesh.split(only_watertight=False):
        if m.extents[1] > 60:
            key = "Cover"
        elif m.extents[2] > 45:
            key = "Motor"
        elif m.bounds[1, 2] > -1 and abs(m.extents[2] - 7) < 0.02:
            key = "Stock"
        elif m.bounds[1, 2] > -12:
            key = "Plug"
        else:
            key = "Motor"
        base.setdefault(key, []).append(m)
    assert len(base["Stock"]) == 4 and len(base["Cover"]) == 1
    for key, color in [("Cover", "bcc7cf"), ("Plug", "58636e"), ("Stock", "4e5b65"), ("Motor", "768895")]:
        m = tr.util.concatenate(base[key])
        push(key, color, m.vertices, m.faces)
    # 同一个外壳和显示朝向，镜头、按键和线口不做左右翻转。
    for i, (k, v, f) in enumerate(data["housing"]):
        p = np.frombuffer(b64decode(v), "<i2").reshape(-1, 3) * 0.01
        p = np.column_stack([p[:, 1] - 3.225, -p[:, 0], p[:, 2] + 8 + 24.86])
        colors = {
            1: "252631",
            2: "211d25",
            3: "286680",
            60: "2a2933",
            61: "cb4337",
            25: "d63f30",
            62: "39373e",
            63: "14131b",
        }
        push(f"Cam{i:02}", colors[k], p, np.frombuffer(b64decode(f), "<u2").reshape(-1, 3))
    return items + data["bracket"]


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    (folder / "model.json").write_text(
        json.dumps(display_data(folder), separators=(",", ":")), encoding="utf8"
    )
