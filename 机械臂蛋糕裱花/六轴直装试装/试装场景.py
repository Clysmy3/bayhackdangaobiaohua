"""Blender 5.3 builder. Self-contained animation after saving. No device calls."""
import sys,os,math,bpy,json,random
from math import sin,cos,pi,sqrt
from mathutils import Matrix,Vector
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
HERE=Path(__file__).resolve().parent
STD=HERE.parent/'标准版'
ASSET=HERE.parents[1]/'B601-RS/model'
sys.path.insert(0,str(STD))
from 手法 import EVENTS,CENTER,soft
from 成形 import Icing,faces
frames=json.loads((HERE/'动作.json').read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.name='D17 · J6 direct / M7 dispenser'
s.unit_settings.system='METRIC';s.unit_settings.length_unit='MILLIMETERS'
s.render.engine='CYCLES'
s.render.fps=24;s.frame_start=1;s.frame_end=len(frames)
s.render.resolution_x=1680;s.render.resolution_y=1050;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG'
s.cycles.samples=16;s.cycles.max_bounces=5;s.cycles.use_denoising=True
s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
s.world=bpy.data.worlds.new('Studio');s.world.use_nodes=True
s.world.node_tree.nodes['Background'].inputs[0].default_value=(.86,.91,1,1)
s.world.node_tree.nodes['Background'].inputs[1].default_value=.48
def group(n):
    global C
    C=bpy.data.collections.new(n);s.collection.children.link(C)
def move(o):
    for c in list(o.users_collection):c.objects.unlink(o)
    C.objects.link(o)
# Copy only the generic material, basic solid and lighting helper definitions.
lib=(STD/'场景.py').read_text()
exec(lib[lib.index('def color('):lib.index('cream=texture')].replace('s.collection.objects.link(o)','C.objects.link(o)'))
def stl(name,file,m,par,mm=False):
    bpy.ops.wm.stl_import(filepath=str(file))
    o=bpy.context.object;move(o);o.name=name;o.parent=par
    if mm:o.data.transform(Matrix.Scale(.001,4))
    o.data.materials.append(m)
    return o
def label(o,n):
    o.name=n;return o
def pivot(name,loc=(0,0,0),par=None):
    a=node(loc,par);a.name=name;a.empty_display_size=.014;return a
def place(o,m):
    o.rotation_mode='QUATERNION';o.location=m.translation;o.rotation_quaternion=m.to_quaternion()
def axis(o,prop,i):
    o.keyframe_insert(data_path=prop,frame=i)
def key(o,i):
    axis(o,'location',i);axis(o,'rotation_quaternion',i)
def cam(name,pos,dest,width):
    g=bpy.data.cameras.new(name);g.type='ORTHO';g.ortho_scale=width;g.clip_start=.001
    a=obj(name,g,pos);a.rotation_euler=(Vector(dest)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    return a
cyan=rgb('J6 | Seaglass','008985',.31)
aqua=rgb('J6 | Lining','9de0cf',.35)
brass=rgb('M7 | Saffron','f5ab43',.3,.47)
rubber=rgb('Gaskets','2f2634',.41)
pink=rgb('Berry cream','e8607b',.46)
cherry=rgb('Food hose','d97a89',.45)
snow=rgb('Chantilly','fff1db',.49)
group('01   B601-RS  /  J1 – J6')
arm={};axes=[]
doc=ET.parse(ASSET/'00_arm_rs_asm_v3.xml')
parent=None
for b in doc.iter('body'):
    n=b.get('name')
    if n=='gripper_end':break
    mount=pivot(n+' | socket',par=parent)
    mount.location=list(map(float,b.get('pos').split()))
    mount.rotation_mode='QUATERNION';mount.rotation_quaternion=list(map(float,b.get('quat','1 0 0 0').split()))
    parent=arm[n]=pivot(n,par=mount)
    if n!='base_link':
        axes.append((parent,float(b.find('joint').get('axis').split()[-1])))
        parent.rotation_mode='XYZ'
    for g in b.findall('geom'):
        if g.get('group')!='1':continue
        part=g.get('mesh')
        ma=berry if 'green' in part else plum if ('black' in part or 'motor' in part or part=='base_link') else milk
        stl(part+' | B601-RS',ASSET/'meshes'/(part+'.STL'),ma,parent)
group('02   J6  /  直装支架与六齿嘴')
w=arm['link6']
br=stl('J6 | 开窗延长臂 + 开缝抱箍 · 概念件',HERE/'J6支架-概念件-mm.stl',cyan,w,True)
bev=br.modifiers.new('Edge light','BEVEL');bev.width=.00045;bev.segments=3
br.modifiers.new('Surface','WEIGHTED_NORMAL')
for x in (-.013435,.013435):
    for y in (-.013435,.013435):
        tube((x,y,.0184),.003,.0028,steel,w)
        tube((x,y,.01982),.0015,.0002,rubber,w,6)
def pose_at(r,i):
    for (a,d),q in zip(axes,r['q']):
        a.rotation_euler.z=d*q
        if i:axis(a,'rotation_euler',i)
pose_at(frames[0],0);bpy.context.view_layer.update()
tip=pivot('TCP | 1M 出口中心',par=w)
place(tip,w.matrix_world.inverted()@Matrix(frames[0]['tool']))
stl('1M | 六齿星形嘴',HERE/'六齿嘴-mm.stl',steel,tip,True)
tube((0,0,.065),.0119,.064,ceramic,tip)
for z,r,h,m in [(33,13,4,gold),(40,14,10,plum),(46,13,2,brass),(52,12.7,3,aqua),(83,13.1,5,plum),(87,13,2,gold),(94,12.3,9,cyan),(101,9,7,steel),(106,8,5,plum)]:
    tube((0,0,z/1000),r/1000,h/1000,m,tip)
for y,r,h,ma in [(-.0105,.0033,.003,steel),(.0103,.0035,.003,brass),(0,.0015,.021,steel)]:
    a=tube((.0217,y,.067),r,h,ma,tip,6 if y>0 else 36);a.rotation_euler.x=pi/2
group('03   M7  /  桌面丝杆与料筒')
pump=pivot('桌面供料站',(.51,.32,0));pump.rotation_euler.z=.49
box((0,0,.012),(.164,.14,.024),plum,.01,pump)
box((0,0,.026),(.16,.136,.011),milk,.005,pump)
for x in (-.05,.05):
    tube((x,0,.175),.0045,.293,steel,pump)
    for z in (.043,.291):
        tube((x,0,z),.009,.023,plum,pump)
box((0,0,.295),(.123,.076,.013),plum,.005,pump)
box((0,0,.302),(.122,.075,.003),brass,.001,pump)
# The CAD mesh outputs along local +X, transformed to -Z above the lead screw.
m7=stl('M7 | motor_7.STL · 移至机架',ASSET/'meshes/motor_7.STL',plum,pump)
m7.rotation_euler.y=pi/2;m7.location.z=.201
tube((0,0,.305),.03,.004,brass,pump)
tube((0,0,.360),.022,.002,plum,pump)
txt('M7',(0,-.0384,.295),.010,milk,pump,pi/2)
txt('D17   /   FEED',(0,-.0703,.012),.009,milk,pump,pi/2)
screw=pivot('M7 | 联轴器与旋转丝杆',par=pump)
tube((0,0,.279),.013,.021,steel,screw)
for z in (.273,.284):ring((0,0,z),.013,.001,plum,screw)
box((0,-.0132,.279),(.004,.001,.018),berry,.0004,screw)
tube((0,0,.24),.004,.065,steel,screw)
path([(.004*cos(t),.004*sin(t),.208+t*.008/(2*pi)) for t in np.linspace(0,15.5*pi,450)],.00077,brass,screw)
car=pivot('M7 | 防转横梁与活塞',par=pump)
box((0,0,.243),(.117,.026,.013),cyan,.004,car)
tube((0,0,.242),.011,.023,brass,car)
for x in [-.05,.05]:
    tube((x,0,.243),.008,.022,steel,car)
for x in [-.014,.014]:
    tube((x,0,.213),.003,.052,steel,car)
tube((0,0,.188),.021,.009,cyan,car)
tube((0,0,.170),.006,.031,steel,car)
tube((0,0,.153),.0205,.011,plum,car)
ring((0,0,.149),.0206,.001,brass,car)
# Partly open barrel, with an inspection slot for the floating piston.
tube((0,0,.067),.025,.017,milk,pump)
tube((0,0,.054),.016,.014,plum,pump)
for x in (-.05,.05):
    box((x*.71,0,.068),(.037,.026,.012),milk,.003,pump)
    box((x*.71,0,.164),(.037,.026,.012),milk,.003,pump)
for z in (.076,.164):lathe((0,0,z),[(.0216,-.004),(.024,-.004),(.024,.004),(.0216,.004),(.0216,-.004)],milk,pump)
vs=[(r*cos(t),r*sin(t),z) for t in np.linspace(-.56,pi+.56,80) for r,z in ((.022,.079),(.023,.079),(.023,.161),(.022,.161))]
mesh('观察窗 | 剖视料筒',vs,[(4*j+k,4*j+(k+1)%4,4*j+4+(k+1)%4,4*j+4+k) for j in range(79) for k in range(4)],ceramic,par=pump,sm=True)
fill=pivot('料面随活塞运动',(0,0,.075),pump)
tube((0,0,.03625),.021,.0725,pink,fill)
for i in range(11):box((-.011,-.0184,.085+.005*i),(.007 if i%2 else .013,.002,.00085),milk,0,pump)
tube((-.049,-.043,.035),.010,.008,berry,pump)
box((.020,-.043,.032),(.064,.026,.003),oxide,.003,pump)
txt('S  /  07',(.02,-.043,.034),.011,aqua,pump)
rod((0,0,.053),(0,-.045,.053),.008,steel,pump)
rod((0,-.039,.053),(0,-.049,.053),.009,plum,pump)
group('04   软管  /  走线示意')
bpy.context.view_layer.update()
conn=pump.matrix_world@Vector((0,-.049,.053))
g=bpy.data.curves.new('Tube','CURVE');g.dimensions='3D';g.bevel_depth=.0055;g.bevel_resolution=4;g.resolution_u=24
line=g.splines.new('BEZIER');line.bezier_points.add(3)
hose=obj('软管 · 随动示意',g,(0,0,0),None);g.materials.append(cherry)
def guide(idx,p,h,i=None):
    b=line.bezier_points[idx];b.handle_left_type=b.handle_right_type='FREE'
    b.co=p;b.handle_left=p-h;b.handle_right=p+h
    if i:
        for v in ['co','handle_left','handle_right']:axis(b,v,i)
guide(0,conn,pump.matrix_world.to_3x3()@Vector((0,-.065,0)))
guide(1,Vector((.647,.159,.16)),Vector((0,0,.108)))
group('05   练习台  /  三枚贝壳')
cake=pivot('固定练习台',(.441,0,0))
tube((0,0,.006),.100,.012,plum,cake,120)
tube((0,0,.014),.098,.005,milk,cake,120)
ring((0,0,.015),.097,.0014,gold,cake)
tube((0,0,.04675),.075,.0605,snow,cake,160)
for z in (.020,.024,.028):ring((0,0,z),.075,.00065,rose,cake)
box((.265,.1,-.022),(1.08,.85,.044),rgb('Stone','e8dfd2'),.018)
box((0,0,-.077),(20,20,.065),rgb('Floor','b9c6c9'))
for i,r in enumerate(frames,1):
    pose_at(r,i)
    car.location.z=-r['travel']/1000;axis(car,'location',i)
    screw.rotation_euler.z=2*pi*r['travel']/8;axis(screw,'rotation_euler',i)
    fill.scale.z=1-r['travel']/72.5;axis(fill,'scale',i)
    tm=Matrix(r['tool']);end=tm@Vector((0,0,.106))
    crest=Vector((.611,.043,.278))+(end-Vector((.51,.0,.19)))*.39
    guide(2,crest,Vector((-.064,-.035,0)),i)
    guide(3,end,tm.to_3x3()@Vector((0,0,-.068)),i)
    # Keep the sample guide at constant length by varying the service loop.
    from mathutils.geometry import interpolate_bezier
    pts=line.bezier_points
    lo,hi=.614,.79
    for _ in range(15):
        mid=(lo+hi)/2
        guide(1,Vector((mid,.159,.16)),Vector((0,0,.108)))
        length=0.
        for b1,b2 in zip(pts,pts[1:]):
            seg=interpolate_bezier(b1.co,b1.handle_right,b2.handle_left,b2.co,90)
            length+=sum((v-u).length for u,v in zip(seg,seg[1:]))
        if length<.610:lo=mid
        else:hi=mid
    guide(1,Vector((mid,.159,.16)),Vector((0,0,.108)),i)
for k,e in enumerate(EVENTS[5:8]):
    ic=Icing(e)
    limit=len(ic.settled)
    # Absolute shape keys. Unformed rings collapse to the current outlet.
    def baking(f):
        vv=ic.geometry(f)
        if vv is None:return np.tile(ic.raw[0].mean(axis=0),(limit*96,1))
        return np.concatenate([vv,np.repeat(vv[-1:],limit-len(vv),axis=0)]).reshape(-1,3)
    o=mesh('贝壳 %02d'%(k+1),baking(e['a']).tolist(),faces(limit),pink,tuple(CENTER),sm=True)
    basis=o.shape_key_add(name='Start');ks=o.data.shape_keys;ks.use_relative=False
    for j in range(1,52):
        b=o.shape_key_add(name=str(j),from_mix=False)
        b.interpolation='KEY_LINEAR'
        b.data.foreach_set('co',baking(e['a']+j).astype('f').ravel())
    for j in (0,51):
        ks.eval_time=10*j;axis(ks,'eval_time',e['a']-350+j)
group('06   镜头与灯光')
lightarea((.42,-.48,1.18),(.30,.08,.12),19,.83,(1,.94,.84))
lightarea((.83,.58,.81),(.31,.04,.17),12,.55,(.90,.96,1))
lightarea((-.53,.12,.81),(.13,.06,.19),11,.6,(1,.85,.77))
overview=cam('A | 全貌',(1.13,-1.28,.777),(.306,.098,.212),.97)
wrist=cam('B | 六轴直装',(.717,-.761,.426),(.432,.002,.202),.504)
dispenser=cam('C | 第七电机',(.92,-.67,.492),(.51,.32,.202),.614)
detail=cam('D | 横梁与丝杆',(.99,-.67,.43),(.51,.32,.229),.309)
s.camera=overview
for n,f in [('接近',1),('挤出 1',36),('回退 1',80),('挤出 2',103),('回退 2',147),('挤出 3',170),('回退 3',214),('抬离',226)]:
    s.timeline_markers.new(n,frame=f)
for a in bpy.data.actions:
    for layer in a.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for c in bag.fcurves:
                    for p in c.keyframe_points:p.interpolation='LINEAR'
for m in bpy.data.materials:
    if m.use_nodes:
        p=m.node_tree.nodes.get('Principled BSDF')
        if p:m.diffuse_color=p.inputs['Base Color'].default_value
s.frame_set(230)
for screen in bpy.data.screens:
    for a in screen.areas:
        if a.type=='VIEW_3D':
            v=a.spaces.active;v.overlay.show_overlays=False;v.show_gizmo=True
            v.shading.color_type='MATERIAL';v.shading.show_cavity=True;v.shading.cavity_type='BOTH'
            v.clip_start=.001;v.region_3d.view_location=(.30,.09,.203)
            v.region_3d.view_rotation=overview.rotation_euler.to_quaternion()
            v.region_3d.view_distance=.95;v.region_3d.view_perspective='ORTHO'
bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=br
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(HERE/'B601-RS_六轴直装_M7供料.blend'),compress=True)
