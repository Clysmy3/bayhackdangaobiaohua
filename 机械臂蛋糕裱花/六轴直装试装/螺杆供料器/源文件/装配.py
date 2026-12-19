"""D17 screw-feed bench prototype. Static inspection models, no motor or printer I/O."""
import sys,os,json,tempfile
from pathlib import Path
P=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(P/'源文件'))
from 工棚 import *
ART=Path(os.getenv('AUGER_ART',Path(tempfile.gettempdir())/'d17_auger_model'))
cfg=json.loads((P/'验证/零件表.json').read_text())
labels={k:v['title'] for k,v in cfg.items()}
colors={k:v['color'] for k,v in cfg.items()}
labels.update(M2='RobStride RS00',M3='原金属盘与短 D 轴',M4='原齿轮 · m1 Z16',M5='原端子',Tube='硅胶管 · 内 12 外 16 · 套接示意')
colors.update(M2='plum',M3='steel',M4='gold',M5='ink',Tube='tube')
bolts='V1 V2 V3 V4'
strips='Y11 Y12'
for i,k in enumerate(bolts.split()):
 labels[k]='原螺丝 · M3 × 11 举例 · 勿打印';colors[k]='steel'
for k in ('LeadL','LeadR','LeadD','LeadF','LeadB'):
 labels[k]='90° 出线 · 仅示意';colors[k]='ink'
for size in (1,2):
 for n in (1,2):
  key=f'Y{size}{n}';labels[key]=f'{size} mm 垫条 · '+('上排' if n==1 else '下排')
  colors[key]=colors[f'Y{size}']
for k in ('P','K'):
 for i,name in enumerate(['固定后盖','锁定电机座']):
  labels[k+str(i+1)]=name+' · '+('横销' if k=='P' else '插键')
  colors[k+str(i+1)]=colors[k]
colors['S']='gold'
groups={'底座':'A D','输送':'B S F J','料斗':'G U G5 U5 L N','电机与直套':'M2 M3 M4 M5 C C2','背板与垫条':'E Y11 Y12 Y21 Y22','原机螺丝参考':bolts,'出线示意':'LeadL LeadR LeadD LeadF LeadB','销与插键':'P1 K1 P2 K2','手轮':'H','套管':'Q R Tube','试样':'T1 T2'}
MG='M2 M3 M4 M5'
BASIC='A B D F S J P1 K1 L N'
SEAT='E '+strips+' '+bolts+' '
DRIVE=SEAT+'P2 K2 C '+MG
ARR='Q R Tube'
records={}
def make(s,mode='motor',par=None):
 cs={};mm=mats()
 def cc(k):
  i,name=next((n+1,key)for n,(key,vs)in enumerate(groups.items())if k in vs.split())
  if i not in cs:cs[i]=col(s,('供料器  ' if par else '')+('%02d   /   '%i)+name)
  return cs[i]
 def part(k,off=(0,0,0),cut=False):
  file=ART/(('half_'if cut else '')+k+'.stl')
  c=cc(k)
  name=k+'   ·   '+labels[k]+('  [剖]' if cut else '')
  if file not in records:
   o=stl(c,name,file,mm[colors[k]],par)
   center=(Vector(o.bound_box[0])+Vector(o.bound_box[6]))*.5
   if k in ('S','M2','M3','M4','C','H','B','F','Tube','T1','T2'):center.y=0;center.z=0
   o.data.transform(Matrix.Translation(-center))
   records[file]=(o.data,center)
  else:
   data,center=records[file];o=bpy.data.objects.new(name,data);c.objects.link(o);o.parent=par
  o.location=vec(off)+center
  tag=k[0] if k[0] in 'PK' else k[:2] if k.startswith('Y') else k
  o['编号']=k;o['名称']=labels[k];o['剖开']=cut
  o['源文件']=cfg[tag]['file'] if tag in cfg else ('参考软管' if k=='Tube' else '原厂参考/'+k+'.stl')
  if k.startswith(('V','Lead')):o['源文件']='原有螺丝或线缆示意，非打印件'
  o['展开平移_mm']=list(off)
  return o
 def batch(keys,off=(0,0,0),cut=''):
  for k in keys.split():part(k,off,k in cut.split())
 if mode in ('motor','large','hand','handbig','open','section','bare','manualcut'):
  hand=mode.startswith('hand') or mode=='manualcut'
  big=mode in ('large','handbig')
  section=mode in ('section','manualcut')
  base=BASIC if not section else 'A B D F S J'
  drive='H' if hand else DRIVE
  if mode=='open':drive=SEAT+'C '+MG
  if mode=='section':drive='E C '+MG
  if mode=='bare':drive='C '+MG;base='S J F B'
  keys=[base,drive]
  if mode!='bare':
   keys+=['G5 U5' if big else 'G U' if mode!='open' else 'G']
   if not hand and not section and mode!='open':keys+=[ARR]
  batch(' '.join(keys),cut='B F J A D E C G U H' if section or mode=='bare' else '')
 elif mode=='exploded':
  # Parts of the original drive stay together and are shown at their real spacing.
  batch(MG,(-122,0,47));part('E',(-122,0,-55))
  batch(strips,(-88,0,145));batch(bolts,(-127,0,145))
  part('C',(-91,0,47));part('F',(-71,0,47));part('J',(-71,0,100))
  part('S',(-14,0,47));part('B',(157,0,47));part('A',(-71,0,-47));part('D',(157,0,-47))
  part('G',(157,0,100));part('U',(157,0,135));part('L',(191,-64,95));part('N',(191,-64,112))
  part('Q',(206,-25,47));part('R',(206,26,47));part('Tube',(248,0,47))
  for j,v in enumerate([(-66,-76,-43),(-24,-76,-27)],1):
   part('P'+str(j),v);part('K'+str(j),(v[0],v[1],v[2]+19))
 elif mode=='fit':
  batch(MG,(-26,0,0));part('C');part('T2',(26,0,0));part('T1',(74,0,0))
 elif mode=='bearing':
  part('F',(-26,0,0));part('J',(-26,0,44));part('S',(2,0,0))
 elif mode=='bearingcut':
  part('F',cut=True);part('J');part('S')
 elif mode=='socket':
  batch(MG,(-21,0,0));part('C');part('S',(27,0,0))
 elif mode=='socketcut':
  batch(MG);part('C',cut=True);part('S');part('F',cut=True)
 elif mode=='saddle':
  batch('S B F J D',(0,0,62));part('A');part('P1',(0,-65,0));part('K1',(0,-65,17))
 elif mode=='shoe':
  batch('A B D F S J P1 K1 H');part('G',(50,0,0));part('U',(50,0,20));part('L',(0,-60,0));part('N',(0,-60,18))
 elif mode=='clamp':
  part('B');part('Tube');part('Q',(0,-13,0));part('R',(9,12,0))
 elif mode=='seat':
  part('E');batch(MG,(31,0,0));batch(strips,(-16,0,0));batch(bolts,(-42,0,0))
 elif mode=='lock':
  batch('A B D F S J P1 K1');batch(SEAT+'C '+MG,(-58,0,0))
  part('P2',(0,-80,0));part('K2',(0,-80,18))
 elif mode=='pin':
  batch('A F B S J P1 P2 K2 C '+SEAT+MG)
  part('K1',(0,0,13))
 elif mode=='fill':
  batch(BASIC+' H G')
 elif mode=='trial':
  part('C');part('T2',(6,0,0));part('T1',(23,0,0),cut=True)
 elif mode=='front':
  part('B');part('D',(36,0,0))
 elif mode=='flange':
  part('B',(32,0,0));batch('F J S')
 elif mode=='wheel':
  batch(BASIC+' H G U')
 elif mode=='Nkey':
  batch('B G5 L');part('N',(0,6,10))
 elif mode=='spline':
  part('C')
 elif mode=='hex':
  part('C')
 elif mode=='loose':
  part('C');part('C2',(0,34,0))
 elif mode=='pinpair':
  batch('A B F P1 P2 K1 E');part('K2',(0,9,11))
 elif mode=='relief':
  part('E')
 elif mode=='rear':
  batch(SEAT+MG+' C')
 elif mode=='datum':
  batch('E '+strips+' '+bolts)
 elif mode=='cable':
  batch(SEAT+MG+' C LeadL LeadR')
 elif mode in ('up','down','left','right'):
  batch(SEAT+MG+' C '+{'up':'LeadL','down':'LeadD','left':'LeadF','right':'LeadB'}[mode])
 elif mode=='strips':
  part('Y11',(0,0,0));part('Y21',(0,0,-14))
 elif mode=='pattern':
  batch(MG)
 elif mode=='gauge':
  part('E');batch(strips);batch(bolts)
 elif mode=='guide':
  batch('E C '+MG+' '+strips+' '+bolts)
 elif mode=='bighand':
  batch(BASIC+' H G5 U5')
 else:raise ValueError(mode)
 bpy.context.view_layer.update()

shots={
 'motor':('01   /   M7 · 小斗电动试装',(64,1,5),(.46,-1,.48),362,1.85,'ccd6d7',-42.08,94),
 'exploded':('02   /   全部分件',(128,-15,51),(.24,-1,.47),755,1.91,'f7f6f1',None,None),
 'hand':('03   /   手轮 · 先敞口试料',(96,0,0),(-.52,-1,.51),298,1.70,'e6e2d9',-42.08,92),
 'section':('04   /   沿轴剖开 · 省略销键',(59,0,7),(.05,-1,.15),336,2.12,'ccd6d7',-42.08,None),
 'large':('05   /   可换大斗',(63,0,25),(.51,-1,.50),372,1.58,'ccd6d7',-42.08,94),
 'open':('06   /   断电查看进料口与联轴',(60,0,1),(.12,-.72,1.3),342,1.84,'d0dbdb',-42.08,108),
 'fit':('07   /   试装顺序 · 保留 C',(-6,0,0),(.39,-1,.56),236,2.05),
 'bearing':('08   /   F 先套 · J 后落',(28,0,14),(-.68,-1,.52),164,1.24),
 'bearingcut':('09   /   J 落槽后 · 锥面与轴套',(30,0,3),(-.16,-1,.32),109,1.38),
 'socket':('10   /   对齿 · 对六方',(3,0,1),(.51,-1,.38),157,1.62),
 'socketcut':('11   /   动力传递剖开',(0,0,1),(.08,-1,.22),111,1.47),
 'saddle':('12   /   法兰一同落座',(89,-9,16),(.62,-1,.42),277,1.46),
 'shoe':('13   /   料斗水平推入',(93,-3,12),(.44,-1,.56),265,1.59),
 'clamp':('14   /   管夹榫槽与挡边',(190,0,0),(.56,-1,.71),83,1.21),
 'seat':('15   /   裸机后装 · 四螺丝',(-54,-3,-7),(-.60,-1,.40),205,1.67),
 'lock':('16   /   电机座水平推入',(0,-16,-1),(.32,-1,.67),351,1.64),
 'pin':('17   /   从另一侧看防退键',(19,4,-13),(.50,1,.32),133,1.42),
 'fill':('18   /   断电补料 · 保持通气',(77,0,39),(.02,-.38,1.42),143,1.48),
 'trial':('19   /   短杆试配剖视',(16,0,0),(.39,-1,.44),75,1.57),
 'front':('30   /   滑脚从出口端套入',(161,0,-14),(.57,-1,-.58),140,1.54),
 'flange':('31   /   机筒对正后盖凸台',(38,0,1),(-.49,-1,.42),155,1.55),
 'wheel':('32   /   从手轮沿轴看出口',(17,0,6),(-1,0,0),144,1.23),
 'Nkey':('33   /   大斗横闩与小键',(103,23,27),(.45,1,.15),85,1.34),
 'spline':('34   /   单环端对齿轮',(2,0,0),(-1,-.55,.37),51,1.34),
 'hex':('35   /   六角孔朝螺杆',(3,0,0),(1,-.55,.37),51,1.34),
 'loose':('36   /   单环 C 和双环 C2',(2,17,0),(-1,-.48,.30),87,1.79),
 'pinpair':('37   /   下排插键从侧面送入',(25,32,-24),(.28,1,.39),72,1.32),
 'relief':('38   /   四孔直装座 E',(-27,0,-16),(.70,-1,.64),173,1.50),
 'bighand':('39   /   大斗手拧版',(98,0,30),(-.48,-1,.48),313,1.47,'ccd6d7',-42.08,92),
 'rear':('40   /   背面 · 螺丝和垫条',(-49,0,-6),(-1,-.56,.28),148,1.36,'c5cfd1',-42.1,98),
 'datum':('41   /   背板 · 两条垫片',(-79,0,-9),(-1,0,0),93,1.08),
 'cable':('42   /   左右出线 · 弯头示意',(-39,1,-7),(-.8,-1,.68),174,1.51,'cad6d5',-42.1,None),
 'up':('43   /   线头向上',(-35,0,-5),(-.22,-1,.3),167,1.5,'cdd6d7',-42.1,None),
 'down':('44   /   线头向下',(-35,0,-5),(-.22,-1,.3),167,1.5,'cdd6d7',-42.1,None),
 'left':('45   /   线头向后',(-35,0,-5),(-.22,-1,.3),167,1.5,'cdd6d7',-42.1,None),
 'right':('46   /   线头向前',(-35,0,-5),(-.22,-1,.3),167,1.5,'cdd6d7',-42.1,None),
 'strips':('47   /   垫片识别 · 上 1 下 2',(-79,0,6.44),(-1,-.23,.26),45,1.62),
 'pattern':('48   /   四个内侧孔 · 后端面',(-70,0,0),(-1,0,0),97,1.27),
 'gauge':('49   /   螺丝头下 11 mm · 露出 3 mm',(-72,0,4),(.85,-1,.54),77,1.52),
 'guide':('50   /   电机直装座与联轴套',(-34,0,-6),(.84,-1,.55),174,1.56,'cad6d5',-42.08,85),
 'manualcut':('20   /   手动剖视 · 省略销键',(96,0,4),(-.1,-1,.17),239,1.89,'ccd6d7',-42.08,None)}
def build():
 bpy.ops.wm.read_factory_settings(use_empty=True);orig=bpy.context.scene;obs={}
 want=os.environ.get('SHOTS',' '.join(shots)).split()
 for k,args in shots.items():
  if os.getenv('FAST') and k not in want:continue
  s=studio(*args);obs[k]=s;make(s,k)
  s.view_settings.exposure=-.84 if not s.render.film_transparent else -.68
  s['说明']='D17 | 四孔轻量版。默认 M3 头下 11、垫条 1，仅作示例。毫米显示，真实比例。剖面或展开仅作说明。S 与 M3、M4、C 的 X 轴重合。'
  for o in s.objects:
   if o.name.startswith('台面'):o.hide_set(True)
 bpy.data.scenes.remove(orig)
 for sc in bpy.data.scenes:sc.unit_settings.length_unit='MILLIMETERS'
 if not os.getenv('FAST'):
  for k,n in [('rear','06-轻量四孔电机座'),('exploded','02-螺杆供料器分解'),('hand','03-手动试料'),('motor','01-螺杆供料器装配')]:
   save(obs[k],P/(n+'.blend'))
 if os.getenv('RENDER'):
  for k in want:
   s=obs[k];render(s,P/'图片'/(s.name[:2]+'-'+k+'.png'))
if __name__=='__main__':build()
