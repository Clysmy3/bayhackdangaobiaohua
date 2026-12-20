"""Refresh just the embedded SDK arm in the standalone task manager."""

import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "B601-RS/model/00_arm_rs_asm_v3.xml"
STUDIO = ROOT / "机械臂蛋糕裱花/裱花练习台.html"
PAGE = Path(__file__).with_name("蛋糕任务管理系统.html")
BLOCK = re.compile(r"^const armLinks=.*?,armMesh=.*?;$", re.M)


def numbers(text):
    return [float(x) for x in text.split()]


def embedded_arm():
    model = MODEL.read_bytes()
    source = re.search(r'id="payload">([^<]+)</script>', STUDIO.read_text("utf-8"))
    payload = json.loads(gzip.decompress(base64.b64decode(source[1], validate=True)))
    digest = hashlib.sha256(model).hexdigest()
    if payload.get("model_sha256") != digest:
        raise ValueError("Rebuild 裱花练习台.html from the current RS SDK model first")
    bodies = list(ET.fromstring(model).find("worldbody").iter("body"))
    names = [b.attrib["name"] for b in bodies]
    # The browser FK uses this order, six local Z axes and two 16 mm slides.
    if names != ["base_link", *(f"link{i}" for i in range(1, 7)),
                 "gripper_end", "gripper_left", "gripper_right"]:
        raise ValueError(f"Check task manager FK for body order {names}")
    links = []
    arm = {}
    for body, name in zip(bodies, names):
        joint = body.find("joint")
        axis = [0, 0, 0]
        limits = []
        if joint is not None:
            axis = numbers(joint.attrib["axis"])
            limits = numbers(joint.attrib["range"])
            if axis[:2] != [0, 0] or abs(axis[2]) != 1:
                raise ValueError(f"Unsupported axis on {name}")
            if name.startswith("gripper_") and (
                axis[2] != 1 or not limits[0] <= 0.016 <= limits[1]
            ):
                raise ValueError(f"Unsupported finger on {name}")
        links.append([name, numbers(body.get("pos", "0 0 0")),
                      numbers(body.get("quat", "1 0 0 0")), axis, limits])
        arm[name] = payload["arm"][name][1]
        meshes = [g.get("mesh") for g in body.findall("geom") if g.get("group") == "1"]
        if [part[0] for part in arm[name]] != meshes:
            raise ValueError(f"Studio meshes differ from the SDK for {name}")
    mesh = dict(arm=arm, nozzle=payload["nozzle"], motifs=[m[0] for m in payload["motifs"]],
                sides=payload["sides"], model_sha256=digest)

    def compact(data):
        return json.dumps(data, separators=(",", ":"), allow_nan=False)

    return f"const armLinks={compact(links)},armMesh={compact(mesh)};"


def update(check=False):
    html = PAGE.read_bytes().decode("utf-8")
    block = embedded_arm()
    result, n = BLOCK.subn(lambda _: block, html)
    if n != 1:
        raise ValueError(f"Expected one embedded arm, found {n}")
    if result != html:
        if check:
            raise ValueError(f"Outdated SDK arm in {PAGE.name}")
        PAGE.write_bytes(result.encode("utf-8"))
    print(PAGE.name, "verified" if check else "updated")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", help="Check without writing")
    update(cli.parse_args().check)
