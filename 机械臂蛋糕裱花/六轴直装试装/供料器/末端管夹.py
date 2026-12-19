"""Three static views of the optional second Q/R pair. Uses unmodified J6-V3.1 STL."""
from pathlib import Path
import os,sys
project=Path(__file__).resolve().parent
sys.path.insert(0,str(project/'模型参考'))
from 工棚 import *
bpy.ops.wm.read_factory_settings(use_empty=True)
orig=bpy.context.scene
V=project.parent/'V3';A=project/'模型参考'
tt=Matrix(json.loads((V/'参考/尺寸.json').read_text())['T'])
matlib=mats()
f=next((V/'打印').glob('J6-V3.1*stl'))
def partscene(i,title,offQ,offR,addhose,camdir,width,mid):
 s=studio(title,mid,camdir,width,1.17,'d6d5d2',None,None)
 c=col(s,'01   /   支架与接头')
 par=root(c,'J6 · 原支架');par.matrix_local=tt.inverted()
 stl(c,'J6-V3.1 · 原件',f,matlib['teal'],par,(0,0,9),.10)
 stl(c,'花嘴 · 参考',V/'参考/按原6.5口深示意的花嘴.stl',matlib['steel'],None,(0,0,-5.7))
 stl(c,'限深垫圈 · 示意',next((V/'打印').glob('限深垫圈5.7*.stl')),matlib['amber'],None,(0,0,27.3))
 if addhose:stl(c,'软管 · 12 × 14',project.parent/'V2/参考/PVC.stl',matlib['tube'])
 t=Matrix.Rotation(math.pi/2,4,'Z')@(Matrix.Translation(vec((84.5,14.2,75.5)))@Matrix.Rotation(math.pi/2,4,'Y')).inverted()
 for k,off in [('Q',offQ),('R',offR)]:
  if off==None:continue
  ob=stl(c,k+'   /   '+('榫片' if k=='Q'else'槽片'),A/(k+'.stl'),matlib['gold'if k=='Q'else'plum'],bevel=.05)
  ob.matrix_local=Matrix.Translation(vec(off))@t
  ob['零件']=k
 s.view_settings.exposure=-.70
 s['说明']='使用已打印的 V3.1。R 在靠支架侧，Q 在开放侧，管夹长边横跨支架。仅作试装。'
 return s
out={}
for k,title,q,r,h,v,w,m in [
 ('29','01   /   先放 R',None,(-1.5,0,7.8),False,(.45,-1,.40),79,(-11,0,60)),
 ('30','02   /   套管后从外侧靠上 Q',(15,0,0),(-1.5,0,7.8),True,(.45,-1,.4),88,(-6,0,60)),
 ('31','03   /   R 向根部滑合',(0,0,0),(0,0,0),True,(.45,-1,.40),79,(-11,0,60)),
 ('32','04   /   沿软管看长边方向',(0,0,0),(0,0,0),True,(.01,-.01,1),76,(-9,0,60))]:
 out[k]=partscene(k,title,q,r,h,v,w,m)
bpy.data.scenes.remove(orig)
for sc in bpy.data.scenes:sc.unit_settings.length_unit='MILLIMETERS'
save(out['31'],project/'06-可选-J6侧打印管夹.blend')
if os.environ.get('RENDER'):
 for k,s in out.items():render(s,project/'看图'/(k+'-wrist.png'))
