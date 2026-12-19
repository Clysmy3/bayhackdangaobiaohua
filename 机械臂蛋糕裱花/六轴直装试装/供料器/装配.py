"""Blender inspection models. Uses exported mm meshes with the same rigid transforms as STL."""
from pathlib import Path
import os,sys,json,math
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P/'模型参考'))
from 工棚 import *
A=P/'模型参考';cfg=json.loads((A/'零件表.json').read_text())
names={k:i['title'].split('-打印')[0] for k,i in cfg['parts'].items()}
names.update({'M1':'原装 M7 定子后座','M2':'RS-00 第七电机','M3':'金属转接盘 · D 形轴','M4':'原装 1M16 齿轮','M5':'原装接线端子','软管':'Ø12 × 14 mm','卡箍':'卡箍装配空间参考'})
colors={k:i['color'] for k,i in cfg['parts'].items()}
colors.update(M1='ice',M2='plum',M3='steel',M4='gold',M5='ink',软管='tube',卡箍='gold')
folders=['01   底座','02   M7 原件','03   导槽与防护','04   料筒','05   齿条、活塞、唇圈','06   横销与防退键','07   手动替换','08   软管示意']
def group(k):
 if k.startswith('M'):return 1
 if k in ('软管','卡箍','Q','R'):return 7
 return next(i for i,g in enumerate(['A','','BC','E','FGHIJ','DK','LNPU']) if k in g)
def make(s,mode='motor',par=None,shift=0.,external=False):
 cs={};mm=mats()
 def cc(i):
  if i not in cs:cs[i]=col(s,('M7   /   ' if par else '')+folders[i])
  return cs[i]
 def part(k,off=(0,0,0),lock=None,cut=False):
  c=cc(group(k));i=k if lock is None else k+str(lock+1)
  name=i+'   /   '+names[k];file=A/(('cut' if cut else '')+k+'.stl')
  bevel={'A':.38,'B':.24,'C':.23,'D':.13,'K':.09,'F':.085,'I':.08,'E':.13,'N':.22,'P':.09}.get(k,0)
  o=stl(c,name,file,mm[colors[k]],par,bevel=bevel)
  tr=Matrix.Identity(4)
  if lock is not None:tr=Matrix(cfg['locks'][lock])
  tr=Matrix.Translation(off)@tr
  if k in ('F','G','H','I','J','U'):tr=Matrix.Translation((shift,0,0))@tr
  if k in ('M3','M4','P'):tr=Matrix.Rotation(-shift/8,4,'Z')@tr
  tr.translation*=.001;o.matrix_local=tr
  o['编号']=i;o['分组']=folders[group(k)];o['文件']=cfg['parts'].get(k,{}).get('file','原装件或参考')
  # Put the origin of each body on its own centre. Keep mesh scale and placement exact.
  center=(Vector(o.bound_box[0])+Vector(o.bound_box[6]))*.5
  if k in ('M2','M3','M4','P'):center.x=0;center.y=0
  o.data.transform(Matrix.Translation(-center));o.matrix_local=tr@Matrix.Translation(center)
  return o
 if mode in ('motor','hand','open','section','bare'):
  hand=mode=='hand';sec=mode=='section'
  if mode!='bare':
   part('A',cut=sec)
   part('B',cut=sec)
   if mode not in ('open','section'):part('N' if hand else 'C')
   for j in range(4):
    if mode=='open' and j<2 or sec:continue
    for n in 'DK':part(n,lock=j)
  if hand:
   for k in 'LP':part(k)
  else:
   for k in ['M1','M2','M3','M4','M5']:part(k)
  for k in 'EFGHIJ':part(k,cut=sec and k in 'EGHJ')
  if mode!='section':
   for k in ('Q','R','软管'):part(k)
 elif mode=='exploded':
  part('A')
  for k in ['M1','M2','M3','M4','M5']:part(k,(-89,-3,73 if k!='M4' else 89))
  part('B',(-28,10,98));part('C',(-28,10,162))
  part('F',(-18,-1,140))
  part('H',(23,0,140));part('J',(47,0,140));part('G',(88,0,140));part('I',(23,0,188))
  part('E',(97,0,55))
  part('Q',(137,-16,55));part('R',(137,23,55))
  for j in range(4):
   off=[(-88,-30,-42),(-88,-92,-76),(149,-106,-29),(152,-106,-29)][j]
   part('D',off,lock=j)
   part('K',(off[0],off[1],off[2]+14),lock=j)
 elif mode in ('seat','landing','seated'):
  part('A')
  if mode!='seat':
   for k in ('M1','M2','M3','M4','M5'):part(k,(0,0,104 if mode=='landing' else 0))
 elif mode=='drive':
  for k in ['M1','M2','M3','M4','M5']:part(k)
  part('F')
 elif mode=='piston':
  for k in 'FGHIJE':part(k,cut=k in 'HEGJ')
 elif mode=='pistongroup':
  for k,off in zip('FHIJG',[(-33,0,0),(0,0,0),(0,0,48),(23,0,0),(59,0,0)]):part(k,off)
 elif mode=='motorparts':
  for k,off in [('M1',(0,0,0)),('M5',(0,0,0)),('M2',(0,0,22)),('M3',(0,0,45)),('M4',(0,0,68))]:part(k,off)
 elif mode in ('thumb','thumbcut'):
  for k in 'UEGHIJQR':part(k,cut=mode=='thumbcut' and k in 'EGHJ')
  if mode=='thumb':part('软管')
 elif mode=='cuff':
  part('E');part('软管');part('Q',(0,-6,0));part('R',(8,7,0))
 elif mode=='pin':
  part('D');part('K',(0,0,14))
 elif mode=='manualexp':
  part('L');part('B',(0,0,12));part('N',(0,0,30));part('P',(0,0,103))
 bpy.context.view_layer.update()
def build():
 bpy.ops.wm.read_factory_settings(use_empty=True)
 orig=bpy.context.scene
 shots={
 'motor':('01   /   M7 齿条供料器',(47,4,51),(.50,-1,.52),306,1.56,'c3ccce',-.07,94),
 'exploded':('02   /   零件分解',(76,-17,130),(.25,-1,.37),534,1.45,'f2f0eb',None,None),
 'section':('03   /   轴向剖面 · 推进 14 mm',(49,7,57),(.13,-1,.26),282,1.65,'c3ccce',-.01,110),
 'open':('04   /   拆盖看啮合',(12,4,73),(.27,-.49,1.38),184,1.27,'c3ccce',-.01,95),
 'hand':('05   /   全打印手拧版',(47,2,56),(.58,-1,.56),311,1.56,'c3ccce',-.01,94),
 'pistongroup':('06   /   活塞分解',(87,14,91),(.68,-1,.38),232,1.58,'c3ccce',None,None),
 'motorparts':('07   /   M7 原机组件',(0,0,72),(.89,-1,.42),157,.87,'c3ccce',None,None),
 'piston':('08   /   密封槽剖开',(94,12,75),(.17,-1,.16),159,1.85,'c3ccce',None,None),
 'drive':('09   /   原装齿轮与打印齿条',(0,4,70),(.25,-.61,.81),124,1.24,'c3ccce',None,None),
 'cuff':('21   /   侧装管夹',(146,14,75.5),(.93,-1,.76),101,1.33,'c3ccce',None,None),
 'pin':('22   /   横销与防退键',(2,0,6),(.44,-1,.59),107,2.02,'c3ccce',None,None),
 'manualexp':('23   /   手动件替换',(0,0,106),(.74,-1,.35),169,.69,'c3ccce',None,None),
 'thumb':('24   /   赶时间 · 直推筒',(93,13,75),(.51,-1,.54),212,1.88,'c3ccce',None,91),
 'seat':('26   /   电机座顶视与避让孔',(45,5,46),(0,0,1),194,1.81,'c3ccce',None,None),
 'landing':('27   /   后座对准两侧槽口',(30,5,91),(.68,-1,.55),221,.94,'c3ccce',None,None),
 'seated':('28   /   M7 已落座',(33,6,54),(.55,-1,.94),220,1.33,'c3ccce',None,None),
 'thumbcut':('25   /   手推筒 · 轴向剖面',(88,13,75),(.23,-1,.36),198,2.02,'c3ccce',None,None)}
 objs={}
 for mode,params in shots.items():
  s=studio(*params);objs[mode]=s
  make(s,mode,shift=14 if mode=='section' else 0)
  s.view_settings.exposure=-.85 if mode in ('motor','section','hand','open') else -.66
  s['说明']='静态试装，尺寸为毫米。原配转子转接盘和齿轮分件。仅 J 是软料。'
  for o in s.objects:
   if o.name.startswith('台面'):o.hide_set(True)
 bpy.data.scenes.remove(orig)
 for sc in bpy.data.scenes:sc.unit_settings.length_unit='MILLIMETERS'
 save(objs['exploded'],P/'02-爆炸图.blend')
 save(objs['hand'],P/'03-全打印手拧版.blend')
 save(objs['thumb'],P/'05-直推备用.blend')
 save(objs['motor'],P/'01-供料器装配.blend')
 if os.environ.get('RENDER'):
  for k in os.environ.get('SHOTS',' '.join(shots)).split():
   s=objs[k];render(s,P/'看图'/(s.name[:2]+'-'+k+'.png'))
if __name__=='__main__':build()
