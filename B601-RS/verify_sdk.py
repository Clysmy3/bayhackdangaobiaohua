"""Audit SDK-derived models and exported stations, optionally against local RS6.

Only model files are read from the SDK. No driver or bus is imported.
"""
import argparse
import hashlib
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import mujoco as mj
import numpy as np
from scipy.spatial.transform import Rotation

from build_mjcf import HERE, MJCF, URDF, make


# SDK 76512ea, after making the mesh paths relative to model/.
SDK_XML = "f909e40c7dbedff66e21b2c4850eadcd4400061c33a15ba6530ebbc24a8f8261"


def check_station(reference, xml, label):
    """Compare J1-J6, independently of the attached tool or starting position."""
    def orientation(node):
        return Rotation.from_quat(np.roll(np.fromstring(node.get("quat"), sep=" "), -1))

    root = ET.fromstring(xml)
    if root.tag != "mujoco" or root.find(".//body[@name='link6']") is None:
        raise ValueError(f"{label}: expected a B601-RS station")
    parent = root.find(".//body[@name='base_link']")
    for i in range(1, 7):
        name = f"body[@name='link{i}']"
        body = parent.find(name) if parent is not None else None
        expected = reference.find(".//" + name)
        if body is None or body.get("pos") != expected.get("pos"):
            raise ValueError(f"{label}: link{i} parent or origin mismatch")
        parent = body
        inertial = body.find("inertial")
        if inertial is None or inertial.attrib != expected.find("inertial").attrib:
            raise ValueError(f"{label}: link{i} mass, COM or inertia mismatch")
        joint = body.find("joint")
        if joint is None or {k: v for k, v in joint.items() if k != "ref"} != expected.find("joint").attrib:
            raise ValueError(f"{label}: joint{i} does not match SDK-based MJCF")

        # J7's standalone ready pose co-rotates the link frame with hinge ref.
        offset = float(joint.get("ref", 0)) * np.fromstring(joint.get("axis"), sep=" ")
        zero = orientation(body) * Rotation.from_rotvec(-offset)
        np.testing.assert_allclose(zero.as_matrix(), orientation(expected).as_matrix(),
                                   rtol=0, atol=1e-10, err_msg=f"{label}: joint{i} zero")


def check_exports():
    canonical = ET.canonicalize(from_file=URDF, strip_text=True)
    if hashlib.sha256(canonical.encode()).hexdigest() != SDK_XML:
        raise ValueError("Shared URDF differs from SDK 76512ea")
    make(check=True)
    reference = ET.parse(MJCF)
    project = HERE.parent / "机械臂蛋糕裱花"
    j7 = project / "J7喷射罐仿真"
    files = [p for folder in (project / "标准版", j7) for p in folder.rglob("*.xml")
             if not any(d.startswith(".") or d == "node_modules" for d in p.relative_to(folder).parts)]
    for path in files:
        check_station(reference, path.read_bytes(), path.relative_to(project))
    print(f"Checked {len(files)} derived XML files")
    for archive in j7.glob("J7喷射罐-独立仿真工程.zip"):
        with ZipFile(archive) as z:
            members = {p.relative_to(project).as_posix(): p for p in files if j7 in p.parents}
            if set(members) != {n for n in z.namelist() if n.endswith(".xml")}:
                raise ValueError(f"{archive}: station list differs from working tree")
            for member, path in members.items():
                if z.read(member) != path.read_bytes():
                    raise ValueError(f"{archive}: stale {member}")
            print(f"Checked {len(members)} XML files inside {archive.name}")


def compare_files(upstream):
    source = ET.parse(upstream)
    files = set()
    for mesh in source.iter("mesh"):
        src = upstream.parent / mesh.attrib["filename"]
        dest = URDF.parent / "meshes" / src.name
        if src.read_bytes() != dest.read_bytes():
            raise ValueError(f"SDK mesh mismatch: {src.name}")
        mesh.set("filename", f"meshes/{src.name}")
        files.add(src.name)

    def normalized(doc):
        return ET.canonicalize(ET.tostring(doc.getroot()), strip_text=True)

    if normalized(source) != normalized(ET.parse(URDF)) or len(files) != 32:
        raise ValueError("RS SDK data differ after resolving the mesh paths")


def compare_sdk(sdk):
    import pinocchio as pin

    folder = Path(sdk).resolve() / "urdf/RS/urdf"
    full = folder / "ReBot_Arm_RS.urdf"
    compare_files(full)
    bare = pin.buildModelFromUrdf(str(folder / "ReBot_Arm_RS_6axis.urdf"))
    gripper = pin.buildModelFromUrdf(str(full))
    sys.path.insert(0, str(HERE.parent / "机械臂蛋糕裱花/标准版"))
    try:
        from 油纸六轴 import PaperSetup

        arm, loaded, plan = PaperSetup(
            count=1, length_mm=43.0, outer_mm=11.0, lift_mm=60.0,
            vmax=12.0, payload_g=None, assumed_g=120.0,
        ).build()
    finally:
        sys.path.pop(0)

    names = tuple(f"joint{i}" for i in range(1, 7))
    if (tuple(bare.names)[1:] != names or arm.nq != 6 or arm.nu != 6
            or tuple(arm.joint(i).name for i in range(6)) != names):
        raise ValueError("Expected a bare RS arm with only J1-J6")
    tip = bare.getFrameId("nozzle_tcp")
    if tip == bare.nframes:
        raise ValueError("The SDK RS6 model must include the fixed nozzle_tcp frame")
    np.testing.assert_array_equal(
        arm.jnt_range, np.c_[bare.lowerPositionLimit, bare.upperPositionLimit]
    )
    np.testing.assert_allclose(
        pin.computeTotalMass(gripper) - pin.computeTotalMass(bare), .8004, atol=1e-12, rtol=0
    )
    rng = np.random.default_rng(601)
    # These are algebraic samples, never a motion or a statement of clearance.
    poses = np.vstack([
        np.zeros(6), np.deg2rad([-7.129, .164, .266, .690, -2.232, -11.353]),
        plan.q, rng.uniform(*arm.jnt_range.T, size=(512, 6)),
    ])
    sd = bare.createData()
    md = mj.MjData(arm)
    # Match shell_path's estimated tool COM, halfway from link6 to the tip.
    # The tool's inertia tensor is irrelevant to static gravity.
    tool = bare.copy()
    mounting = bare.frames[tip]
    tool.appendBodyToJoint(mounting.parentJoint, pin.Inertia(
        .120, .5 * mounting.placement.translation, np.zeros((3, 3))), pin.SE3.Identity())
    tool_data = tool.createData()
    loaded_data = mj.MjData(loaded)
    mass = np.empty((6, 6))
    error = []
    for q in poses:
        pin.framesForwardKinematics(bare, sd, q)
        tcp = sd.oMf[tip]
        md.qpos[:] = q
        mj.mj_forward(arm, md)
        nozzle = md.site("nozzle")
        gravity = pin.computeGeneralizedGravity(bare, sd, q).copy()
        loaded_data.qpos[:] = q
        mj.mj_forward(loaded, loaded_data)
        tool_gravity = pin.computeGeneralizedGravity(tool, tool_data, q)
        mj.mj_fullM(arm, md, mass)
        # MuJoCo includes the simulated rotor inertia, which URDF does not specify.
        rigid = mass - np.diag(arm.dof_armature)
        error.append((
            np.linalg.norm(nozzle.xpos - tcp.translation),
            np.max(abs(nozzle.xmat.reshape(3, 3) - tcp.rotation)),
            np.max(abs(md.qfrc_bias - gravity)),
            np.max(abs(np.triu(rigid - pin.crba(bare, sd, q)))),
            np.max(abs(loaded_data.qfrc_bias - tool_gravity)),
        ))
    peaks = np.max(error, axis=0)
    print(f"RS6 SDK / MuJoCo | {len(poses)} poses including {len(plan.q)} shell knots")
    print(f"max TCP {peaks[0]*1e3:.6g} mm | rotation {peaks[1]:.6g} | "
          f"gravity {peaks[2]:.6g} Nm | rigid mass matrix {peaks[3]:.6g} kg m^2")
    print(f"120 g midpoint load | max gravity error {peaks[4]:.6g} Nm")
    if not np.all(peaks < [1e-8, 1e-8, 1e-10, 1e-7, 1e-9]):
        raise ValueError("RS6 SDK mismatch in TCP, gravity or inertia")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", type=Path, help="rebot-control-python with local RS6 nozzle URDF")
    args = parser.parse_args()
    check_exports()
    if args.sdk:
        compare_sdk(args.sdk)
