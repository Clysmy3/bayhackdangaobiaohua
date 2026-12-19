"""Run in Blender 5.3 with the previous .blend loaded. Saves a standalone V2."""
import bpy,os,json,math
from pathlib import Path
from mathutils import Vector,Matrix
import numpy as np
D=Path(__file__).parent.resolve()
S=bpy.context.scene
S.name='03  /  B601-RS + M7'
S.frame_set(1)
bpy.context.preferences.filepaths.save_version=0
cfg=json.loads((D/'参考/尺寸.json').read_text())
delta=(cfg['tip']-33)/1000
def find(pre):
    return next(o for o in S.objects if o.name.startswith(pre))
def coll(s,name):
    c=bpy.data.collections.new(name);s.collection.children.link(c);return c
def mat(name,hex,metal=0):
    m=bpy.data.materials.new(name);m.use_nodes=True
    m.diffuse_color=tuple((int(hex[i:i+2],16)/255)**2.2 for i in (0,2,4))+(1,)
    b=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED');b.inputs['Base Color'].default_value=m.diffuse_color
    b.inputs['Metallic'].default_value=metal;b.inputs['Roughness'].default_value=.33
    return m
def stl(c,name,file,m,par=None,xyz=(0,0,0)):
    import struct
    arr=np.fromfile(D/(file+'.stl'),offset=84,dtype='3f4,(3,3)f4,u2')['f1'].reshape(-1,3)
    v,f=np.unique(arr,axis=0,return_inverse=True)
    g=bpy.data.meshes.new(name);g.from_pydata((v*.001).tolist(),[],f.reshape(-1,3).tolist());g.update()
    o=bpy.data.objects.new(name,g);c.objects.link(o);o.data.materials.append(m)
    o.parent=par;o.location=xyz
    return o
teal=mat('一体打印件','07918a')
steel=mat('金属花嘴','bcc5d0',.74)
clamp=mat('卡箍','f5ad36',.45)
pvc=mat('PVC 12 × 14','e78696')
graphite=mat('钢制螺钉','54616e',.42)
ink=mat('背景','203441')
mount=cfg['T']
def joint(c,par):
    o=bpy.data.objects.new('TCP / 出口中心',None);c.objects.link(o);o.parent=par
    o.matrix_local=Matrix(mount);o.empty_display_size=.006
    return o
def body(c,par):
    return stl(c,'J6 | 一体打印件 • Ø9.5 贯通','零件/J6一体支架-mm',teal,par,(0,0,.009))
def end(c,t):
    objs=[]
    for n,file,m,x in [('01 | 六齿口 Ø8 · 锥肩 Ø20','金属花嘴',steel,0),('02 | 套入 25 mm','PVC',pvc,delta),('03 | 13–19 卡箍示意','卡箍',clamp,delta)]:
        objs.append(stl(c,n,'参考/'+file,m,t,(0,0,x)))
    return objs
# Remove every original fitting, keeping only the original flange screws.
w=S.objects['link6'];old=find('TCP')
for o in list(old.children_recursive):bpy.data.objects.remove(o,do_unlink=True)
bpy.data.objects.remove(old,do_unlink=True)
bpy.data.objects.remove(find('J6 | 开窗'),do_unlink=True)
c=next(c for c in S.collection.children if c.name.startswith('02'))
c.name='02  /  单件打印与接口'
br=body(c,w);t=joint(c,w);end(c,t)
for o in list(S.objects):
    if o.name.startswith('贝壳 '):bpy.data.objects.remove(o,do_unlink=True)
# Model a hose slipped over a second 12 mm nipple on the table.
pump=find('桌面供料站')
for o in list(pump.children):
    if o.type=='CURVE' and len(o.data.splines[0].points)==2:bpy.data.objects.remove(o,do_unlink=True)
hose=find('软管');g=hose.data
g.animation_data_clear();g.bevel_depth=.007;g.materials.clear();g.materials.append(pvc)
# Trim the pump spigot start, with its local z pointing outwards.
c=coll(S,'04b  /  供料端接口示意')
p0=bpy.data.objects.new('M7 outlet',None);c.objects.link(p0);p0.parent=pump
p0.location=(0,.035,.053);p0.rotation_euler.x=math.pi/2;p0.empty_display_size=.005
stl(c,'泵端管套','参考/PVC',pvc,p0)
stl(c,'泵端卡箍','参考/卡箍',clamp,p0)
stl(c,'泵端接嘴','试配/D-插管端',steel,p0,(0,0,.054))
# Constant arc length guide. Its two endpoints touch the sleeve meshes.
pts=g.splines[0].bezier_points
from mathutils.geometry import interpolate_bezier
def guide(j,p,h,i=None):
    b=pts[j];b.handle_left_type=b.handle_right_type='FREE';b.co=p;b.handle_left=p-h;b.handle_right=p+h
    if i:
        for v in ('co','handle_left','handle_right'):b.keyframe_insert(data_path=v,frame=i)
bpy.context.view_layer.update()
guide(0,p0.matrix_world@Vector((0,0,.094)),p0.matrix_world.to_3x3()@Vector((0,0,.064)))
actual=[]
for i in range(1,251):
    S.frame_set(i)
    tm=t.matrix_world
    stop=tm@Vector((0,0,.094+delta))
    guide(3,stop,tm.to_3x3()@Vector((0,0,-.064)),i)
    guide(2,Vector((.612,.043,.278))+(stop-Vector((.51,.0,.19)))*.39,Vector((-.064,-.035,0)),i)
    lo,hi=.609,.84
    for step in range(17):
        mid=(lo+hi)/2
        guide(1,Vector((mid,.159,.16)),Vector((0,0,.108)))
        length=0.
        for a,b in zip(pts,pts[1:]):
            cc=interpolate_bezier(a.co,a.handle_right,b.handle_left,b.co,90)
            length+=sum((v-u).length for u,v in zip(cc,cc[1:]))
        if length<.592:lo=mid
        else:hi=mid
    guide(1,Vector((mid,.159,.16)),Vector((0,0,.108)),i)
    actual.append(length+.078)
print('PVC total mm',min(actual)*1000,max(actual)*1000)
assert max(abs(a-.67) for a in actual)<.0001
S.frame_set(230)
# Additional static, scale-true inspection models. Use real rigid part transforms.
def scene(n):
    ss=bpy.data.scenes.new(n);ss.world=S.world
    ss.unit_settings.system='METRIC';ss.unit_settings.length_unit='MILLIMETERS'
    ss.render.engine='CYCLES';ss.cycles.samples=10;ss.cycles.use_denoising=True
    ss.render.resolution_x=1500;ss.render.resolution_y=1050;ss.render.resolution_percentage=100
    ss.view_settings.look='AgX - Medium High Contrast'
    return ss
def camera(ss,center,vec,width):
    c=coll(ss,'90  /  相机与照明')
    m=bpy.data.cameras.new('检查视角');m.type='ORTHO';m.ortho_scale=width;m.clip_start=.0002
    o=bpy.data.objects.new(ss.name,m);c.objects.link(o);o.location=Vector(center)+Vector(vec)
    o.rotation_euler=(-Vector(vec)).to_track_quat('-Z','Y').to_euler()
    ss.camera=o
    for v,e in [((.25,-.31,.37),4),((-.19,-.21,.16),1.7),((.03,.24,.24),4)]:
        a=bpy.data.lights.new('柔光','AREA');a.energy=e;a.size=.29
        l=bpy.data.objects.new('柔光',a);c.objects.link(l);l.location=Vector(center)+Vector(v)
        l.rotation_euler=(-Vector(v)).to_track_quat('-Z','Y').to_euler()
    ss['center']=list(center);ss['width']=width
def line(c,name,p,q,r,m):
    g=bpy.data.curves.new(name,'CURVE');g.dimensions='3D';g.bevel_depth=r;g.bevel_resolution=3;g.use_fill_caps=True
    ll=g.splines.new('POLY');ll.points.add(1)
    for b,a in zip(ll.points,[p,q]):b.co=(*a,1)
    o=bpy.data.objects.new(name,g);c.objects.link(o);g.materials.append(m);return o
def base(s):
    c=coll(s,'01  /  打印件 · 单一实体')
    b=body(c,None)
    b.matrix_world=Matrix(mount).inverted()@Matrix.Translation((0,0,.009))
    return b
A=scene('01  /  J6 一体件与花嘴')
base(A)
c=coll(A,'02  /  购买件 · 单独隐藏')
end(c,None)
c=coll(A,'03  /  原机法兰')
flange=find('link6 | B601-RS')
f=flange.copy();c.objects.link(f);f.parent=None;f.matrix_world=Matrix(mount).inverted()
for x in (-.013435,.013435):
    for y in (-.013435,.013435):
        line(c,'螺钉轴线示意',f.matrix_world@Vector((x,y,.007)),f.matrix_world@Vector((x,y,.018)),.0015,graphite)
        line(c,'螺钉头示意',f.matrix_world@Vector((x,y,.017)),f.matrix_world@Vector((x,y,.020)),.0029,graphite)
camera(A,(-.060,0,.092),(.165,-.49,.098),.347)
B=scene('02  /  接头分解与剖面')
for j,nam in enumerate(('装配','分解','轴向剖开')):
    c=coll(B,'0%d  /  '%(j+1)+nam)
    x=(j-1)*.049
    for k,(n,matl) in enumerate([('接头',teal),('花嘴',steel),('软管',pvc),('卡箍',clamp)]):
        y=0
        adj=[0,-.017,.032,.037][k] if j==1 else 0
        path='剖面'+n if j==2 else ['接头局部','金属花嘴','PVC','卡箍'][k]
        stl(c,nam+' / '+n,'参考/'+path,matl,None,(x,y,adj))
camera(B,(0,0,.054),(.015,-.39,.039),.225)
F=scene('04  /  法兰孔与试配件')
c=coll(F,'01  /  五枚样件')
for x,y,file in [(-.04,-.027,'A-1.814-公牙'),(0,-.027,'B-1.50-公牙'),(.04,-.027,'C-2.00-公牙'),(.035,.022,'D-插管端'),(-.018,.022,'E-法兰孔位')]:
    stl(c,file,'试配/'+file,teal,None,(x,y,0))
camera(F,(0,0,.004),(.025,-.21,.32),.171)
S['center']=[.306,.098,.212];S['width']=.97
# Put the whole assembly next to two inspection files. Each opens framed for orbit.
for sc in [S,F,A,B]:
    bpy.context.window.scene=sc
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type!='VIEW_3D':continue
            v=area.spaces.active;v.overlay.show_overlays=False
            v.shading.type='SOLID';v.shading.color_type='MATERIAL'
            v.shading.show_cavity=True;v.shading.cavity_type='BOTH';v.shading.show_specular_highlight=True
            v.clip_start=.0001;v.clip_end=20;v.lens=50
            v.region_3d.view_location=sc['center'];v.region_3d.view_distance=sc['width']*.79
            v.region_3d.view_rotation=sc.camera.rotation_euler.to_quaternion()
            v.region_3d.view_perspective='ORTHO'
    if sc==F:continue
    bpy.ops.wm.save_as_mainfile(filepath=str(D/('V2-'+{S:'整臂',A:'末端装配',B:'接头细节'}[sc]+'.blend')),compress=True)
