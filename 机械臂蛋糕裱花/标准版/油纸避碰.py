"""Optional sampled FCL check of the six-axis paper scene, in metres."""
from itertools import combinations
from pathlib import Path

import fcl
import numpy as np

from 检查 import DOC, model, shape, surface, place, transform, put
from plan import PlanningError


def bracket():
    folder = Path(__file__).resolve().parents[1] / '六轴直装试装/V3/打印'
    paths = list(folder.glob('J6-V3.1-双筋-加三圈-P1.90-L11.20.stl'))
    if len(paths) != 1:
        raise FileNotFoundError(f"需要本机 V3.1 加三圈支架 STL，请检查 {folder}")
    path = paths[0]
    count = int.from_bytes(path.read_bytes()[80:84], 'little')
    if not count or path.stat().st_size != 84 + 50 * count:
        raise ValueError("V3.1 STL 格式或长度异常")
    triangles = np.fromfile(path, offset=84, dtype=[('n', '<3f4'), ('p', '<9f4'), ('a', '<u2')])
    vertices = triangles['p'].reshape(-1, 3).astype(float)
    # V3/支架.py applies -9 mm to put the flange on the print bed.
    vertices[:, 2] += 9.
    if not np.isfinite(vertices).all():
        raise ValueError("支架顶点异常")
    return shape(vertices * .001, np.arange(len(vertices), dtype=np.int32).reshape(-1, 3))


def tip(outer_mm, length_mm):
    # Circumscribe the two end circles, not an exact metal die or a seal.
    n = 48
    a = np.arange(n) * (2 * np.pi / n)
    xy = np.column_stack((np.cos(a), np.sin(a))) / np.cos(np.pi/n)
    rings = [np.column_stack((xy * radius, np.full(n, z)))
             for radius, z in ((outer_mm/2, 0.), (13.5, length_mm))]
    return surface(np.array(rings) * .001)


class Geometry:
    def __init__(self, outer_mm, length_mm):
        self.objects = {}
        self.samples = 0
        self.request = fcl.CollisionRequest()
        names = ["base_link"] + [f"link{i}" for i in range(1, 7)]
        for name in names:
            body = DOC.find(f".//body[@name='{name}']")
            meshes = [g.get("mesh") for g in body.findall("geom[@group='1']")]
            self.objects[name] = model(meshes)
        self.objects['bracket'] = bracket()
        self.objects['tip'] = tip(outer_mm, length_mm)
        self.objects['table'], _ = put(fcl.Box(1.10, 1.18, .048), (.28, 0, -.024))
        # Joint pairs and the two intended rigid mating interfaces are omitted.
        skip = {frozenset(pair) for pair in zip(names, names[1:])}
        skip.update(frozenset(pair) for pair in [('base_link', 'table'),
                                                ('link6', 'bracket'), ('bracket', 'tip')])
        self.pairs = [(a, b) for a, b in combinations(self.objects, 2)
                      if frozenset((a, b)) not in skip]

    def check(self, d, sec):
        for name, obj in self.objects.items():
            if name == 'table':
                continue
            if name == 'tip':
                frame = d.site("nozzle")
            else:
                frame = d.body("link6" if name == 'bracket' else name)
            place(obj, transform(frame.xpos, frame.xmat.reshape(3, 3)))
        for a, b in self.pairs:
            if fcl.collide(self.objects[a], self.objects[b], self.request, fcl.CollisionResult()):
                raise PlanningError(f"t={sec:.3f} s 检测到几何相交 {a} / {b}")
        self.samples += 1

    def summary(self):
        return dict(samples=self.samples, pairs_per_sample=len(self.pairs),
                    collisions=0, bracket="J6-V3.1-P1.90-L11.20",
                    tip="齿尖实测外接圆至台肩半径 13.5 mm 的近似圆台",
                    excluded="相邻关节、设计配合面、管路、腕屏、工位杂物及已形成的奶油")
