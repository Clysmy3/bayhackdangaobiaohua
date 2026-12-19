import sys,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent.resolve()))
from 工棚 import *
bpy.ops.wm.read_factory_settings(use_empty=True)
orig=bpy.context.scene
m=mats();A=D.parent/'V2';shim=D/'打印/限深垫圈5.7-配11.2长牙.stl';arm=next((D/'打印').glob('J6-V3.1*.stl'))
cfg=json.loads((D/'参考/尺寸.json').read_text())
def assembly(s,c,as_built=True):
 # Put flange to the left and tip to the right. 
 a=root(c,'J6 中心',r=(180,90,180))
 stl(c,'01  /  双筋一体支架',arm,m['teal'],a,(0,0,9),.21)
 if not as_built:return
 stl(c,'02  /  J6 原机法兰',D.parents[2]/'B601-RS/model/meshes/link6.STL',m['ivory'],a,scale=1000)
 t=root(c,'03  /  V2 TCP 基准',par=a);t.matrix_local=Matrix(cfg['T'])
 stl(c,'04  /  金属花嘴 · 加垫时外移 5.7',D/'参考/按原6.5口深示意的花嘴.stl',m['steel'],t,(0,0,-5.7))
 stl(c,'05  /  可拆限深垫圈',shim,m['amber'],t,(0,0,27.3),.12)
 for f,k in [('PVC','tube'),('卡箍','gold')]:stl(c,'06  /  '+f,A/('参考/'+f+'.stl'),m[k],t)
s=studio('01  /  装上 J6 · 试配',(88,0,46),(.40,-1,-.35),315,1.46)
assembly(s,col(s,'01   /   V3.1 长牙与限深圈'))
u=studio('02  /  仅打印件',(88,0,43),(.62,-1,-.39),292,1.42);assembly(u,col(u,'01   /   V3.1 单件'),False)
v=studio('03  /  花嘴 · 加长牙 · 垫圈',(0,0,36),(.49,-1,.21),149,1.0)
c=col(v,'01   /   接口分解')
stl(c,'螺纹 1.90 × 11.20',D/'参考/长牙接头.stl',m['teal'],bevel=.15)
stl(c,'限深 5.70',shim,m['amber'],None,(0,0,12.7),.09)
stl(c,'六齿花嘴',D/'参考/按原6.5口深示意的花嘴.stl',m['steel'],None,(0,0,-29))
for f,k,dist in [('PVC','tube',34),('卡箍','gold',36)]:stl(c,f,A/('参考/'+f+'.stl'),m[k],None,(0,0,dist))
cam(v,(0,0,49),(.45,-1,.25),126,.712)
bpy.data.scenes.remove(orig)
save(s,D/'V3.1-双筋支架与接头.blend')
if os.environ.get('RENDER'):
 d=D/'看图'
 render(s,d/'01-末端装配.png')
 cam(u,(26,0,4),(1,-.53,-.81),113,1.29,94);render(u,d/'02-双面加强筋.png')
 render(v,d/'03-花嘴分解.png')
 cam(u,(158,0,81),(.48,-1,-.33),105,1.17,91);render(u,d/'04-螺纹.png')
