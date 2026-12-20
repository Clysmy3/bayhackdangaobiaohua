"""Build one offline viewer from the supplied GLB, practice data and board art."""
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
CAM = HERE.parent
CAKE = CAM.parent
WEB = CAKE / "标准版/网页"
MODULES = Path(os.environ.get("CAKE_MODULES", WEB / "node_modules")).resolve()
sys.path.insert(0, str(CAM))
from cream_face.face import draw, cv2
from cream_face.cues import cue, MODES
from bracket import bracket


def b64(data):
    return base64.b64encode(data).decode()


def housing():
    data = (CAM / "模型资料/模型/MaixCAM2.glb").read_bytes()
    end = 20 + struct.unpack_from("<I", data, 12)[0]
    gltf = json.loads(data[20:end])

    def array(i):
        a = gltf["accessors"][i]
        b = gltf["bufferViews"][a["bufferView"]]
        offset = end + 8 + b.get("byteOffset", 0) + a.get("byteOffset", 0)
        n = {"SCALAR": 1, "VEC3": 3}[a["type"]]
        dtype = {5126: "<f4", 5123: "<u2", 5125: "<u4"}[a["componentType"]]
        return np.frombuffer(data, dtype, a["count"]*n, offset).reshape(-1, n)

    def parts(i, parent):
        node = gltf["nodes"][i]
        transform = np.eye(4)
        transform[:3, 3] = node.get("translation", [0, 0, 0])
        transform[:3, :3] = Rotation.from_quat(node.get("rotation", [0, 0, 0, 1])).as_matrix()
        world = parent @ transform
        for child in node.get("children", []):
            yield from parts(child, world)
        # Outer housing, switches, lens, LCD, touch glass of the supplied v24 GLB.
        if i not in (7, 526, 527, 528, 531, 532, 534):
            return
        for item in gltf["meshes"][node["mesh"]]["primitives"]:
            v = array(item["attributes"]["POSITION"]) @ world[:3, :3].T + world[:3, 3]
            indices = array(item["indices"])
            assert len(v) < 65536 and abs(v).max() < .32767
            yield [item["material"], b64(np.rint(v*100000).astype("<i2")), b64(indices.astype("<u2"))]
    return list(parts(0, np.eye(4)))


def mount_parts():
    return [
        [name, int.from_bytes(bytes(color), "big"), b64(np.rint(v*100).astype("<i2")), b64(f)]
        for name, color, v, f in bracket()
    ]


def motor_five():
    # Preserve the original cap lip and four recessed screws in the close-up.
    path = CAKE.parent / "B601-RS/model/meshes/motor_5.STL"
    raw = np.fromfile(path, dtype=[("normal","<3f4"), ("v","<9f4"), ("attr","<u2")], offset=84)
    vertices, indices = np.unique(np.rint(raw["v"].reshape(-1,3)*100000).astype("<i2"),
                                  axis=0, return_inverse=True)
    assert len(vertices) < 65536
    return ["motor_5", b64(vertices), b64(indices.astype("<u2"))]


def sprites(mode):
    def frame(i):
        return draw(mode, 3.7*i/48)
    sheet = np.vstack([np.hstack([frame(i+j) for j in range(8)]) for i in range(0, 48, 8)])
    return b64(cv2.imencode(".webp", sheet, [cv2.IMWRITE_WEBP_QUALITY, 94])[1])


def build():
    review = (CAKE / "裱花练习台.html").read_text(encoding="utf8")
    payload = re.search('id="payload">(.+?)</script>', review).group(1)
    data = json.loads(gzip.decompress(base64.b64decode(payload)))
    xml = CAKE.parent / "B601-RS/model/00_arm_rs_asm_v3.xml"
    if data.get("model_sha256") != hashlib.sha256(xml.read_bytes()).hexdigest():
        raise ValueError("先用当前 SDK 模型更新裱花练习台")
    phases = ["接近", "落嘴", "起挤", "成形", "收压", "离开", "空移", "退出", "完成"]
    data["phases"] = phases
    data["moods"] = [cue(phases[r[1]], data["spans"][r[0]]["name"]) for r in data["indicators"]]
    data["housing"] = housing()
    data["bracket"] = mount_parts()
    sections = data["arm"]["link4"][1]
    motor = next(i for i,part in enumerate(sections) if part[0]=="motor_5")
    sections[motor] = motor_five()
    data["sheets"] = {mode: sprites(mode) for mode in sorted(MODES | {"lost"})}
    payload = b64(gzip.compress(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode(), mtime=0))
    # Reuse the existing Three.js scene and gesture geometry without repacking the practice page.
    app = (WEB / "app.js").read_text(encoding="utf8")
    start = app[:app.index("    let frame=554")].replace("room,.045", "room,.04")
    geometry = app[app.index("    function geometry(i)"):app.index("    function setup(index,selected)")]
    player = start + "\n" + geometry + (HERE / "viewer.js").read_text(encoding="utf8")
    binary = MODULES / ("@esbuild/win32-x64/esbuild.exe" if os.name == "nt" else ".bin/esbuild")
    js = subprocess.check_output([str(binary), "--bundle", "--minify", "--charset=utf8",
                                  "--format=iife", "--legal-comments=none"],
                                 input=player.encode(), cwd=WEB, env={**os.environ, "NODE_PATH": str(MODULES)}).decode()
    js = "\n".join(line.rstrip(" \t") for line in js.split("\n"))
    licenses = "\n".join(p.read_text(encoding="utf8") for p in
                         (MODULES / "three/LICENSE", CAKE.parent / "B601-RS/model/LICENSE"))
    html = (HERE / "index.html").read_text(encoding="utf8")
    html = html.replace("@LICENSE@", licenses).replace("@PAYLOAD@", payload).replace("@JS@", js.replace("</script", r"<\/script"))
    (CAM / "松果CAM表情仿真.html").write_text(html, encoding="utf8")


if __name__ == "__main__":
    build()
