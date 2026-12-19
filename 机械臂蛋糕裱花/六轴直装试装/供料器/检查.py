"""Re-open the actual printed parts, reverse their bed transforms and exercise the assemblies.
mm, geometry only. No printer or robot commands. Run after 生成.py and 排盘.py.
"""
import json,sys,hashlib,time,math,os
from itertools import combinations
from pathlib import Path
import numpy as np
import trimesh as tr
from 生成 import *
from 排盘 import plans
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
cfg=json.loads((A/'零件表.json').read_text())
parts=cfg['parts'];results={}
def put(name,val):
 print(name,val,flush=True);results[name]=val
def threshold(o,p):
 a=o.bounding_box();b=p.bounding_box()
 if any(a[j]>=b[j+3] or b[j]>=a[j+3] for j in range(3)):return 0.
 return overlap(o,p)
lim=.001
source={};volumes={};sigs={}
def sig(file):return hashlib.sha256(file.read_bytes()).hexdigest()
for key,ent in parts.items():
 f=D/ent['file'];m=tr.load_mesh(f)
 assert m.is_volume and m.is_watertight and m.body_count==1 and m.is_winding_consistent,(key,'STL failed')
 assert abs(m.bounds[0,2])<.001 and (m.extents[:2]<220).all()
 sigs[ent['file']]=sig(f)
 volumes[key]=m.volume
 m.apply_transform(np.array(ent['stl_to_mm']))
 source[key]=invmesh(m)
 if (A/(key+'.stl')).exists():
  r=tr.load_mesh(A/(key+'.stl'))
  assert np.max(abs(r.bounds-m.bounds))<.0001
  # The exact point sets are the same after reversing the printing transform.
  from scipy.spatial import cKDTree
  assert cKDTree(r.vertices).query(m.vertices)[0].max()<.0001
put('watertight_individual_prints',len(source))
trays={}
for name,(size,plan) in plans.items():
 f=D/'打印盘'/(name+'.3mf');sc=tr.load(f,force='scene');sigs[str(f.relative_to(D))]=sig(f)
 assert abs(sum(volumes[i[0]] for i in plan)-sc.volume)<.1
 assert len(sc.graph.nodes_geometry)==len(plan)
 assert min(sc.bounds[0,:2])>2 and max(sc.bounds[1,:2])<size-2 and abs(sc.bounds[0,2])<.001
 trays[name[:2]]=Counter(i[0] for i in plan)
put('trays_3mf',len(trays))
stock=trays['01']+trays['02'];assert stock==trays['06']==(trays['07']+trays['08']-Counter({'U':1}))
assert stock==Counter({k:v['n'] for k,v in parts.items() if v['material']=='硬料'})
put('m7_rigid_prints',sum(stock.values()))
# Source device and connectors are not intended to be printed. Use calibrated envelope for non-volume URDF shells.
for k in ('M1','M3','M4','软管'):source[k]=invmesh(tr.load_mesh(A/(k+'.stl')))
source['M2']=motor_envelope()
z={}
for k in 'DK':
 for j,t in enumerate(cfg['locks']):z[k+str(j+1)]=place(source[k],t)
source.update(z)
main=['A','B','C','E','F','G','H','I','J','M1','M2','M3','M4','Q','R','软管']+list(z)
hand=[k for k in main if k not in ['M1','M2','M3','M4','C']]+list('LNP')
thumbset=['U','E','G','H','I','J','Q','R','软管']
groups=[main,hand,thumbset]
fixed=sorted(set().union(*[set(combinations(sorted(g),2))for g in groups]))
allowed={('E','J'),('Q','软管'),('R','软管')}
def check(s):
 if s<lim:return
 raise ValueError(s)
def test(g,i,j,x):
 if i.startswith('M')and j.startswith('M'):return
 if (i,j) in allowed:return
 v=threshold(g[i],g[j])
 if v>lim:raise ValueError(('contact',i,j,float(x),v))
for i,j in fixed:test(source,i,j,0)
# The stator base indexes on two flats. No assumption of empty countersinks.
for support in ['A','P4']:
 for u in [-13.435,13.435]:
  for v in [-13.435,13.435]:
   check(threshold(source[support],zc(3.8,3.50,5.01,u,v)))
 check(threshold(source[support],source['M1']))
 for sign in (-1,1):
  assert threshold(source[support],source['M1'].rotate((0,0,sign*1.0)))>.01
put('stator_relief_diameter_depth_mm',[8,1.6])
put('stator_ear_contact_by_one_degree',True)
put('nominal_pairs',len(fixed));put('soft_contacts_mm3',{i+'-'+j:round(threshold(source[i],source[j]),3) for i,j in sorted(allowed)})
moving=set('FGHIJUP')|{'M3','M4'}
dr=[(i,j)for i,j in fixed if (i in moving or j in moving)and not (i in 'FGHIJU' and j in 'FGHIJU')]
def poses(x):
 z={k:(a.translate((x,0,0)) if k in ('F','G','H','I','J','U') else (a.rotate((0,0,-degrees(x/8))) if k in ('M3','M4','P') else a))for k,a in source.items()}
 for i,j in dr:test(z,i,j,x)
 # Intentional overclosure on both sides confirms engagement. Slack measured separately.
 for k in ['M4','P']:
  for slip in (-.4,.4):
   v=threshold(z[k],z['F'].translate((slip,0,0)))
   if v<.05:raise ValueError(('no mesh',k,x,slip,v))
 return True
xs=np.linspace(0,30,121)
with ThreadPoolExecutor(max_workers=3) as ex:assert all(ex.map(poses,xs))
put('swept_positions',len(xs));put('sweep_increment_mm',.25);put('stroke_mm',30)
put('pinion_travel_deg',round(degrees(30/8),5))
put('hard_stop_at_mm',[-2.45,32.45])
for h,hit in ((-2.50,True),(-2.40,False),(32.4,False),(32.5,True)):
 assert (threshold(source['F'].translate((h,0,0)),source['B'])>lim)==hit
put('pinion_engagement_both_flanks',True)
def margin(x,sign):
 a,b=0,.4;r=source['M4'].rotate((0,0,-degrees(x/8)))
 for i in range(9):
  off=(a+b)/2
  if threshold(r,source['F'].translate((x+sign*off,0,0)))>lim:b=off
  else:a=off
 return b
gap=[margin(x,1)+margin(x,-1)for x in np.linspace(0,pi,15)]
put('ideal_tangential_lost_motion_mm',[round(min(gap),3),round(max(gap),3)])
# Rigid insertion checks. Avoid the reciprocating seals and hose, which intentionally deflect.
paths=[]
def fit(moving,prior,direction,extent,step=1.):
 if isinstance(moving,str):moving=[moving]
 if isinstance(prior,str):prior=[prior]
 v=np.asarray(direction)
 for k in moving:
  o=source[k]
  for j in prior:
   a=source[j]
   for d in np.arange(0.,extent+step,step):
    h=threshold(o.translate(d*v),a)
    if h>lim:raise ValueError(('insertion',k,j,d,h))
 paths.append(' '.join(moving)+' > '+' '.join(prior))
up=(0,0,1)
fit(['M1','M2','M3','M4'],'A',up,115)
fit('B',['A','M2','M3','M4'],up,58)
fit(['E','F','G','H','I'],['A','B','M2','M3','M4'],up,73)
fit('C',['A','B','F','M4'],up,36)
fit('L','A',up,114)
fit('B',['A','L'],up,58)
fit('N',['A','B','F'],up,30)
fit('P',['L','B','N','F','A'],up,74)
for j,t in enumerate(cfg['locks']):
 k='D'+str(j+1);u='K'+str(j+1)
 fit(k,[x for x in sorted(set(main+hand)) if x!=k and not x.startswith('K')],-np.array(t)[:3,0],85,2.)
 fit(u,[x for x in sorted(set(main+hand)) if x!=u],up,16,.65)
fit('J','G',(-1,0,0),27,.5)
fit('H',['G','J'],(-1,0,0),26,.5)
fit(['F','U'],['G','H','J'],(-1,0,0),36,.5)
fit('I',['G','H','F','U'],up,38,.25)
fit(['F','G','H','I','U'],'E',(-1,0,0),34,.5)
fit('R',['Q','E'],(1,0,0),7.7,.25)
put('insertion_paths',len(paths))
put('volume_ml_per_mm',round(pi*18.8**2/1000,5))
put('theoretical_stroke_volume_ml',round(pi*18.8**2*30/1000,3))
put('dry_hose_capacity_ml',round(pi*6**2*670/1000,3))
put('seal_radial_interference_mm',.08)
put('tip_bore_check_mm',9.48)
check(threshold(xd(4.74,60,168),source['E']))
put('results','Nominal geometry only. Unloaded. No force, wear, seal, heat, leakage or hardware qualification.')
results['source_sha256']=sigs
results['insertion_details']=paths
(D/'验证').mkdir(exist_ok=True)
(D/'验证/几何与行程.json').write_text(json.dumps(results,indent=2,ensure_ascii=False))
