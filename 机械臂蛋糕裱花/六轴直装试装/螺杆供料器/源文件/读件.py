"""Use the released STL files to recover geometry. mm, +X toward pastry tip."""
from 几何 import *
from 管夹 import hose
from 电机座 import dummy_screw,HOLES
import tempfile,os
cfg=json.loads((V/'零件表.json').read_text())
ART=Path(os.getenv('AUGER_ART',Path(tempfile.gettempdir())/'d17_auger_model'))
def parts():
 g={}
 for k,p in cfg.items():
  m=tr.load_mesh(D/p['file'])
  assert m.is_volume and m.body_count==1 and abs(m.bounds[0,2])<1e-4 and abs(m.volume-p['mass_volume_mm3'])<.01,k
  for j,t in enumerate(p['poses']):
   tag=k+(str(j+1) if len(p['poses'])>1 else '')
   g[tag]=m.copy().apply_transform(np.array(t)@np.array(p['stl_to_mm']))
 return g
def wrist():
 v=D.parent/'V3'
 t=np.array(json.loads((v/'参考/尺寸.json').read_text())['T']);t[:3,3]*=1000
 m=tr.load_mesh(next((v/'打印').glob('J6-V3.1*stl'))).apply_translation((0,0,9))
 return m.apply_transform(np.linalg.inv(t))
def reference(g):
 for k in ('M2','M3','M4','M5'):g[k]=original(k)
 g['Tube']=mesh(hose().rotate((0,90,0)).translate((125,0,0)))
 return g
def prepare():
 ART.mkdir(parents=True,exist_ok=True)
 g=reference(parts())
 for i,(y,z) in enumerate(HOLES,1):
  g['V'+str(i)]=mesh(dummy_screw(11).translate((0,y,z)))
 # An actual elbow is not required to build the rig. Illustrative 90-degree
 # cable ends only appear in the separate connection views.
 for sign,key in ((-1,'LeadL'),(1,'LeadR')):
  centre=(0,sign*41.,0)
  cable=rounded(-69.,-53.,*sorted((sign*39.8,sign*49.)), -6.4,6.4,1.6)
  cable+=disk(4.5,4,11.,-61,sign*44.7)
  cable+=disk(3.5,9,31,-61,sign*44.7)
  g[key]=mesh(cable)
 for sign,key in ((-1,'LeadF'),(1,'LeadB')):
  g[key]=mesh(inv(g['LeadL']).translate((61,0,0)).rotate((0,sign*90,0)).translate((-61,0,0)))
 g['LeadD']=mesh(inv(g['LeadL']).rotate((180,0,0)).mirror((0,1,0)))
 half=box(-100,250,0,150,-100,170)
 for k,m in g.items():
  m.export(ART/(k+'.stl'))
  if k in 'A B C D F G G5 U U5 E J Tube Q R H T1'.split():
   cut=inv(m)^half
   if not cut.is_empty():mesh(cut).export(ART/('half_'+k+'.stl'))
  print(k,m.bounds.round(2).tolist())
 if (D.parent/'V3/参考/尺寸.json').exists():
  wrist().export(ART/'wrist.stl')
  mesh(hose()).export(ART/'tube16.stl')
  for k in ('Q','R'):
   t=mat((0,0,90),(0,0,56.42))@np.linalg.inv(cfg[k]['poses'][0])
   g[k].apply_transform(t).export(ART/('wrist_'+k+'.stl'))
if __name__=='__main__':prepare()
