"""Static J6-V3.1 inspection views. Reuses the actual V3.1 print geometry."""
from pathlib import Path
import sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from 装配 import *
bpy.ops.wm.read_factory_settings(use_empty=True)
prev=bpy.context.scene
V=P.parent/'V3';mm=mats()
def scene(title,offq,offr,tube,axis,width,mid):
 s=studio(title,mid,axis,width,1.24,'d3d8db',None)
 c=col(s,'01   /   V3.1 与套管')
 stl(c,'J6 · 双加强筋',ART/'wrist.stl',mm['teal'])
 stl(c,'花嘴 · 参考',V/'参考/按原6.5口深示意的花嘴.stl',mm['steel'],None,(0,0,-5.7))
 stl(c,'限深垫圈 · 仅举例',next((V/'打印').glob('限深垫圈5.7*.stl')),mm['amber'],None,(0,0,27.3))
 if tube:stl(c,'硅胶管 · 12 × 16',ART/'tube16.stl',mm['tube'])
 for k,off in [('Q',offq),('R',offr)]:
  if off is None:continue
  o=stl(c,k+' · '+labels[k],ART/('wrist_'+k+'.stl'),mm[colors[k]],pos=off)
  o['末端管夹']=k;o['展开平移_mm']=list(off)
 s.view_settings.exposure=-.67;s['说明']='支架保持原 V3.1。R 在靠支架侧，Q 在开放侧。尺寸为名义值。'
 return s
views={}
for k,title,q,r,h,v,w,m in [
 ('26','01   /   预放 R',None,(-1.5,0,7.8),False,(.45,-1,.40),79,(-11,0,60)),
 ('27','02   /   管到根部后再放 Q',(15,0,0),(-1.5,0,7.8),True,(.45,-1,.4),88,(-6,0,60)),
 ('28','03   /   R 向花嘴滑合',(0,0,0),(0,0,0),True,(.45,-1,.40),79,(-11,0,60)),
 ('29','04   /   沿软管看长边方向',(0,0,0),(0,0,0),True,(.01,-.01,1),76,(-9,0,60))]:
 views[k]=scene(title,q,r,h,v,w,m)
bpy.data.scenes.remove(prev)
for s in views.values():s.unit_settings.length_unit='MILLIMETERS'
save(views['28'],P/'05-J6与16外径管夹.blend')
if os.environ.get('RENDER'):
 for k,s in views.items():render(s,P/'图片'/(k+'-wrist.png'))
