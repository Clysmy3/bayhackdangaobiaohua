"""Blender 后台脚本。共用网格，分别保留总装、下夹、压臂、底视、观察孔、原盖、孔位、试片和打印盘九个视角。"""

import json
import math
import os
import sys
import xml.etree.ElementTree as ET
from base64 import b64decode
from pathlib import Path
from zipfile import ZipFile

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
TMP = Path(sys.argv[sys.argv.index("--") + 1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
raw = json.loads((TMP / "model.json").read_text())
motor = {"Motor", "Cover", "Plug", "Stock"}
scenes = []
shapes = {}
labels = {
    "A": "底托",
    "B": "弧形夹脚",
    "C": "压臂",
    "Pad": "软垫",
    "M26": "M3×26  /  外圈",
    "M12": "HM3×12  /  左前沉台",
    "M6": "HM3×6  /  侧耳",
    "Cover": "原盖 1-O-CLIP",
    "Motor": "电机",
    "Plug": "接头",
    "Stock": "四颗原沉头螺钉",
    "LCD": "表情屏",
}
vec = lambda p: Vector(p) * 0.001


def material(name, color, metal, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    rgb = tuple((v / 255) ** 2.2 for v in int(color).to_bytes(3, "big")) + (1.0,)
    m.diffuse_color = rgb
    bs = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bs.inputs["Base Color"].default_value = rgb
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metal
    return m


def make_mesh(name, vertices, faces, mat):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata((vertices * 0.001).tolist(), [], faces.tolist())
    mesh.materials.append(mat)
    mesh.update()
    mesh.set_sharp_from_angle(angle=math.radians(26))
    mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
    shapes[name] = mesh
    return mesh


for name, c, vs, fs in raw:
    k = name.split("_")[0]
    metal = 0.72 if k in ["M26", "M12", "M6", "Stock"] else 0.36 if k in ["Cover", "Motor"] else 0.025
    rough = 0.25 if metal > 0.5 else 0.37
    v = np.frombuffer(b64decode(vs), "<i2").reshape(-1, 3) * 0.01
    f = np.frombuffer(b64decode(fs), "<u2").reshape(-1, 3)
    make_mesh(name, v, f, material(name, c, metal, rough))

mat = material("640 × 480", 0x302532, 0, 0.45)
tree = mat.node_tree
shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
img = tree.nodes.new("ShaderNodeTexImage")
img.image = bpy.data.images.load(str(TMP / "face.png"))
img.image.pack()
tree.links.new(img.outputs["Color"], shader.inputs["Base Color"])
tree.links.new(img.outputs["Color"], shader.inputs["Emission Color"])
shader.inputs["Emission Strength"].default_value = 0.47
shader.inputs["Specular IOR Level"].default_value = 0.08
v = np.array(
    [[10.55, 2.14 + 24.48 * i, 32.86 + 18.36 * j] for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
)
lcd = make_mesh("LCD", v, np.array([[0, 1, 2, 3]]), mat)
uv = lcd.uv_layers.new(name="LCD")
for loop, p in zip(uv.data, [(0, 0), (1, 0), (1, 1), (0, 1)]):
    loop.uv = p


# 试片与打印盘按导出的 STL 和 3MF 实际位置呈现，不加入装配场景。
print_dir = ROOT / "打印"


def stl(file, name, color):
    data = np.fromfile(file, offset=84, dtype=[("normal", "<3f4"), ("v", "<9f4"), ("attr", "<u2")])
    vert, ids = np.unique(data["v"].reshape(-1, 3), axis=0, return_inverse=True)
    return make_mesh(name, vert, ids.reshape(-1, 3), material(name, color, 0.025, 0.38))


stl(print_dir / "00-先试-M3双孔试片.stl", "Trial", 0x40AFA3)
for key, from_part, dest, base, matrix in [
    ("Test12", "M12_LF", [6, 6, 26], [18.5, -34, 3], np.eye(3)),
    ("Test6", "M6_R", [19, 6, -10], [-16, 30.25, 15.6], np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]])),
]:
    _, c, vs, fs = next(row for row in raw if row[0] == from_part)
    vertices = np.frombuffer(b64decode(vs), "<i2").reshape(-1, 3) * 0.01
    faces = np.frombuffer(b64decode(fs), "<u2").reshape(-1, 3)
    make_mesh(key, (vertices - base) @ matrix.T + dest, faces, material(key, c, 0.72, 0.25))

printed = {}
with ZipFile(print_dir / "J5-外抱支架-全套五件.3mf") as project:
    plate = ET.fromstring(project.read("3D/3dmodel.model"))
    items = {elm.attrib["id"]: elm.attrib["name"] for elm in plate.findall(".//{*}object")}
    for i, elem in enumerate(plate.findall(".//{*}item")):
        part = items[elem.attrib["objectid"]]
        key = "Print_" + str(i + 1)
        color = {"A": 0x38505D, "B": 0x159E95, "C": 0xEF884B}[part[0]]
        stl(print_dir / (part + ".stl"), key, color)
        printed[key] = tuple(float(v) for v in elem.attrib["transform"].split()[-3:])
        labels[key] = part
labels.update(Trial="双孔试片", Test12="试片上方 HM3×12", Test6="试片下方 HM3×6")


def light(collection, mid, pos, power, span, tint):
    l = bpy.data.lights.new("柔光", "AREA")
    l.energy = power
    l.shape = "RECTANGLE"
    l.size = span * 0.001
    l.size_y = span * 0.001 * 1.28
    l.color = tint
    o = bpy.data.objects.new("柔光", l)
    collection.objects.link(o)
    o.location = vec(mid) + vec(pos)
    o.rotation_euler = (-Vector(pos)).to_track_quat("-Z", "Y").to_euler()


def offset(name, view):
    k = name.split("_")[0]
    s = 1 if "_R" in name else -1
    cam = name.startswith("Cam") or name == "LCD"
    if view == "trial":
        return (0, 0, 0) if name in ("Trial", "Test12", "Test6") else None
    if view == "plate":
        return printed.get(name)
    if name in printed or name in ("Trial", "Test12", "Test6"):
        return None
    if name in motor:
        return (0, 0, 0)
    if view == "stock":
        return None
    if view in ("lower", "under", "seat", "plan") and (cam or k in ("C", "Pad", "M6")):
        return None
    if view == "lower":
        return {
            "A": (0, 0, 33),
            "B": (0, 29 * s, -1),
            "M26": (0, 0, 67),
            "M12": (0, 0, 55),
        }[k]
    if view == "rear":
        return {
            "C": (0, 0, 30),
            "Pad": (0, 0, 8),
            "M6": (0, 24 * s, 0),
        }.get(k, (0, 0, 0))
    return (0, 0, 0)


def shot(view, title, mid, eye, span, aspect):
    s = bpy.data.scenes.new(title)
    scenes.append(s)
    bpy.context.window.scene = s
    s.unit_settings.system = "METRIC"
    s.unit_settings.length_unit = "MILLIMETERS"
    s.render.engine = "CYCLES"
    s.render.resolution_x = int(os.environ.get("RENDER_W", "1650"))
    s.render.resolution_y = round(s.render.resolution_x / aspect)
    s.render.resolution_percentage = 100
    s.render.film_transparent = True
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.cycles.samples = int(os.environ.get("SPP", "24"))
    s.cycles.max_bounces = 5
    s.cycles.use_denoising = True
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.view_settings.exposure = -0.88
    s.world = bpy.data.worlds.new(title)
    s.world.use_nodes = True
    bg = next(n for n in s.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.91, 0.93, 1.0, 1.0)
    bg.inputs["Strength"].default_value = 0.53
    cats = {}
    for code in ("原机", "底托与夹脚", "相机与压臂", "紧固件", "光源与相机"):
        cats[code] = bpy.data.collections.new(code)
        s.collection.children.link(cats[code])
    for name, mesh in shapes.items():
        delta = offset(name, view)
        if delta is None:
            continue
        p = name.split("_")[0]
        category = (
            "原机"
            if name in motor
            else "底托与夹脚"
            if p in ["A", "B"]
            else "相机与压臂"
            if p in ["Pad", "C", "LCD"] or name.startswith("Cam")
            else "紧固件"
        )
        if name in printed or name == "Trial":
            category = "打印件"
            if category not in cats:
                cats[category] = bpy.data.collections.new(category)
                s.collection.children.link(cats[category])
        o = bpy.data.objects.new(name + "  /  " + labels.get(name, labels.get(p, "松果 CAM")), mesh)
        cats[category].objects.link(o)
        o.location = vec(delta)
    rig = cats["光源与相机"]
    light(rig, mid, (245, -265, 335), 6.5, 260, (1.0, 0.94, 0.85))
    light(rig, mid, (-142, -95, 243), 3.4, 220, (0.87, 0.94, 1.0))
    light(rig, mid, (-95, 249, 190), 3.85, 210, (1.0, 0.97, 0.89))
    light(rig, mid, (146, 38, -195), 2.3, 230, (0.83, 0.94, 1.0))
    data = bpy.data.cameras.new(title)
    data.type = "ORTHO"
    data.sensor_fit = "HORIZONTAL"
    data.ortho_scale = span * 0.001
    data.clip_start = 0.0001
    data.clip_end = 20.0
    cam = bpy.data.objects.new(title, data)
    rig.objects.link(cam)
    cam.location = vec(mid) + Vector(eye).normalized() * span * 0.0025
    cam.rotation_euler = (-Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    if view == "plan":
        cam.rotation_euler = (0, 0, math.pi / 2)
    s.camera = cam
    bpy.context.view_layer.update()

    def project(p):
        u, v, _ = world_to_camera_view(s, cam, vec(p))
        return [round(u, 7), round(1.0 - v, 7)]

    coords = [project([0.0, 0.0, 0.0])] + [project(p) for p in np.eye(3) * 100]
    (TMP / (view + ".json")).write_text(json.dumps(coords))
    s["center"] = vec(mid)[:]
    if view in os.environ.get("VIEWS", "hero,lower,rear,seat,under,stock,plan,trial,plate").split(","):
        if use_gpu:
            s.cycles.device = "GPU"
            s.cycles.denoiser = "OPTIX"
        s.render.filepath = str(TMP / (view + ".png"))
        bpy.ops.render.render(write_still=True)
        s.cycles.device = "CPU"
        s.cycles.denoiser = "OPENIMAGEDENOISE"
    s.render.filepath = "//" + view + ".png"


use_gpu = False
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.refresh_devices()
    for dev in prefs.devices:
        dev.use = dev.type == "OPTIX"
        use_gpu |= dev.use
except Exception as exc:
    print(exc)
shot("hero", "01  立装总成", (0, 0, 7), (1, -0.64, 0.42), 126, 0.87)
shot("lower", "02  夹脚分解", (0, 0, 12), (1, -0.39, 0.61), 193, 1.07)
shot("rear", "03  压臂装入", (-6, 0, 22), (-1, 0.39, 0.52), 170, 0.945)
shot("under", "04  下沿仰视", (0, 0, -15), (0.83, -0.72, -0.63), 122, 1.14)
shot("seat", "05  底托观察窗", (0, 0, -9), (1, -0.51, 1.05), 126, 1.13)
shot("stock", "06  原机线缆固定盖", (0, 0, -23), (1, -0.55, 0.88), 113, 1.1)
shot("plan", "07  螺丝孔位俯视", (0, 0, 0), (0, 0, 1), 96, 1.35)
shot("trial", "08  双孔试片", (12.5, 6, 7.7), (0.20, -1, 0.77), 40, 0.93)
shot("plate", "09  打印朝向", (107.4, 117.96, 5.0), (0.23, -1, 2.5), 195, 1)
bpy.context.window.scene = scenes[0]
for sc in list(bpy.data.scenes):
    if sc not in scenes:
        bpy.data.scenes.remove(sc)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type != "VIEW_3D":
            continue
        v = area.spaces.active
        v.overlay.show_overlays = False
        v.shading.type = "SOLID"
        v.shading.color_type = "MATERIAL"
        v.shading.show_cavity = True
        v.shading.cavity_type = "BOTH"
        v.clip_start = 0.0001
        v.clip_end = 25.0
        v.region_3d.view_location = scenes[0]["center"]
        v.region_3d.view_distance = 0.115
        v.region_3d.view_rotation = scenes[0].camera.rotation_euler.to_quaternion()
        v.region_3d.view_perspective = "ORTHO"
notice = bpy.data.texts.new("来源与说明")
notice.write("可在场景列表切换总装和分解。观察模型，勿直接切片。打印请用“打印”目录内的试片与 3MF。\n")
notice.write(
    "外圈 3 颗 M3×26，金色左前沉台用 HM3×12。蓝色 2 颗 HM3×6 从侧面拧入橙色压臂。原盖四颗沉头螺丝保留。\n"
)
notice.write("松果 CAM 外壳参考 MaixCAM2.glb。电机使用原项目 B601-RS/model/meshes/motor_5.STL。\n\n")
notice.write((ROOT.parents[2] / "B601-RS/model/LICENSE").read_text())
if os.environ.get("SAVE") == "1":
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "J5-装配与分解.blend"), compress=True)
