"""在网页回放的每帧，把机械臂其余零件外包盒投到顶盖坐标，检查新增组件间隔。"""

import gzip
import itertools
import json
import re
from base64 import b64decode
from pathlib import Path

import numpy as np
import trimesh as tr

ROOT = Path(__file__).resolve().parents[1]
CAM = ROOT.parent


def frames(key):
    return np.frombuffer(b64decode(key), "<f4").reshape(-1, 4, 4).astype(float)


def bbox(bounds):
    return np.array([(*p, 1) for p in itertools.product(*np.asarray(bounds).T)])


def main():
    html = (CAM / "松果CAM表情仿真.html").read_text(encoding="utf8")
    data = json.loads(gzip.decompress(b64decode(re.search('id="payload">(.+?)</script>', html)[1])))
    mount_to_link = np.array([[1, 0, 0, 87], [0, 0, -1, -103], [0, 1, 0, -30.75], [0, 0, 0, 1]])
    pose = frames(data["arm"]["link4"][0]) @ mount_to_link
    inv = np.linalg.inv(pose)
    # 外壳保守含镜头、侧键、顶键。再并入全部支架、软垫和紧固件。
    bracket = np.load(ROOT / "源文件/装配网格.npz")
    ext = np.vstack([bracket[k] for k in bracket if k.endswith("_v")])
    lo = np.minimum(ext.min(0), [-16.5, -34.2, 8])
    hi = np.maximum(ext.max(0), [10.6, 33.2, 58.72])
    results = {}

    def body(name, bounds, mat):
        p = bbox(bounds)
        xyz = np.einsum("nij,kj->nki", mat[:, :3], p)
        d = np.linalg.norm(np.maximum(np.maximum(xyz.min(1) - hi, lo - xyz.max(1)), 0), axis=1)
        results[name] = (round(float(d.min()), 3), int(d.argmin()))

    for _, (t, parts) in data["arm"].items():
        rel = inv @ frames(t)
        for k, *_ in parts:
            if k == "motor_5":
                continue  # 静态接触和插头另在装配检查中核算。
            m = tr.load_mesh(CAM.parents[1] / f"B601-RS/model/meshes/{k}.STL")
            body(k, m.bounds * 1000.0, rel)
    pitch = np.deg2rad(data["pitch"])
    t = frames(data["tool"])
    body("喷嘴与料筒", [[-14, -14, -5], [14, 14, 98]], inv @ t)
    tilt = tr.transformations.rotation_matrix(pitch, [0, 1, 0])
    tilt[2, 3] = 97
    body("上端弯头", [[-23, -20, -5], [23, 20, 81]], inv @ t @ tilt)
    # 贝塞尔曲线和网页相同。控制点相邻最大距离的 3 倍给出参数速度上界，
    # 减去半个采样步和半径后才算净空下界。
    a = t[:, :3] @ [81 * np.sin(pitch), 0, 97 + 81 * np.cos(pitch), 1]
    b = a + t[:, :3, :3] @ [40, 18, 142]
    end = np.array([207 + 57 * np.cos(0.25), 305 - 57 * np.sin(0.25), 108])
    guide = end + [120, 0, 272]
    step = 256
    u = np.linspace(0, 1, step + 1)[None, :, None]
    curve = (
        a[:, None] * (1 - u) ** 3
        + 3 * b[:, None] * u * (1 - u) ** 2
        + 3 * guide * u**2 * (1 - u)
        + end * u**3
    )
    local = np.einsum("nij,nkj->nki", inv[:, :3, :3], curve) + inv[:, None, :3, 3]
    gap = np.linalg.norm(np.maximum(np.maximum(lo - local, local - hi), 0), axis=2)
    vmax = 3 * max(
        np.linalg.norm(a - b, axis=1).max(),
        np.linalg.norm(b - guide, axis=1).max(),
        np.linalg.norm(guide - end),
    )
    lower = gap.min(1) - 4 - vmax / (2 * step)
    results["示意软管"] = (round(float(lower.min()), 3), int(lower.argmin()))
    print(len(pose), lo, hi, sorted(results.items(), key=lambda p: p[1])[:8])
    assert min(v[0] for v in results.values()) > 0, "外包盒相交需细查"
    report = {
        "单位": "mm",
        "网页采样帧数": len(pose),
        "支架相机紧固件总包络": [lo.round(3).tolist(), hi.round(3).tolist()],
        "各外包盒间距下界及零起算帧号": results,
        "范围": "网页既有轨迹与示意软管。原盖及接头见装配检查。未覆盖帧间运动、实际走线、真实负载及其他轨迹。",
    }
    (ROOT / "验证/轨迹检查.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
