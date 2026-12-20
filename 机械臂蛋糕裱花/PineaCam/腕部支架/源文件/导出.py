"""将同一套实体输出为 STEP、打印朝向 STL、五件通用 3MF 和预览所用的毫米网格。"""

import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import cadquery as cq
import numpy as np
import trimesh as tr

from 支架 import COLORS, ROOT, parts
from 网格 import coupon, printable_meshes

OUT = ROOT / "打印"
PRINT = {"A": "A-底托", "B_R": "B-弧形夹脚-打两件", "C_L": "C-L-压臂-按键侧", "C_R": "C-R-压臂-USB侧"}
PLAN = [("A", 44, 44), ("B_R", 106, 44), ("B_R", 106, 81), ("C_L", 44, 133), ("C_R", 112, 133)]
PLATE = "J5-外抱支架-全套五件.3mf"
NS = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
ET.register_namespace("", NS)


def tag(name):
    return "{" + NS + "}" + name


def printable(mesh, name):
    g = mesh.copy()
    if name.startswith("C"):
        # 平整的外侧面落床。卡槽朝上，压臂根部沿层内方向承力。
        angle = -np.pi / 2 if name == "C_R" else np.pi / 2
        g.apply_transform(tr.transformations.rotation_matrix(angle, (1, 0, 0)))
    g.apply_translation(-g.bounds[0])
    return g


def plate(models):
    doc = ET.Element(tag("model"), unit="millimeter")
    res = ET.SubElement(doc, tag("resources"))
    build = ET.SubElement(doc, tag("build"))
    for idx, (name, m) in enumerate(models.items(), 1):
        obj = ET.SubElement(res, tag("object"), type="model", name=PRINT[name], id=str(idx))
        geo = ET.SubElement(obj, tag("mesh"))
        v = ET.SubElement(geo, tag("vertices"))
        f = ET.SubElement(geo, tag("triangles"))
        for p in m.vertices:
            ET.SubElement(v, tag("vertex"), **{a: f"{x:.6f}" for a, x in zip("xyz", p)})
        for i, j, k in m.faces:
            ET.SubElement(f, tag("triangle"), v1=str(i), v2=str(j), v3=str(k))
    for name, x, y in PLAN:
        ET.SubElement(
            build,
            tag("item"),
            objectid=str(list(models).index(name) + 1),
            transform=f"1 0 0 0 1 0 0 0 1 {x} {y} 0",
        )
    path = OUT / PLATE
    with ZipFile(path, "w") as archive:

        def add(filename, content):
            archive.writestr(ZipInfo(filename), content, compress_type=ZIP_DEFLATED)

        add(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>',
        )
        add(
            "_rels/.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>',
        )
        add("3D/3dmodel.model", ET.tostring(doc, encoding="utf-8", xml_declaration=True))
    scene = tr.load(path, force="scene")
    assert (
        len(scene.graph.nodes_geometry) == 5
        and abs(scene.volume - sum(models[k].volume for k, *_ in PLAN)) < 0.05
    )
    bounds = []
    for g in scene.dump():
        assert g.is_volume and g.body_count == 1 and abs(g.bounds[0, 2]) < 0.001
        assert g.bounds[0, :2].min() >= 4 and g.bounds[1, :2].max() <= 216
        for other in bounds:
            assert np.maximum(other[0, :2] - g.bounds[1, :2], g.bounds[0, :2] - other[1, :2]).max() >= 6
        bounds.append(g.bounds)
    print(path.name, scene.extents.round(3), "mm", round(scene.volume / 1000, 2), "cm³")


def export():
    OUT.mkdir(exist_ok=True)
    assembly = cq.Assembly(name="J5_PineaCam_M3x0.5")
    printable_parts, display = {}, {}
    total = 0
    meshes = dict(printable_meshes())
    for name, work in parts():
        shape = work.val()
        assert len(shape.Solids()) == 1 and shape.isValid(), name
        rgb = bytes.fromhex(COLORS[name.split("_")[0]][1:])
        assembly.add(shape, name=name, color=cq.Color(*(float(v) / 255 for v in rgb), 1.0, True))
        total += shape.Volume(1e-6)
        m = meshes[name]
        assert len(m.vertices) < 65536
        assert m.is_volume and m.body_count == 1 and abs(m.volume / shape.Volume(1e-6) - 1) < 0.005, name
        display[name + "_v"] = m.vertices.astype("<f4")
        display[name + "_f"] = m.faces.astype("<u2")
        display[name + "_c"] = np.frombuffer(rgb, dtype="u1")
        if name in PRINT:
            p = printable(m, name)
            target = OUT / (PRINT[name] + ".stl")
            p.export(target)
            again = tr.load_mesh(target)
            printable_parts[name] = again
            assert again.is_volume and again.body_count == 1 and np.isclose(again.bounds[0], 0).all()
            print(name, len(p.faces), p.extents.round(3))
    np.savez_compressed(ROOT / "源文件/装配网格.npz", **display)
    path = ROOT / "J5-外抱支架装配.step"
    assembly.export(str(path))
    solids = cq.importers.importStep(str(path)).solids().vals()
    assert len(solids) == len(meshes) == 13 and all(q.isValid() for q in solids)
    assert abs(sum(q.Volume(1e-6) for q in solids) - total) < 0.05
    print("STEP", len(solids), "solids", round(total, 2), "mm³")
    plate(printable_parts)
    sample = coupon()
    file = OUT / "00-先试-M3双孔试片.stl"
    sample.export(file)
    read = tr.load_mesh(file)
    assert read.is_volume and read.body_count == 1 and np.allclose(read.extents, [25, 12, 10])
    print(file.name, round(read.volume, 3), "mm³")


if __name__ == "__main__":
    export()
