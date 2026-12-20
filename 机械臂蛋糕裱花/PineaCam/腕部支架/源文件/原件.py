"""从两个指定版本的 STEP 摘取检验参考。中间 STL 放在用户给出的临时目录。"""

import argparse
import tempfile
import zipfile
from hashlib import sha256
from pathlib import Path

import cadquery as cq
import numpy as np
import trimesh as tr
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer

from 支架 import BASE, ROOT

ARM_SHA = "40c2b7c134ea7471f79861abf537bd02ba2f5da4bd36f0526e1891cad5a1f771"
CAM_SHA = "cc9149d3dc8f07e251276ecf51ef8121c129051dcfc557045478729745a820f2"
ARM = [302, 272, 273, 277, 280, 296, 297, 298, 299]
CAM = [639, 640, 641, 643, 162, 1, 3]
ZIP = ROOT.parent / "模型资料/原始资料/松果CAM_尺寸与原厂三维结构资料.zip"


def extract(step, out, is_arm):
    expected, ids, letter = (ARM_SHA, ARM, "A") if is_arm else (CAM_SHA, CAM, "C")
    assert sha256(step.read_bytes()).hexdigest() == expected, "参考文件版本变动，请重新核对实体索引和坐标系"
    r = STEPControl_Reader()
    r.ReadFile(str(step))
    assert r.TransferRoots() > 0
    exp = TopExp_Explorer(r.OneShape(), TopAbs_SOLID)
    # STEP -> 装配坐标。两组旋转的行列式都是 +1，接头方向对照 motor_5.STL。
    pose = (
        [[-1, 0, 0, -99], [0, 0, 1, 0], [0, 1, 0, -320.746134], [0, 0, 0, 1]]
        if is_arm
        else [[0, 1, 0, -3.225], [-1, 0, 0, 0], [0, 0, 1, 24.86 + BASE], [0, 0, 0, 1]]
    )
    for i in range(max(ids) + 1):
        assert exp.More()
        if i in ids:
            file = out / f"{letter}{i}.stl"
            solid = cq.Shape.cast(exp.Current())
            assert solid.exportStl(str(file), tolerance=0.012, angularTolerance=0.12, relative=False)
            m = tr.load_mesh(file)
            m.apply_transform(pose)
            if is_arm and i == 302:
                assert abs(solid.Volume() - 16426.0916) < 0.02 and np.allclose(
                    m.extents, [66, 63, 15], atol=0.06
                )
                m.apply_translation([0, 0, -m.bounds[1, 2]])
            if not is_arm and i == 639:
                assert np.allclose(m.extents, [19.1, 66.25, 50.72], atol=0.03)
            m.export(file)
            print(file.stem, m.bounds.round(3).ravel(), flush=True)
        exp.Next()


def references(arm, out):
    out.mkdir(exist_ok=True, parents=True)
    extract(arm, out, True)
    with tempfile.TemporaryDirectory() as tmp:
        step = Path(tmp) / "MaixCAM2_3.0.step"
        with zipfile.ZipFile(ZIP) as z:
            step.write_bytes(z.read(step.name))
        extract(step, out, False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("arm", type=Path, help="reBot_B601_RS_v1.0_20260625.step")
    parser.add_argument("out", type=Path, help="临时目录")
    args = parser.parse_args()
    references(args.arm, args.out)
