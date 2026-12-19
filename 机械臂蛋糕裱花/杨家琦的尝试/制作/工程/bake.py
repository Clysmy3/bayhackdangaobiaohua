"""Bake the camera, B601 link transforms, moving hose and the five changing fluted shells.
Run after the head of stage.py, instead of drawing individual stills.
"""
import bpy,math,os,json,time
from pathlib import Path
import numpy as np
from mathutils import Matrix
from mathutils import Vector
W=Path(os.environ["W"])
s=bpy.context.scene
s.name='同一笔 · B601-RS 五枚贝壳'
s.frame_start=1;s.frame_end=len(route['frames']);s.render.fps=24
s.frame_preview_start=1;s.frame_preview_end=s.frame_end
s.render.resolution_x=2048;s.render.resolution_y=1152
s.render.filepath='//renders/B601-'
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
s.cycles.samples=58;s.cycles.use_denoising=True
s.render.film_transparent=True
s.unit_settings.system='METRIC';s.unit_settings.length_unit='MILLIMETERS'
s['用途']='B601-RS 影片分镜与裱花手法演示。无任何设备控制。'
s['说明']='01 对应正片 00:08:10，第 39 帧开始制作第一枚。'
s['模型']='B601-RS · 6 axis · 6 tooth open star'
s['工作尺寸']='直径 150 mm · 象牙白蛋糕 · 弧线半径 56 mm'
s['团队']='D17 莫比乌斯队'
# Camera exactly matches the framing of the product insert, including the crop.
cam.name='01   厨房全景 · 60 mm'
orbit(-83.,17.,1.114,.142,-.267,.018,54.,60.)
s.camera=cam
cam.data.dof.use_dof=True
camera0=cam
# A steeper alternate angle with the same timing.
extra=bpy.data.objects.new('02   俯视蛋糕',bpy.data.cameras.new('Top'))
s.collection.objects.link(extra)
extra.data.type='ORTHO';extra.data.ortho_scale=.397
extra.location=(cx,cy,1.13);extra.rotation_euler=(0,0,0)
extra.data.clip_start=.002
detail=bpy.data.objects.new('03   花嘴细节',bpy.data.cameras.new('Detail'))
s.collection.objects.link(detail);cam=detail
orbit(-91.,30.,.220,.025,0.,.012,64.,84.)
cam.data.clip_start=.001
cam=camera0
bpy.context.view_layer.update()
intro=[(1,'确认构图'),(15,'接近'),(30,'落嘴'),(39,'第一枚'),(99,'第二枚'),(159,'第三枚'),(219,'第四枚'),(266,'转腕'),(286,'第五枚'),(354,'收尖'),(375,'离开')]
for t,name in intro:s.timeline_markers.new(name,frame=t)
armkeys=list(arm)
for k,a in arm.items():
 a.name='B601 / '+k
 a.rotation_mode='QUATERNION'
 a.empty_display_size=.016
 a.empty_display_type='PLAIN_AXES'
for o in [cake,pump,bloom,adapter,tip]:o.empty_display_size=.015
tip.name='六齿花嘴 · 末端';tip.rotation_mode='QUATERNION'
adapter.name='花嘴夹具';hose.name='软管';pump.name='供料机构'
cake.name='象牙白蛋糕 · 150 mm';bloom.name='淡玫瑰粉 · 五枚贝壳'
floor.name='台面接影'
for f,d in enumerate(route['frames'],start=1):
 for name,o in list(arm.items())+[('tool',tip)]:
  mat=Matrix(d['tool'] if name=='tool' else d['frames'][name])
  q=mat.to_quaternion()
  if o.rotation_quaternion.dot(q)<0:q.negate()
  o.location=mat.to_translation()
  o.rotation_quaternion=q
  o.keyframe_insert(data_path='location',frame=f)
  o.keyframe_insert(data_path='rotation_quaternion',frame=f)
 update_hose(d['tool'])
 for pt in hose.data.splines[0].points:
  pt.keyframe_insert(data_path='co',frame=f)
 if not f%120:print('Baked',f,flush=True)
for k in range(5):
 # Retain the full original cross-section, using every second longitudinal station.
 m=arc.geo(k,.010)[::2,::2];count=m.shape[0];az=m.shape[1]
 verts=np.broadcast_to(np.asarray(arc.tool(k,0)[0]),m.shape).reshape(-1,3)*.001
 obj0=mesh('贝壳 %02d'%(k+1),verts.tolist(),faces(count,az),butter,(0,0,0),bloom,True)
 obj0.data.name='奶油形变 %02d'%(k+1)
 key0=obj0.shape_key_add(name='待挤出')
 duration=47 if k<4 else 68
 start=(k*60 if k<4 else 247)+39
 end=round(duration*1.075)
 for j in range(1,end+1):
  geom=arc.geo(k,j/duration)[::2,::2]*.001
  key=obj0.shape_key_add(name='动作 %03d'%(j+start),from_mix=False)
  key.data.foreach_set('co',geom.astype('f').ravel())
  f=start+j
  for tick,v in [(-1,0.),(0,1.),(1,0.)]:
   if j==end and tick==1:continue
   key.value=v;key.keyframe_insert(data_path='value',frame=f+tick)
 mod=obj0.modifiers.new('细纹平滑','SUBSURF')
 mod.levels=0;mod.render_levels=1
 print('Shell',k+1,end,flush=True)
def select_collection(name,nodes):
 c=bpy.data.collections.new(name);s.collection.children.link(c)
 for a in nodes:
  if not a:continue
  for im in [a]+list(a.children_recursive):
   if im.name not in c.objects:c.objects.link(im)
   if im.name in s.collection.objects:s.collection.objects.unlink(im)
 return c
select_collection('01 · 机械臂',arm.values())
select_collection('02 · 六齿花嘴与供料',[tip,hose,pump])
select_collection('03 · 瓷盘、蛋糕与花边',[cake])
select_collection('04 · 镜头与灯光',[a for a in list(s.objects) if a.type in {'LIGHT','CAMERA'}])
select_collection('05 · 桌面阴影',[floor])
# Pack the kitchen image in the blend file. No path to private resources is needed.
bg=bpy.data.images.load(str(W/'kitchen.png'));bg.name='窗光与浅木桌面';bg.pack();bg.filepath='//kitchen.png'
nt=bpy.data.node_groups.new("窗边 · 厨房合成",'CompositorNodeTree');s.compositing_node_group=nt
nt.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
out=nt.nodes.new('NodeGroupOutput');out.location=(475,80)
over=nt.nodes.new('CompositorNodeAlphaOver');over.location=(128,80)
lay0=nt.nodes.new('CompositorNodeRLayers');lay0.location=(-270,-148)
frame=nt.nodes.new('CompositorNodeImage');frame.location=(-270,179);frame.image=bg
nt.links.new(frame.outputs['Image'],over.inputs['Background']);nt.links.new(lay0.outputs['Image'],over.inputs['Foreground'])
nt.links.new(over.outputs['Image'],out.inputs[0])
text=bpy.data.texts.new('从这里开始.txt')
text.write('同一笔    D17 莫比乌斯队\n\n这是裱花全景的可编辑动画。\n按空格播放，1 至 375 帧，24 fps。\n帧 39、99、159、219、286 为五枚贝壳的起始位置。\n布局使用实体模式，按 F12 可查看渲染与合成。\n第二、第三台摄像机分别供俯拍和近看花嘴，切角度时可在合成中关闭厨房底图。\n\n关节已烘焙，花形为关键帧几何示意，不能用来控制真机。\n')
for screen in bpy.data.screens:
 for area in screen.areas:
  if area.type=='VIEW_3D':
   space=area.spaces.active;space.region_3d.view_perspective='CAMERA';space.region_3d.view_camera_zoom=2.5
   space.overlay.show_overlays=False;space.shading.type='SOLID';space.shading.color_type='MATERIAL'
   space.shading.show_cavity=True;space.shading.cavity_type='WORLD'
for ma in bpy.data.materials:
 if ma.use_nodes and (bs:=ma.node_tree.nodes.get('Principled BSDF')):
  ma.diffuse_color=bs.inputs['Base Color'].default_value
butter.diffuse_color=(.87,.28,.38,1)
cream.diffuse_color=(1,.88,.75,1)
bpy.ops.object.select_all(action='DESELECT')
s.frame_set(246)
bpy.context.view_layer.objects.active=tip
s.render.use_persistent_data=False
bpy.ops.wm.save_as_mainfile(filepath=str(W/'product.blend'),compress=True)
print("BLEND SAVED",len(s.objects),flush=True)
