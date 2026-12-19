"""Optional Q/R pair on the J6-V3.1 fitting. Units mm. Dry rigid approach of R before hose."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from 生成 import *
cfg=json.loads((V/'参考/尺寸.json').read_text())
TT=np.array(cfg['T']); TT[:3,3]*=1000
support=invmesh(tr.load_mesh(next((V/'打印').glob('J6-V3.1*stl')))).translate((0,0,9))
bracket=place(support,np.linalg.inv(TT))
t=mmatrix((0,0,90))@np.linalg.inv(mmatrix((0,90,0),(84.5,cy,cz)))
q,r=[place(invmesh(tr.load_mesh(A/(k+'.stl'))),t)for k in ('Q','R')]
hose=invmesh(tr.load_mesh(D.parent/'V2/参考/PVC.stl'))
def walk(part,path,against):
 vol=[]
 for a,b in zip(path,path[1:]):
  for step in np.linspace(a,b,1+int(np.ceil(np.linalg.norm(np.subtract(a,b))/.25))):
   vol.append(max(overlap(part.translate(step),p)for p in against))
 assert max(vol)<.001
 return len(vol)
zero=(0,0,0)
park=(-1.5,0,7.8)
r0=r.translate(park)
stats={'wrist':'J6-V3.1','rotation_deg':90,'Q_on_open_side':True,'R_near_bracket':True,'dry_R_path_mm':[[-1.5,33,26],[-1.5,0,26],park],'parked_R_vs_fitted_hose_mm3':round(overlap(r0,hose),5)}
assert stats['parked_R_vs_fitted_hose_mm3']<.001
stats['samples']={'place_R_first':walk(r,stats['dry_R_path_mm'],[bracket]),
'insert_Q_after_hose':walk(q,[(31,0,0),zero],[bracket,r0]),
'close_R':walk(r,[park,(0,0,7.8),zero],[q,bracket])}
stats['soft_contact_mm3']={name:round(overlap(g,hose),3)for name,g in [('Q',q),('R',r)]}
stats['boundary']='Rigid J6, Q, R only. Hose shown as fitted. No insertion force, flexibility, retention or pressure assessment.'
print(stats)
(D/'验证/可选末端管夹.json').write_text(json.dumps(stats,indent=2))
