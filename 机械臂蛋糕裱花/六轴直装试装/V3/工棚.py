"""Blender helpers: inputs in mm. Save meter-based .blend, dimensions shown as mm."""
import os,bpy,math,json
import numpy as np
from pathlib import Path
from mathutils import Matrix,Vector
D=Path(__file__).resolve().parent
def vec(x):return Vector(x)*.001
def col(s,name):
 c=bpy.data.collections.new(name);s.collection.children.link(c);return c
def setscene(s):
 bpy.context.window.scene=s
 bpy.context.view_layer.update()
def cam(s,mid,direction,w,ar=1.4,lens=None):
 o=s.camera;g=o.data;g.sensor_fit='HORIZONTAL';g.sensor_width=36.
 g.type='PERSP' if lens else 'ORTHO';g.ortho_scale=w*.001
 if lens:g.lens=lens
 d=Vector(direction).normalized()
 o.location=vec(mid)+d*w*.001*(lens/36. if lens else 2.3)
 o.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
 g.clip_start=.0001;g.clip_end=30;g.dof.use_dof=False
 s['center']=vec(mid)[:];s['width']=w*.001
 s.render.resolution_x=int(os.environ.get('W','1900'));s.render.resolution_y=round(s.render.resolution_x/ar)
 s.render.resolution_percentage=100
def light(c,mid,v,power,x,y,t):
 g=bpy.data.lights.new('Softbox','AREA');g.energy=power;g.shape='RECTANGLE';g.size=x*.001;g.size_y=y*.001;g.color=t
 o=bpy.data.objects.new('柔光',g);c.objects.link(o);o.location=vec(mid)+vec(v);o.rotation_euler=(-Vector(v)).to_track_quat('-Z','Y').to_euler()
def studio(n,mid,v,w,ar=1.42,bg='fbf9f4',base=None,lens=None):
 s=bpy.data.scenes.new(n)
 s.unit_settings.system='METRIC';s.unit_settings.length_unit='MILLIMETERS'
 s.render.engine='CYCLES';s.cycles.samples=24;s.cycles.use_denoising=True
 s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
 s.view_settings.exposure=-.45
 s.world=bpy.data.worlds.new(n);s.world.use_nodes=True
 b=next(q for q in s.world.node_tree.nodes if q.type=='BACKGROUND')
 b.inputs[0].default_value=(.86,.92,1.,1);b.inputs[1].default_value=.51
 c=col(s,'90   /   摄影棚')
 g=bpy.data.cameras.new('Inspection');o=bpy.data.objects.new(n,g);c.objects.link(o);s.camera=o
 cam(s,mid,v,w,ar,lens)
 light(c,mid,(-235,-248,385),5.9,324,405,(1.,.925,.84))
 light(c,mid,(300,-140,190),3.35,145,385,(.81,.94,1.))
 light(c,mid,(55,215,307),5.4,270,178,(1.,.94,.81))
 light(c,mid,(-148,-290,-112),1.06,208,290,(1.,.91,.89))
 # Place an unlit background behind the object when there is no worktop.
 if base is not None:
  mesh=bpy.data.meshes.new('worktop');mesh.from_pydata([(x,y,base*.001) for x,y in [(-6,-6),(6,-6),(6,6),(-6,6)]],[],[(0,1,2,3)]);mesh.update()
  floor=bpy.data.objects.new('台面',mesh);c.objects.link(floor);mesh.materials.append(mat('台面',bg));floor.hide_set(True) if bpy.context.scene==s else None
 else:
  s.render.film_transparent=True
 setscene(s)
 return s
def mat(n,h,m=0,r=.33):
 if n in bpy.data.materials:return bpy.data.materials[n]
 a=bpy.data.materials.new(n);a.use_nodes=True;a.diffuse_color=tuple((int(h[i:i+2],16)/255.)**2.2 for i in (0,2,4))+(1.,)
 b=next(nd for nd in a.node_tree.nodes if nd.type=='BSDF_PRINCIPLED')
 b.inputs['Base Color'].default_value=a.diffuse_color;b.inputs['Metallic'].default_value=m;b.inputs['Roughness'].default_value=r
 return a
def mats():
 return dict(teal=mat('碧绿','048c86'),ice=mat('孔雀蓝','2e6173'),steel=mat('不锈钢','b3c2cd',.83,.26),ivory=mat('象牙','fff2da'),pink=mat('莓果','db6271'),tube=mat('管','ee94a1'),gold=mat('蜂蜜','eea033',.38),rubber=mat('密封','352b36'),plum=mat('李子','74324b'),ink=mat('玄青','243649'),mint=mat('薄荷','96ddc8'),light=mat('瓷白','fefff8'),amber=mat('橙黄','ff803c'),lilac=mat('藕粉','ffbea9'))
def root(c,n,xyz=(0,0,0),r=(0,0,0),par=None):
 o=bpy.data.objects.new(n,None);c.objects.link(o);o.empty_display_size=.006
 o.parent=par;o.location=vec(xyz);o.rotation_euler=[math.radians(q) for q in r];return o
def geom(c,n,vs,fs,ma,parent=None,pos=(0,0,0),bevel=0.,angle=28):
 g=bpy.data.meshes.new(n);g.from_pydata((np.array(vs)*.001).tolist(),[],np.asarray(fs).tolist());g.update()
 g.materials.append(ma);g.set_sharp_from_angle(angle=math.radians(angle));g.polygons.foreach_set('use_smooth',[True]*len(fs))
 o=bpy.data.objects.new(n,g);c.objects.link(o);o.parent=parent;o.location=vec(pos)
 if bevel:
  m=o.modifiers.new('光线倒角 · 仅外观','BEVEL');m.width=bevel*.001;m.segments=3;m.harden_normals=True;m.angle_limit=math.radians(40)
  o.modifiers.new('面法线','WEIGHTED_NORMAL')
 return o
def stl(c,n,file,ma,par=None,pos=(0,0,0),bevel=0.,scale=1):
 arr=np.fromfile(file,offset=84,dtype='3f4,(3,3)f4,u2')['f1'].reshape(-1,3)
 v,f=np.unique(arr,axis=0,return_inverse=True)
 return geom(c,n,v*scale,f.reshape(-1,3),ma,par,pos,bevel)
def save(s,f):
 setscene(s)
 for screen in bpy.data.screens:
  for a in screen.areas:
   if a.type!='VIEW_3D':continue
   v=a.spaces.active;v.overlay.show_overlays=False;v.shading.type='SOLID';v.shading.color_type='MATERIAL'
   v.shading.show_cavity=True;v.shading.cavity_type='BOTH';v.shading.show_specular_highlight=True;v.clip_start=.0001;v.clip_end=35;v.lens=50
   v.region_3d.view_location=s['center'];v.region_3d.view_distance=s['width']*.83;v.region_3d.view_rotation=s.camera.rotation_euler.to_quaternion();v.region_3d.view_perspective='ORTHO'
 bpy.context.preferences.filepaths.save_version=0
 bpy.ops.wm.save_as_mainfile(filepath=str(f),compress=True)
def render(s,path):
 path=Path(path);setscene(s)
 p=bpy.context.preferences.addons['cycles'].preferences
 try:
  p.compute_device_type='OPTIX';p.refresh_devices()
  for d in p.devices:d.use=d.type=='OPTIX'
  if any(d.use for d in p.devices):s.cycles.device='GPU';s.cycles.denoiser='OPTIX'
 except Exception as err: print('Blender device',err)
 s.render.engine='CYCLES';s.cycles.samples=int(os.getenv('SAMPLES','24'));s.cycles.use_denoising=True;s.cycles.max_bounces=6
 s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA' if s.render.film_transparent else 'RGB'
 s.render.filepath=str(path);bpy.ops.render.render(write_still=True)
