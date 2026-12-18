"""Rebuild the offline project MJCF from the bundled Seeed RS URDF."""
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parent / "model"

def fmt(v):
    return ' '.join(str(round(float(x), 7)) if abs(float(x))>5e-8 else '0' for x in v)

def make():
    src = ET.parse(ROOT / 'B601-RS.urdf')
    doc = ET.Element('mujoco', model='D17 B601-RS')
    add = ET.SubElement
    add(doc, 'compiler', angle='radian', meshdir='meshes')
    add(doc, 'option', timestep='0.001', integrator='implicitfast')
    add(doc, 'statistic', center='0.18 0 0.19', extent='0.96')
    add(add(doc,'visual'),'global',azimuth='116',elevation='-21')
    asset = add(doc, 'asset')
    for p in sorted((ROOT / 'meshes').glob('*.STL')):
        add(asset, 'mesh', name=p.stem, file=p.name)
    world = add(doc, 'worldbody')
    add(world, 'light', pos='0.2 -0.4 1.5', dir='0 0.2 -1')
    chain = {}
    joints = {j.find('child').get('link'): j for j in src.findall('joint')}
    motors = add(doc, 'actuator')
    for link in src.findall('link'):
        name = link.get('name')
        j = joints.get(name)
        if j is None:
            ob = add(world,'body',name=name,pos='0 0 0')
        else:
            origin = j.find('origin')
            quat = Rotation.from_euler('xyz', np.fromstring(origin.get('rpy'),sep=' ')).as_quat()
            ob = add(chain[j.find('parent').get('link')], 'body',name=name,
                     pos=fmt(origin.get('xyz').split()),quat=fmt(np.roll(quat,1)))
            if j.get('type') != 'fixed':
                arm = j.get('type') == 'revolute'
                sign = -1 if arm else 1  # project convention, not motor polarity
                axis = sign*np.fromstring(j.find('axis').get('xyz'),sep=' ')
                key = j.get('name')
                lo,hi = sorted(sign*float(j.find('limit').get(k)) for k in ('lower','upper'))
                if key == 'joint4':lo,hi = -1.57,1.57
                add(ob, 'joint', name=key, type='hinge' if arm else 'slide',
                    axis=fmt(axis), range=fmt([lo,hi]), limited='true',
                    damping='0.24' if arm else '2', armature='0.006' if arm else '0.02')
                cap = float(j.find('limit').get('effort')) if arm else 12.
                add(motors,'motor',name=key+'_sim',joint=key,ctrlrange=fmt([-cap,cap]))
        chain[name] = ob
        inert = link.find('inertial')
        add(ob,'inertial',pos=fmt(inert.find('origin').get('xyz').split()),
            mass=inert.find('mass').get('value'),
            fullinertia=' '.join(inert.find('inertia').get(k) for k in 'ixx iyy izz ixy ixz iyz'.split()))
        for g in link.findall('visual'):
            part = Path(g.find('geometry/mesh').get('filename')).stem
            rgb = ('0.2 0.13 0.2' if 'motor' in part or 'black' in part or part=='base_link'
                   else '0.82 0.21 0.33' if 'green' in part else '0.91 0.87 0.79')
            add(ob,'geom',type='mesh',mesh=part,group='1',contype='0',conaffinity='0',
                rgba=rgb+' 1',pos='0 0 0')
        for g in link.findall('collision'):
            part = Path(g.find('geometry/mesh').get('filename')).stem
            # This demo studies free-space tracking. Contact checking uses FCL.
            add(ob,'geom',type='mesh',mesh=part,group='3',rgba='0 0 0 0',
                contype='0',conaffinity='0',pos='0 0 0')
    add(chain['gripper_end'],'site',name='tcp',size='.003',rgba='.9 .1 .3 1')
    add(add(doc,'equality'),'joint',joint1='joint_left',joint2='joint_right',polycoef='0 1 0 0 0')
    add(add(doc,'keyframe'),'key',name='home',qpos='0 1.5 .52 .85 0 0 .016 .016')
    ET.indent(doc)
    (ROOT/'00_arm_rs_asm_v3.xml').write_text(ET.tostring(doc, encoding='unicode')+'\n',encoding='utf-8')

if __name__ == '__main__':
    make()
