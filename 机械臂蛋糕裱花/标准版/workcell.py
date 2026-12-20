"""MuJoCo scene for the standard single-tip cake station, SI units.

No real device drivers are imported. Coordinates come from the same tool
definition as the film. The holder is rigidly mounted, not friction-grasped.
"""
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
import mujoco as mj
from scipy.spatial.transform import Rotation

from 成形 import die
from 手法 import CENTER, R_MOUNT, TO_GRIP

ASSET = Path(__file__).resolve().parents[2] / 'B601-RS/model'
GRIP = .016  # each slide, m
# Housing dimensions are provisional. The cake top is at 17 mm + 60 mm.
CAKE_R = .075
TRAY_R = .100
TRAY_H = .017
PINK = '.78 .13 .24 1'
GOLD = '.87 .58 .23 1'
STEEL = '.66 .71 .74 1'
IVORY = '.98 .88 .76 1'
PLUM = '.23 .068 .122 1'


def fmt(a):
    return ' '.join(f'{x:.13g}' for x in np.ravel(a))


def quat(r):
    return fmt(np.roll(Rotation.from_matrix(r).as_quat(), 1))


def xml_for_station(center=CENTER, mass=.16, meshdir=None, q0=None):
    """Create the MJCF in memory. Untouched source model stays usable separately."""
    root = ET.parse(ASSET / '00_arm_rs_asm_v3.xml').getroot()
    if root.get('model') != 'D17 B601-RS SDK':
        raise ValueError('请使用 B601-RS/build_mjcf.py 从 SDK 模型重建工位')
    root.set('model', 'D17 / B601-RS / star tip')
    root.find('compiler').set('meshdir', str(meshdir or (ASSET/'meshes').resolve()))
    root.find('statistic').attrib.update(center='.245 0 .156', extent='.855')
    root.find('visual/global').attrib.update(azimuth='134', elevation='-22',
                                             offwidth='1600', offheight='900')
    add = ET.SubElement
    add(root.find('visual'),'headlight',ambient='.31 .31 .33',diffuse='.47 .47 .46',specular='.20 .20 .20')
    add(root.find('visual'),'map',znear='.002',zfar='8',shadowscale='1.0')
    add(root.find('visual'),'quality',shadowsize='4096',numslices='96',offsamples='4')
    add(root.find('asset'),'texture',type='skybox',builtin='gradient',rgb1='.11 .18 .22',rgb2='.4 .49 .53',
        width='256',height='1536')
    world = root.find('worldbody')
    world.find('light').attrib.update(pos='.6 -.53 1.25',dir='-.2 .3 -1',diffuse='.51 .46 .38',
                                      specular='.25 .25 .25',cutoff='45')
    add(world,'light',pos='.19 .44 .91',dir='0 -.5 -1',diffuse='.26 .27 .3',specular='.1 .1 .1',
        castshadow='false')
    cx, cy, top = center
    tool = add(root.find(".//body[@name='gripper_end']"), 'body', name='pastry_tool',
               pos=fmt(-R_MOUNT.T @ TO_GRIP), quat=quat(R_MOUNT.T))
    # Placeholder uniform cylinder inertia, centred 80 mm from the outlet.
    r, length = .017, .149
    ixx = mass*(3*r*r+length*length)/12
    add(tool, 'inertial', pos='0 0 .080', mass=fmt(mass),
        diaginertia=fmt([ixx, ixx, mass*r*r/2]))
    add(tool, 'site', name='nozzle', pos='0 0 0', size='.0006', rgba='0 0 0 0')
    # The origin of tcp stays on the hand. Only the new nozzle site is planned.
    root.find(".//site[@name='tcp']").set('rgba','0 0 0 0')
    def part(parent, name, kind, pos, size, color, collision=0, **more):
        kw = dict(type=kind, name=name, pos=fmt(pos), rgba=color,
                  contype=str(collision), conaffinity=str(3-collision if collision else 0))
        if size: kw['size']=fmt(size)
        return add(parent,'geom',**kw,**more)

    # Worktop plus a fixed board and blank cake. Contact with the tool or
    # the arm is a failed simulation. Arm self checks use the original STLs
    # in 检查.py, not MuJoCo's convex hulls.
    part(world,'table','box',[.28,0,-.024],[.55,.59,.024],'.55 .48 .42 1',1)
    part(world,'tray','cylinder',[cx,cy,TRAY_H/2],[TRAY_R,TRAY_H/2],PLUM,1)
    part(world,'trim','cylinder',[cx,cy,.013],[.1004,.0009],GOLD)
    part(world,'cake','cylinder',[cx,cy,(TRAY_H+top)/2],[CAKE_R,(top-TRAY_H)/2],IVORY,1)
    part(world,'pump','box',[.207,.305,.023],[.069,.1125,.023],PLUM,1)
    part(world,'pump_top','box',[.207,.305,.301],[.053,.036,.0235],PLUM,1)
    part(world,'pump_barrel','cylinder',[.207,.305,.147],[.026,.0575],PINK,1)
    part(world,'pump_piston','cylinder',[.207,.305,.239],[.008,.051],STEEL,1)
    for s in (-1,1):
        part(world,f'pump_post_{s}','cylinder',[.207+.037*s,.305,.174],[.005,.129],STEEL,1)
    # Only moving vs fixed contacts, so a rigid hand attachment does not
    # collide with itself. Exclude the base resting on the worktop.
    for b in world.iter('body'):
        if b.get('name')=='base_link': continue
        for g in b.findall("geom[@group='1']"):
            g.attrib.update(contype='2', conaffinity='1')
    part(tool,'barrel','cylinder',[0,0,.064],[.0119,.033],IVORY,2)
    for k,(z,h,r,c) in enumerate([(.031,.002,.0128,GOLD),(.039,.0045,.0135,PLUM),
                                    (.078,.006,.0133,PINK),(.085,.0015,.0131,GOLD)]):
        part(tool,f'collar_{k}','cylinder',[0,0,z],[r,h],c,2)
    for name,z,size,c,kind in [
            ('bracket',.025,[.023,.016,.029],PINK,'box'),
            ('stop',.057,[.023,.020,.003],PLUM,'box'),
            ('connector',.070,[.011,.011],STEEL,'cylinder')]:
        pos=np.array([0,0,.097])+R_MOUNT@np.array([0,0,z])
        part(tool,name,kind,pos,size,c,2,quat=quat(R_MOUNT))
    # An explicit non-convex visual mesh. MuJoCo uses its convex hull for
    # physical contact; the additional steel clearance metric uses all vertices.
    rings=die()
    rows,n,_=rings.shape
    triangles=[]
    for k in range(rows-1):
        for j in range(n):
            a=k*n+j
            b=k*n+(j+1)%n
            triangles.extend([[a,b,b+n],[a,b+n,a+n]])
    verts=np.vstack((rings.reshape(-1,3),[[0,0,.001],[0,0,.033]]))
    for j in range(n):
        b=(j+1)%n
        triangles.extend([[j,rows*n,b],[(rows-1)*n+j,(rows-1)*n+b,rows*n+1]])
    add(root.find('asset'),'mesh',name='star_6',vertex=fmt(verts),face=fmt(triangles))
    part(tool,'open_star','mesh',[0,0,0],None,STEEL,2,mesh='star_6')
    for s in [-1,1]:
        add(tool,'geom',name=f'index_{s}',type='capsule',size='.0005',rgba=PINK,
            fromto=fmt([0,s*.0076,.009,0,s*.0118,.033]),contype='0',conaffinity='0')
    # Never expose the generic home key at this station: with the extended
    # nozzle that key would put a tooth almost on the cake.
    root.remove(root.find('keyframe'))
    if q0 is not None:
        add(add(root,'keyframe'),'key',name='ready',qpos=fmt(q0))
    ET.indent(root)
    return ET.tostring(root, encoding='unicode')+'\n'


def model_for_station(center=CENTER, mass=.16):
    return mj.MjModel.from_xml_string(xml_for_station(center,mass))
