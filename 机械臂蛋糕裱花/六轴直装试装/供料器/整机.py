"""Build a static inspection assembly in Blender, loaded over V2-整臂.blend.
Positions in mm except for native Blender transforms in metres. No hardware I/O.
"""
import bpy,sys,os,math
from pathlib import Path
project=Path(__file__).resolve().parent
sys.path.insert(0,str(project))
from 装配 import *
from mathutils.geometry import interpolate_bezier
s=bpy.context.scene
s.frame_set(124)
s.name='01   /   B601-RS   +   V3.1   +   M7'
for old in list(bpy.data.scenes):
 if old!=s:bpy.data.scenes.remove(old)
for c in list(s.collection.children):
 if c.name.startswith(('03 ','04b')):
  for o in list(c.objects):bpy.data.objects.remove(o,do_unlink=True)
  bpy.data.collections.remove(c)
for o in list(s.objects):
 if o.name.startswith(('J6 | 一体','01 | 六','Inox','Gaskets')) or (o.type=='CAMERA' and o!=s.camera):bpy.data.objects.remove(o,do_unlink=True)
for o in list(s.objects):
 matx=o.matrix_basis.copy()
 if o.animation_data:o.animation_data_clear()
 o.matrix_basis=matx
 if o.data and o.data.animation_data:o.data.animation_data_clear()
s.timeline_markers.clear()
s.frame_start=s.frame_end=1;s.frame_set(1)
v=P.parent/'V3'
c=next(c for c in s.collection.children if c.name.startswith('02'))
c.name='02   /   V3.1   双加强筋末端'
t=s.objects['TCP / 出口中心'];t.name='原 TCP · 花嘴基准'
t2=root(c,'此摆位出口 · 含 5.7 mm 垫圈',(0,0,-5.7),par=t)
mm=mats()
stl(c,'J6 | 1.90 × 11.20 双筋',next((v/'打印').glob('J6-V3.1*stl')),bpy.data.materials['一体打印件'],s.objects['link6'],(0,0,9),.22)
stl(c,'六齿口 Ø8 / Ø5',v/'参考/按原6.5口深示意的花嘴.stl',bpy.data.materials['金属花嘴'],t2)
stl(c,'限深圈 5.7 示例',next((v/'打印').glob('限深垫圈5.7*.stl')),mm['amber'],t,(0,0,27.3),.14)
for o in s.objects:
 if o.name.startswith(('02 | 套','03 | 13')):
  o.data.set_sharp_from_angle(angle=math.radians(26))
  for f in o.data.polygons:f.use_smooth=True
c=col(s,'03   /   桌面供料器')
p=root(c,'M7 · 供料器整体',(449,275,0),(0,0,-12))
make(s,'motor',p,external=True)
for o in s.objects:
 if o.name.startswith('软管   /'):o.data.materials[0]=bpy.data.materials['PVC 12 × 14']
o=next(o for o in s.objects if o.name.startswith('软管 ·'))
o.name='软管 670 mm · 走向示意';g=o.data;g.bevel_depth=.007;g.bevel_resolution=9;g.resolution_u=72
pts=g.splines[0].bezier_points
p0=p.matrix_world@vec((178.5,14.2,75.5))
p1=t.matrix_world@vec((0,0,94))
def knot(j,q,r):
 a=pts[j];a.handle_left_type=a.handle_right_type='FREE';a.co=q;a.handle_left=q-r;a.handle_right=q+r
knot(0,p0,p.matrix_world.to_3x3()@vec((58.16574549,0,0)))
knot(1,vec((746.14672305,172.38522885,179.68270816)),vec((1.2534561,-43.75615383,72.16714741)))
knot(2,vec((623.69812543,68.97036925,287.1474767)),vec((-63.34795643,-31.5877283,-8.10175566)))
knot(3,p1,t.matrix_world.to_3x3()@vec((0,0,-55.32707985)))
length=0
for a,b in zip(pts,pts[1:]):
 cc=interpolate_bezier(a.co,a.handle_right,b.handle_left,b.co,301)
 length+=sum((j-i).length for i,j in zip(cc,cc[1:]))
print('hose endpoints',p0,p1,'length mm',length*1000+78)
assert abs(length*1000+78-670)<.12
s['说明']='实物尺寸静态装配检查 · 含 5.7 垫圈。紧固件待实机确认，未表示 J6 法兰螺钉。'
print('adjusted tcp',t2.matrix_world.translation)
s['软管中心线长度_mm']=length*1000+78
s.frame_end=1
for o in s.objects:
 if o.type=='LIGHT':o.data.energy*=.79
 if o.name=='Stone':o.scale=(4.5,5.,1)
def paint(n,h):
 m=bpy.data.materials[n];b=next(d for d in m.node_tree.nodes if d.type=='BSDF_PRINCIPLED')
 b.inputs['Base Color'].default_value=tuple((int(h[i:i+2],16)/255.)**2.2 for i in (0,2,4))+(1.,)
paint('Stone','d7d6cf')
c=col(s,'07   /   柔光')
for v0,e,x,y,h in [((970,-150,340),3.35,150,620,(.88,.96,1)),((190,670,770),9.5,600,220,(1,.96,.81)),((185,-440,400),2.4,200,540,(1,.86,.82))]:
 m=(390,60,165);light(c,m,Vector(v0)-Vector(m),e,x,y,h)
# Seamless swept backdrop for checking assembly angles at low elevation.
vs=[];fs=[]
for j in range(66):
 a1=min(j,64)*math.pi/128
 for x in [-5,5]:vs.append((x,.57+.6*math.sin(a1),-.002+.6*(1-math.cos(a1)) if j<65 else 3.5))
 if j:fs.append([2*j-2,2*j-1,2*j+1,2*j])
mesh=bpy.data.meshes.new('Sweep');mesh.from_pydata(vs,[],fs);mesh.update()
mesh.materials.append(bpy.data.materials['Stone']);mesh.polygons.foreach_set('use_smooth',[True]*len(fs))
back=bpy.data.objects.new('背景',mesh);c.objects.link(back);back.hide_set(True)
s.view_settings.exposure=-.43;s.view_settings.look='AgX - Medium High Contrast'
for o in list(s.objects):
 if o.name in ('Stone','Floor'):o.hide_set(True)
cams=[
 ('10-整机与供料器',(330,74,199),(.66,-1,.389),1016,1.53,86),
 ('11-俯看走管',(335,88,126),(.11,-.65,1.5),970,1.56,None),
 ('12-末端与料筒',(475,93,151),(.87,-1,.57),630,1.44,87),
 ('13-双筋装机',(383,71,257),(.72,-1,-.34),175,1.31,95),
 ('14-供料站接管',(502,267,60),(.27,-1,.39),313,1.5,98),
 ('15-出料口',(494,-16,135),(.29,-1,-.20),160,1.24,104),
 ('16-正视装机',(359,76,197),(.22,-1,.32),1018,1.61,94),
 ('17-全貌',(327,109,196),(1.02,-1,.46),1036,1.55,78),
 ('18-接头',(453,-4,161),(.88,-1,.16),308,1.24,98)]
cam(s,*cams[0][1:])
bpy.ops.outliner.orphans_purge(do_recursive=True)
s.unit_settings.length_unit='MILLIMETERS'
save(s,P/'04-整机-B601-RS与供料器.blend')
if os.environ.get('RENDER'):
 for i in cams:
  if os.environ.get('VIEWS') and i[0][:2] not in os.environ['VIEWS'].split():continue
  cam(s,*i[1:]);render(s,P/'看图'/(i[0]+'.png'))
