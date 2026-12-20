"""Build the Bayhack simulation and packaged dynamics from the local RS SDK URDF.

The XML filename is kept for existing callers. Arm coordinates are identical to
the SDK in radians. This module never opens a hardware connection.
"""

import argparse
from copy import deepcopy
import hashlib
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
ROOT = HERE / "model"
URDF = ROOT / "B601-RS.urdf"
MJCF = ROOT / "00_arm_rs_asm_v3.xml"
DYNAMICS = HERE / "lerobot-b601/lerobot_robot_seeed_b601/assets/ReBot_Arm_RS.urdf"
FINGERS = ("gripper_joint1", "gripper_joint2")


def fmt(values):
    return " ".join(format(float(x), ".17g") if x else "0" for x in values)


def quat(origin):
    rotation = Rotation.from_euler(
        "xyz", [float(x) for x in origin.attrib["rpy"].split()]
    )
    return fmt(np.roll(rotation.as_quat(), 1))


def xml(root):
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8") + b"\n"


def dynamics_only(robot):
    """Pure-Python gravity only needs the link inertias and joint chain."""
    root = deepcopy(robot)
    for node in root.findall("material"):
        root.remove(node)
    for link in root.findall("link"):
        for child in link.findall("visual") + link.findall("collision"):
            link.remove(child)
    return xml(root)


def build(robot):
    joints = {j.find("child").get("link"): j for j in robot.findall("joint")}
    if robot.get("name") != "ReBot_Arm_RS" or tuple(
        j.get("name") for j in joints.values() if j.get("type") != "fixed"
    ) != (*(f"joint{i}" for i in range(1, 7)), *FINGERS):
        raise ValueError("Expected the RS SDK arm and both SDK finger joints")

    doc = ET.Element("mujoco", model="D17 B601-RS SDK")
    add = ET.SubElement
    add(doc, "compiler", angle="radian", meshdir="meshes")
    add(doc, "option", timestep="0.001", integrator="implicitfast")
    add(doc, "statistic", center="0.18 0 0.19", extent="0.96")
    add(add(doc, "visual"), "global", azimuth="116", elevation="-21")
    asset = add(doc, "asset")
    for filename in sorted({m.attrib["filename"] for m in robot.iter("mesh")}):
        path = ROOT / filename
        if path.parent != ROOT / "meshes" or not path.is_file():
            raise FileNotFoundError(path)
        add(asset, "mesh", name=path.stem, file=path.name)
    colors = {
        m.get("name"): m.find("color").attrib["rgba"] for m in robot.findall("material")
    }
    world = add(doc, "worldbody")
    add(world, "light", pos="0.2 -0.4 1.5", dir="0 0.2 -1")
    chain = {}
    motors = add(doc, "actuator")
    for link in robot.findall("link"):
        name = link.attrib["name"]
        joint = joints.get(name)
        if joint is None:
            body = add(world, "body", name=name, pos="0 0 0")
        else:
            parent = chain[joint.find("parent").attrib["link"]]
            origin = joint.find("origin")
            body = add(
                parent, "body", name=name, pos=origin.attrib["xyz"], quat=quat(origin)
            )
            if joint.get("type") != "fixed":
                arm = joint.get("type") == "revolute"
                key = joint.attrib["name"]
                limit = joint.find("limit").attrib
                add(
                    body,
                    "joint",
                    name=key,
                    type="hinge" if arm else "slide",
                    axis=joint.find("axis").attrib["xyz"],
                    range=limit["lower"] + " " + limit["upper"],
                    limited="true",
                    damping="0.24" if arm else "2",
                    armature="0.006" if arm else "0.02",
                )
                # Store the URDF velocity as metadata, not as a hard constraint on a physics step.
                cap = limit["effort"]
                add(
                    motors,
                    "motor",
                    name=key + "_sim",
                    joint=key,
                    ctrlrange=f"-{cap} {cap}",
                    user=limit["velocity"],
                )
        chain[name] = body
        inert = link.find("inertial")
        if any(float(x) for x in inert.find("origin").attrib["rpy"].split()):
            raise ValueError(f"{name}: inertia must be expressed in the SDK link frame")
        add(
            body,
            "inertial",
            pos=inert.find("origin").attrib["xyz"],
            mass=inert.find("mass").attrib["value"],
            fullinertia=" ".join(
                inert.find("inertia").attrib[k]
                for k in "ixx iyy izz ixy ixz iyz".split()
            ),
        )
        for geom in link.findall("visual") + link.findall("collision"):
            visual = geom.tag == "visual"
            part = Path(geom.find("geometry/mesh").attrib["filename"]).stem
            color = (
                colors[geom.find("material").attrib["name"]] if visual else "0 0 0 0"
            )
            origin = geom.find("origin")
            # Contact checks use the original meshes in FCL. Stations set their own contact masks.
            add(
                body,
                "geom",
                type="mesh",
                mesh=part,
                group="1" if visual else "3",
                rgba=color,
                contype="0",
                conaffinity="0",
                pos=origin.attrib["xyz"],
                quat=quat(origin),
            )
    add(chain["gripper_end"], "site", name="tcp", size=".003", rgba=".9 .1 .3 1")
    # The tracking demo uses equal finger openings within the shared range.
    add(
        add(doc, "equality"),
        "joint",
        joint1=FINGERS[0],
        joint2=FINGERS[1],
        polycoef="0 1 0 0 0",
    )
    add(add(doc, "keyframe"), "key", name="home", qpos="0 1.5 .52 .85 0 0 .016 .016")
    return xml(doc)


def make(check=False):
    robot = ET.parse(URDF).getroot()
    outputs = {MJCF: build(robot), DYNAMICS: dynamics_only(robot)}
    files = [URDF, *outputs, *sorted((ROOT / "meshes").glob("*.STL"))]
    hashes = []
    for path in files:
        data = outputs[path] if path in outputs else path.read_bytes()
        hashes.append(
            f"{hashlib.sha256(data).hexdigest()}  {path.relative_to(HERE).as_posix()}\n"
        )
    outputs[HERE / "SHA256SUMS"] = "".join(hashes).encode()
    for path, data in outputs.items():
        if check:
            if path.read_bytes() != data:
                raise ValueError(f"Out of date: {path}")
        else:
            path.write_bytes(data)
    print("RS SDK |", "verified" if check else "rebuilt", len(files), "model files")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", help="Verify without writing")
    make(cli.parse_args().check)
